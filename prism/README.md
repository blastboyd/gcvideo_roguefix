# Retro-Bit Prism: adjustable mode-switch blanking for GCVideo 3.1

*The flashing tool and tests in this folder were written with Claude, an AI assistant by Anthropic. See the main README for details.*

## What's in here

- This branch (`prism-modeswitch`) is GCVideo-DVI 3.1 plus a patch that adds two
  options to **Settings → Advanced**:
  - **Mode Change Blank**: Off, or 1–7 frames. This is how long the HDMI output is
    cut when the output mode changes. Stock 3.1 always uses 3 frames, and it also cuts
    on input-only changes. 2.x used Off by default. The patch's default is **Off**.
  - **Mode Glitch Filter**: 1–4 frames. A new video mode has to last this many
    frames before GCVideo reacts to it, so one glitched frame no longer causes
    two full mode switches. 1 is stock 3.1 behaviour. The default is **2**.
  - Both values are saved in unused bits of an existing settings byte. Your old
    settings still load, and stock firmware ignores the new bits, so you can go
    back to stock without trouble.
- `prism_tool.py`: flashes the Prism over USB-C from macOS or Linux. It needs
  Python 3 and no extra packages.

## About the Prism hardware (checked against Retro-Bit's updater)

- The Prism runs stock GCVideo for target **`shuriken-v3-gc`** (hardware ID `SH3G`).
  It uses the normal 512 KiB SPI flash layout: flasher at 0x0, main firmware at
  0x30000, settings at 0x70000.
- Retro-Bit's updater opens the USB serial port VID 03EB / PID 2404 at 115200 8N1
  and streams the raw 512 KiB image in 1 KiB chunks. There's no handshake and no
  checksum. `prism_tool.py flash` does the same thing.
- Retro-Bit's main bitstream isn't byte-identical to the official shuriken-v3-gc 3.1
  release (they built it themselves), although the tag and length match.

## How the update is protected from bricking

- **The boot section never changes.** The first 192 KiB of flash hold GCVideo's
  *flasher* bitstream, which is what the FPGA starts from. `build` copies it
  unchanged from Retro-Bit's image, and `flash` refuses any image whose boot
  section differs from `stock/prism-stock-V3_1.bin`.
- **A broken main firmware is caught by the flasher.** On every power-up the
  flasher checks the main firmware's CRC and hardware ID before starting it. A
  bad custom build should leave you in the flasher, not with a dead board.
- **An interrupted transfer is the real risk.** Every update rewrites the whole
  chip, boot section included, just like Retro-Bit's own updater. If the cable is
  pulled mid-write, the board may not boot until it's flashed again. The USB chip
  that does the writing is separate from the FPGA, so flashing the stock image
  again should recover it. That's very likely but not proven, so use a good data
  cable and don't touch anything while it runs.
- **Nothing can be read back.** The Prism never replies over USB, so nobody can
  verify the write (Retro-Bit's updater can't either). The flasher's CRC check at
  boot is the verification.

## Safe test order

1. Run Retro-Bit's own updater and reinstall 3.1. This proves your cable and port
   work using the vendor's tool.
2. Flash `stock/prism-stock-V3_1.bin` with `prism_tool.py`. It's the same bytes,
   so it proves the tool works without changing anything.
3. Do the official-firmware dry run (step 2 below).
4. Only then flash your own build.

## Steps

### 1. Save your recovery images (do this first)

    python3 prism_tool.py extract Retro_Prism_Updater_10.28.21.exe stock
    # -> stock/prism-stock-V3_1.bin, stock/prism-stock-V3_0E.bin

`python3 prism_tool.py flash stock/prism-stock-V3_1.bin` puts you back on Retro-Bit's
stock firmware at any time. The USB chip that writes the flash is separate from the
FPGA, so a bad image should still be recoverable this way. That's likely but not
guaranteed.

### 2. Optional dry run with the official firmware (no build needed)

This checks that the official `shuriken-v3-gc` build works on your Prism. If it
does, your own build of the same target will work too.

    python3 prism_tool.py build --base stock/prism-stock-V3_1.bin \
        --main gcvideo-dvi-shuriken-v3-gc-3.1-spirom-complete.bin -o test-official.bin
    python3 prism_tool.py flash test-official.bin

(Get the zip from the GCVideo-DVI_release_3.1 page on GitHub.) If the picture and
menus work, the target is confirmed. If they don't, flash `stock/prism-stock-V3_1.bin` back.

### 3. Build the patched firmware

You need Linux (a VM is fine), Xilinx ISE 14.7 (the free WebPACK licence covers the
XC3S200A), GNU make, Perl 5.10+, and zpu-gcc. Exomizer is optional.

    git clone -b prism-modeswitch https://github.com/YOUR-NAME/gcvideo && cd gcvideo
    cd HDL/gcvideo_dvi
    make TARGET=shuriken-v3-gc
    # -> build/gcvideo-dvi-shuriken-v3-gc-3.1-spirom-complete.bin

The ZPU firmware has to fit into 16 KiB of block RAM. The patch adds a few hundred
bytes, so if the build stops with a size or overflow error, that's the cause.

### 4. Build the Prism image and flash it

    python3 prism_tool.py build --base stock/prism-stock-V3_1.bin \
        --main build/gcvideo-dvi-shuriken-v3-gc-3.1-spirom-complete.bin -o prism-modeswitch.bin
    python3 prism_tool.py flash prism-modeswitch.bin

The image keeps Retro-Bit's flasher and stored settings and replaces only the main
firmware. Turn the console off and connect a USB-C **data** cable. On a Mac the port
shows up as `/dev/cu.usbmodem…`. If more than one shows up, add `--port`. As with
the official updater, you may need to re-pair the IR remote afterwards.

### 5. Tune it

Open the GCVideo menu, go to **Advanced**, then:

- Start with **Mode Change Blank = Off** and **Mode Glitch Filter = 2**.
- If the TV sometimes shows a wrong or squashed picture after a 240p↔480i switch,
  set Mode Change Blank to 1–3.
- If Rogue Squadron 2 still drops out, try a Glitch Filter of 3–4.
- Save the settings from the main menu.

## Automatic checks

`prism/tests/run.sh` compile-checks the changed firmware files and runs the real
`reblanker.c` through simulated mode changes (glitch frames, input-only switches,
output-mode switches with blanking on and off). GitHub runs it on every push.
It needs only gcc, not ISE or zpu-gcc.

## Not tested

The patch has been compile-checked as C on a PC, but it hasn't been built with
zpu-gcc or ISE and hasn't run on hardware. Flashing a custom image is at your own risk.
