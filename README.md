# GCVideo 3.1 – Rogue Squadron fix (fork by blastboyd)

> ⚠️ **Untested on real hardware.** These changes have only been checked with
> compile checks and simulations. They have not yet been built and run on an actual
> Retro-Bit Prism or any other GCVideo device, so it isn't known yet whether they fix
> the problem in practice. Please don't flash this onto your device expecting a working
> fix. This notice will be updated once hardware testing has been done.

**How this was made:** the analysis, firmware changes, flashing tool and tests in this
fork were written with **Claude, an AI assistant by Anthropic**, working with me
(blastboyd). I directed the work and reviewed the explanations, but I'm not a firmware
developer, and the code hasn't yet been reviewed by anyone with GCVideo experience.
Please treat it accordingly. Feedback and reviews are welcome via an issue.

This fork of [GCVideo](https://github.com/ikorb/gcvideo) fixes the HDMI signal blacking
out for several seconds when a game changes video mode during play. *Star Wars Rogue
Squadron II* is the most noticeable case. It was developed for the **Retro-Bit Prism**
for GameCube, which runs stock GCVideo for the `shuriken-v3-gc` target. The original
project's README follows further below.

## The problem

Some games switch video modes mid-game. Rogue Squadron II does it between cutscenes and
gameplay, and when you die. Since GCVideo 3.0, every detected mode change switches the
output off for 3 frames. Switching the output off makes the TV think the cable was
unplugged, so it has to detect the signal from scratch, which takes several seconds on
many TVs. GCVideo 2.x did this only if you enabled it, and it was off by default, which
is why older firmware didn't have the problem.

3.1 also does this in cases where the TV wouldn't notice anything:
- when only the console's mode changes, even if the signal sent to the TV stays the same
  (for example 480i → 240p, both shown as 480p)
- when a single glitched frame is detected as a "non-standard" mode while a game
  reprograms its video output. This causes two blackouts in a row: one into the glitch
  mode and one back out.

## What this fork changes

### Added: two new menu options

Two new options have been added to the on-screen menu under **Settings → Advanced**.
Stock GCVideo has neither:

| Option | Values | Default | What it does |
|---|---|---|---|
| **Mode Change Blank** | Off, 1–7 frames | **Off** | How long the HDMI output is switched off when the mode sent to the TV changes. Off matches GCVideo 2.x. Set it to 1–3 if your TV sometimes misses a 240p ↔ 480i switch. |
| **Mode Glitch Filter** | 1–4 frames | **2** | How long a new video mode must last before GCVideo reacts to it, so single glitched frames are ignored. 1 is the stock 3.1 behaviour. |

Both are saved with your other settings, in previously unused bits of an existing
settings byte. Settings stay compatible with stock 3.1 in both directions, so flashing
back to stock doesn't break anything.

### Changed: when the output is switched off

- Stock 3.1 always switches the output off for 3 frames on *any* detected mode change.
- This fork only does it when the mode **sent to the TV** changes, and only for as long
  as *Mode Change Blank* is set (default: never).
- Console-side changes the TV wouldn't notice (for example 480i → 240p, both shown as
  480p) no longer cause a blackout.

### Files changed

- `Firmware/reblanker.c`: the mode-change handling
- `Firmware/screen_advanced.c`, `menu.c`, `menu.h`: the two new menu options
- `Firmware/settings-main.c`, `settings.h`: saving and loading the new settings

## Prism tools and checks

The [`prism/`](prism) folder contains a flashing tool for macOS and Linux, which does
what Retro-Bit's Windows updater does. It also has a safe step-by-step update order and
the automatic checks that run on every push. See [`prism/README.md`](prism/README.md).

---

# GCVideo #

GCVideo is a small series of FPGA boards and VHDL projects
capable of converting the
GameCube's Digital Video port signals to standard video signals
without using the custom chip in the original component video cable.
There are currently VHDL projects for multiple FPGA boards, including
a Gamecube-to-DVI version for the KNJN Pluto IIx-HDMI and a
Gamecube-to-Component/RGB version for a board called GCVideo Lite
which is also documented in this repository.
GCVideo Lite has also been adapted to be used as
an RGB DAC for the Nintendo 64.

The schematics and layout are in the [Hardware](Hardware) directory
and the HDL projects are in the [HDL](HDL) directory. Each directory
should contain README.md files with further information.


## Mini-FAQ ##

1. I want one, how much is it?  
    I do not sell any hardware. Since this is an open-source project,
    other people will probably offer ready-made boards or modding
    services.

    GCVideo-DVI is based on a readily-available, commercial FPGA
    development board, so you could just buy that, flash it and
    install it yourself (or find someone to do it for you).

1. But why don't you just sell it?  
    Building hardware to be sold is a lot of work and requires much
    time that I'd rather use for something more
    interesting. Furthermore, the local laws require quite a bit of
    paperwork and investment to legally sell electronic devices that
    you build and I'd prefer not to deal with all of that.

1. You said your prototype came from OSHPark, so you have at least
    three boards. Can't you sell me one of them?  
    No, they're all accounted for already.

1. Why did you use that weird Video-DAC, it's a non-stock part at
    Digikey!<br>
    It wasn't when I designed the board some months ago... Instead it
    was the cheapest 24-bit video DAC available. It shouldn't be hard
    to adapt the design to a different DAC as long as it has 24 bit
    parallel input and a single-pumped clock. For YPbPr output, the
    DAC also needs to be able to generate a small offset on the Y line
    so that syncs can be generated below the blanking level.

1. Uh, it says XO2-256 in the schematic, but XO2-640 in the BOM. Which
    is the correct one?  
    The original plan was to use an XO2-256, but adding the color
    space conversion for RGB output increased the size of the design
    too much. It was left as an XO2-256 in the schematic to ensure
    only pins available on that chip are used, so a slightly cheaper
    Component-only version can be built.

1. What about line-doubling?  
    GCVideo Lite (the analog version) uses the smallest FPGA that
    could fit everything needed, but this chip does not have enough
    BlockRAM available to generate a line-doubled picture. It could be
    updated by using a larger, footprint-compatible FPGA, but since
    480i/576i are well-supported on component inputs and 240p/288p are
    rarely used by Gamecube titles this has not been attempted yet.

    GCVideo DVI fully supports line-doubling and can also overlay
    scanlines on the line-doubled picture if desired.



# Licence #

<pre>
Copyright (C) 2014-2021, Ingo Korb &lt;ingo@akana.de&gt;
All rights reserved.

Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions are met:

1. Redistributions of source code must retain the above copyright notice,
   this list of conditions and the following disclaimer.
2. Redistributions in binary form must reproduce the above copyright notice,
   this list of conditions and the following disclaimer in the documentation
   and/or other materials provided with the distribution.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE
ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE
LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR
CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF
SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS
INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN
CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE)
ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF
THE POSSIBILITY OF SUCH DAMAGE.
</pre>
