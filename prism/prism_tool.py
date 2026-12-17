#!/usr/bin/env python3
"""
prism_tool.py - flash GCVideo images to a Retro-Bit Prism (GameCube) over USB-C
from macOS or Linux, without the Windows-only Retro_Prism_Updater.

What the official updater does (from its .NET code):
  * finds the USB serial port with VID 03EB / PID 2404 (Atmel MCU on the Prism)
  * opens it at 115200 8N1 with DTR and RTS on
  * writes a raw 524288-byte (512 KiB) SPI-flash image in 1024-byte chunks
  * no handshake, no replies, no checksum
This tool does exactly the same, plus sanity checks the image first.

Subcommands
  extract  UPDATER.exe OUTDIR    pull the stock 3.1 / 3.0e images out of
                                 Retro_Prism_Updater_10.28.21.exe (= your
                                 recovery images, keep them!)
  info     IMAGE                 show what is inside a 512 KiB image
  build    --base STOCK.bin --main NEW.bin -o OUT.bin
                                 make a Prism image: Retro-Bit's flasher and
                                 settings from STOCK, main firmware from NEW.
                                 NEW may be a GCVideo "spirom-complete.bin"
                                 (official release or your own build) or a
                                 bare ".tagmain" file.
  flash    IMAGE [--port DEV]    send IMAGE to the Prism

Only Python 3 standard library is used.
"""
import argparse, glob, os, struct, sys, time

IMAGE_SIZE   = 0x80000          # 512 KiB, M25P40
FLASHER_TAG  = 0x2ffe8
MAIN_TAG     = 0x30000
SETTINGS     = 0x70000
EXPECT_HWID  = b"SH3G"          # GCVideo target "shuriken-v3-gc"
CHUNK        = 1024

# ---------------------------------------------------------------- helpers ---
def _crc_table():
    t = []
    for i in range(256):
        r = i << 24
        for _ in range(8):
            r = ((r << 1) ^ 0x04C11DB7) & 0xffffffff if r & 0x80000000 else (r << 1) & 0xffffffff
        t.append(r)
    return t
_CRC = _crc_table()

def crc32_mpeg(data):
    c = 0xffffffff
    for b in data:
        c = (_CRC[(c >> 24) ^ b] ^ (c << 8)) & 0xffffffff
    return c

def parse_main_tag(buf, off=0):
    hwid, length, crc, ver = struct.unpack_from(">III8s", buf, off)
    return hwid.to_bytes(4, "big"), length, crc, ver.rstrip(b"\0").decode("ascii", "replace")

def check_main(buf, off, what):
    hwid, length, crc, ver = parse_main_tag(buf, off)
    body = buf[off + 20: off + 20 + length]
    ok = len(body) == length and crc32_mpeg(body) == crc
    print(f"  {what}: hwid={hwid.decode('ascii','replace')} version={ver} "
          f"length={length} crc={'OK' if ok else 'BAD'}")
    return hwid, length, ok

def die(msg):
    print("ERROR: " + msg, file=sys.stderr)
    sys.exit(1)

# ---------------------------------------------------------------- extract ---
def _rd7(b, o):
    r = s = 0
    while True:
        c = b[o]; o += 1; r |= (c & 0x7f) << s; s += 7
        if c < 0x80:
            return r, o

def extract(exe, outdir):
    d = open(exe, "rb").read()
    os.makedirs(outdir, exist_ok=True)
    found = 0
    pos = 0
    while True:
        o = d.find(b"\xce\xca\xef\xbe", pos)          # .resources magic
        if o < 0:
            break
        pos = o + 4
        try:
            b = d[o:]
            _, _, skip = struct.unpack_from("<III", b, 0)
            p = 12 + skip
            _, nres, ntypes = struct.unpack_from("<III", b, p); p += 12
            for _ in range(ntypes):
                l, p = _rd7(b, p); p += l
            p = (p + 7) & ~7
            p += 4 * nres
            offs = struct.unpack_from("<%dI" % nres, b, p); p += 4 * nres
            dataoff = struct.unpack_from("<I", b, p)[0]; p += 4
            for no in offs:
                q = p + no
                l, q = _rd7(b, q)
                name = b[q:q + l].decode("utf-16le"); q += l
                r = dataoff + struct.unpack_from("<I", b, q)[0]
                tc, r = _rd7(b, r)
                if tc == 0x20:                          # byte[]
                    n = struct.unpack_from("<I", b, r)[0]
                    blob = b[r + 4:r + 4 + n]
                    if n == IMAGE_SIZE:
                        fn = os.path.join(outdir, name.replace("RB_GC_3063_EN_", "prism-stock-") + ".bin")
                        open(fn, "wb").write(blob)
                        print("wrote", fn); found += 1
        except Exception:
            continue
    if not found:
        die("no 512 KiB firmware images found in " + exe)

# ------------------------------------------------------------------- info ---
def info(path):
    d = open(path, "rb").read()
    print(path, len(d), "bytes")
    if len(d) != IMAGE_SIZE:
        print("  not a 512 KiB Prism image")
        return
    print("  flasher tag version:", d[FLASHER_TAG:FLASHER_TAG + 4].rstrip(b"\0").decode("ascii", "replace"))
    check_main(d, MAIN_TAG, "main firmware")
    recs = [o for o in range(SETTINGS, IMAGE_SIZE, 0x800) if d[o] != 0xff]
    print(f"  stored settings records: {len(recs)}")

# ------------------------------------------------------------------ build ---
def build(base, main, out):
    b = bytearray(open(base, "rb").read())
    if len(b) != IMAGE_SIZE:
        die("base image must be exactly 512 KiB (use 'extract' first)")
    print("base:"); hb, _, okb = check_main(b, MAIN_TAG, "main firmware")
    if not okb or hb != EXPECT_HWID:
        die("base image does not look like a stock Prism image")

    m = open(main, "rb").read()
    if len(m) >= MAIN_TAG + 20 and m[MAIN_TAG:MAIN_TAG + 4] != b"\xff\xff\xff\xff":
        tag = m[MAIN_TAG:]                    # a spirom-complete.bin
    else:
        tag = m                               # a bare .tagmain
    print("new:"); hn, ln, okn = check_main(tag, 0, "main firmware")
    if not okn:
        die("new main firmware fails its CRC check")
    if hn != EXPECT_HWID:
        die(f"new firmware is built for hardware '{hn.decode('ascii','replace')}', "
            f"the Prism needs '{EXPECT_HWID.decode()}' (make TARGET=shuriken-v3-gc)")
    end = MAIN_TAG + 20 + ln
    if end > SETTINGS:
        die("new main firmware is too large")

    # replace main region, keep flasher + Retro-Bit settings
    b[MAIN_TAG:SETTINGS] = b"\xff" * (SETTINGS - MAIN_TAG)
    b[MAIN_TAG:end] = tag[:20 + ln]
    open(out, "wb").write(b)
    print("wrote", out); info(out)

# ------------------------------------------------------------------ flash ---
def find_ports():
    pats = ["/dev/cu.usbmodem*", "/dev/ttyACM*"]
    return sorted(p for pat in pats for p in glob.glob(pat))

def linux_vidpid_ok(port):
    # best effort check on Linux; macOS has no simple sysfs equivalent
    try:
        dev = os.path.realpath(f"/sys/class/tty/{os.path.basename(port)}/device/..")
        vid = open(os.path.join(dev, "idVendor")).read().strip().lower()
        pid = open(os.path.join(dev, "idProduct")).read().strip().lower()
        return (vid, pid) == ("03eb", "2404")
    except OSError:
        return None

def check_boot_area(d, stock_path, allow):
    """The first 0x30000 bytes hold the FPGA boot bitstream (GCVideo's
    flasher). It is what starts the board and what checks the main firmware's
    CRC before handing over to it. Never change it."""
    if not stock_path:
        cands = sorted(glob.glob("stock/prism-stock-V3_1.bin"))
        stock_path = cands[0] if cands else None
    if not stock_path:
        if allow:
            return
        die("need the stock image to compare the boot area against: run "
            "'extract' first (creates stock/) or pass --stock FILE")
    st = open(stock_path, "rb").read()
    if d[:MAIN_TAG] == st[:MAIN_TAG]:
        print(f"  boot area (0x00000-0x2ffff): identical to {os.path.basename(stock_path)}")
    elif allow:
        print("  WARNING: boot area differs from stock, continuing because of --allow-boot-change")
    else:
        die("boot area differs from the stock image - refusing to flash "
            "(only the main firmware should ever change)")

def flash(image, port, yes, stock=None, allow_boot_change=False):
    import termios, fcntl
    d = open(image, "rb").read()
    if len(d) != IMAGE_SIZE:
        die("image must be exactly 512 KiB")
    check_boot_area(d, stock, allow_boot_change)
    print("image:"); h, _, ok = check_main(d, MAIN_TAG, "main firmware")
    if not ok or h != EXPECT_HWID:
        die("refusing to flash: main firmware missing, corrupt, or for the wrong hardware")
    if b"\xaa\x99" not in d[:0x100]:
        die("refusing to flash: no FPGA bitstream at the start of the image")

    if not port:
        ports = find_ports()
        if not ports:
            die("no USB modem port found. Plug the Prism in with a USB-C *data* cable "
                "(console off) and check: ls /dev/cu.usbmodem*")
        if len(ports) > 1:
            die("several ports found, pick one with --port: " + ", ".join(ports))
        port = ports[0]
    if linux_vidpid_ok(port) is False:
        die(port + " is not VID 03EB / PID 2404")

    print(f"\nAbout to write {image} to the Prism on {port}.")
    print("Do not unplug the cable until it says done.")
    if not yes and input("Type YES to continue: ").strip() != "YES":
        die("aborted")

    fd = os.open(port, os.O_RDWR | os.O_NOCTTY)
    try:
        a = termios.tcgetattr(fd)
        a[0] = 0                                           # iflag
        a[1] = 0                                           # oflag
        a[2] = termios.CS8 | termios.CREAD | termios.CLOCAL  # 8N1, no flow ctl
        a[3] = 0                                           # raw
        a[4] = a[5] = termios.B115200
        termios.tcsetattr(fd, termios.TCSANOW, a)
        # DTR + RTS on, like the Windows updater
        TIOCMBIS = getattr(termios, "TIOCMBIS", 0x8004746c if sys.platform == "darwin" else 0x5416)
        bits = termios.TIOCM_DTR | termios.TIOCM_RTS
        try:
            fcntl.ioctl(fd, TIOCMBIS, struct.pack("I", bits))
        except OSError as e:
            print("  note: could not set DTR/RTS (%s), continuing" % e)
        termios.tcflush(fd, termios.TCIOFLUSH)
        time.sleep(0.2)

        n = IMAGE_SIZE // CHUNK
        for i in range(n):
            chunk = d[i * CHUNK:(i + 1) * CHUNK]
            sent = 0
            while sent < CHUNK:
                sent += os.write(fd, chunk[sent:])
            termios.tcdrain(fd)
            pct = (i + 1) * 100 // n
            print(f"\r  {pct:3d}%  ({i + 1}/{n} KiB)", end="", flush=True)
        print("\n  all data sent, waiting a moment for the Prism to finish...")
        time.sleep(3)
    finally:
        os.close(fd)
    print("done. Unplug USB, then test on the console.")

# ------------------------------------------------------------------- main ---
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("extract"); p.add_argument("exe"); p.add_argument("outdir")
    p = sp.add_parser("info");    p.add_argument("image")
    p = sp.add_parser("build");   p.add_argument("--base", required=True)
    p.add_argument("--main", required=True); p.add_argument("-o", "--out", required=True)
    p = sp.add_parser("flash");   p.add_argument("image"); p.add_argument("--port")
    p.add_argument("--yes", action="store_true")
    p.add_argument("--stock", help="stock image to compare the boot area against (default stock/prism-stock-V3_1.bin)")
    p.add_argument("--allow-boot-change", action="store_true", help=argparse.SUPPRESS)
    a = ap.parse_args()
    if a.cmd == "extract": extract(a.exe, a.outdir)
    elif a.cmd == "info":  info(a.image)
    elif a.cmd == "build": build(a.base, a.main, a.out)
    elif a.cmd == "flash": flash(a.image, a.port, a.yes, a.stock, a.allow_boot_change)

if __name__ == "__main__":
    main()
