Booty disassembly
=================

A disassembly of the [Spectrum](https://en.wikipedia.org/wiki/ZX_Spectrum)
version of [Booty](https://en.wikipedia.org/wiki/Booty_(video_game)), created
using [SkoolKit](https://skoolkit.ca).

Decide which number base you prefer and then click the corresponding link below
to browse the latest release:

* [Booty disassembly](https://pobtastic.github.io/booty/) (hexadecimal; mirror [here](https://skoolkit.arcadegeek.co.uk/booty/))
* [Booty disassembly](https://pobtastic.github.io/booty/dec/) (decimal; mirror [here](https://skoolkit.arcadegeek.co.uk/booty/dec/))

To build the current development version of the disassembly, first obtain
[SkoolKit](https://github.com/skoolkid/skoolkit). Then:

    $ skool2html.py -H sources/booty.skool

This builds the hexadecimal version. For decimal, use `-D` instead of `-H`.

To build an assembly language source file that can be fed to an assembler:

    $ skool2asm.py -H sources/booty.skool > booty.asm

Disclaimer
----------

You will need to own the original game in order to disassemble the game code.

1984 [Firebird](https://en.wikipedia.org/wiki/Telecomsoft#Firebird)
