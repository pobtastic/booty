#!/usr/bin/env python3
# Copyright 2026 Paul Maddern (paul@arcadegeek.co.uk)
import sys
import os
import argparse
import difflib
import re
from collections import OrderedDict

try:
    from skoolkit.snapshot import get_snapshot
    from skoolkit import tap2sna, sna2skool
except ImportError:
    SKOOLKIT_HOME = os.environ.get('SKOOLKIT_HOME')
    if not SKOOLKIT_HOME:
        sys.stderr.write('SKOOLKIT_HOME is not set; aborting\n')
        sys.exit(1)
    if not os.path.isdir(SKOOLKIT_HOME):
        sys.stderr.write('SKOOLKIT_HOME={}; directory not found\n'.format(SKOOLKIT_HOME))
        sys.exit(1)
    sys.path.insert(0, SKOOLKIT_HOME)
    from skoolkit.snapshot import get_snapshot
    from skoolkit import tap2sna, sna2skool

BOOTY_HOME = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD_DIR = '{}/sources'.format(BOOTY_HOME)
BOOTY_Z80 = '{}/Booty.z80'.format(BOOTY_HOME)
BOOTY_CTL = '{}/booty.ctl'.format(BUILD_DIR)

DEFAULT_ROOM_DATA = 0xABD6
DEFAULT_ROOM_DATA_END = 0xBAA2
ROOM_TABLE = 0xBAAB

ROOM_NAMES = (
    'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine',
    'Ten', 'Eleven', 'Twelve', 'Thirteen', 'Fourteen', 'Fifteen', 'Sixteen',
    'Seventeen', 'Eighteen', 'Nineteen', 'Twenty', 'TwentyOne'
)


class Booty:
    def __init__(self, snapshot):
        self.snapshot = snapshot

    def address(self, addr):
        return self.snapshot[addr] + self.snapshot[addr + 0x01] * 0x100

    def movement(self, byte):
        return { 0x00: 'NONE', 0x01: '+1', 0xFF: '-1'}.get(byte, 'UNKNOWN')

    def get_room_data(self):
        lines = []
        for id in range(21, 0, -1):
            room_data = self.address(ROOM_TABLE + (21 - id) * 0x02)
            lines.append(f"g ${room_data:04X} Data: Room #{id:02d}")
            lines.append(f"@ ${room_data:04X} label=Data_Room{ROOM_NAMES[id - 1]}")
            if id == 21:
                lines.append(f"D ${room_data:04X} Note; although this room is present in code, it's unreachable and fairly")
                lines.append(f". \"broken\". See #LINK(Rooms#room_{id:02d})(Room #{id:02d}).")
            else:
                lines.append(f"D ${room_data:04X} See #LINK(Rooms#room_{id:02d})(Room #{id:02d}).")
            lines.append(f'N ${room_data:04X} #IMG(scr/room-bare-{id:02d},room-bare-{id:02d})')
            self.add_room(lines, room_data)
            lines.append("")
        return '\n'.join(lines)

    def get_default_room_data(self):
        lines = []
        addr = DEFAULT_ROOM_DATA
        for id in range(21, 0, -1):
            buffer = self.address(ROOM_TABLE + (21 - id) * 0x02)
            lines.append(f"g ${addr:04X} Default Data: Room #{id:02d}")
            lines.append(f"@ ${addr:04X} label=Default_Room{ROOM_NAMES[id - 1]}")
            lines.append(f"D ${addr:04X} The starting state of #LINK(Rooms#room_{id:02d})(Room #{id:02d}).")
            lines.append(f". #R$AA97 copies this to #R${buffer:04X} at the start of each game.")
            addr = self.add_room(lines, addr)
            if id == 1:
                lines.append(f"N ${addr:04X} This marks the end of the default room data.")
                lines.append(f"B ${addr:04X},$01 Terminator.")
                addr += 0x01
                if addr < DEFAULT_ROOM_DATA_END:
                    lines.append(f"B ${addr:04X},${DEFAULT_ROOM_DATA_END - addr:02X}")
            lines.append("")
        return '\n'.join(lines)

    def check_rooms(self):
        with open(BOOTY_CTL) as f:
            ctl = get_blocks(f.read())
        differences = 0
        for name, snippet in (
            ('room_data', self.get_room_data()),
            ('default_room_data', self.get_default_room_data())
        ):
            blocks = get_blocks(snippet)
            if not any(ctl.get(a, [''])[0] == b[0] for a, b in blocks.items()):
                print(f'{name}: not in booty.ctl')
                continue
            changed = 0
            for addr, block in blocks.items():
                diff = list(difflib.unified_diff(
                    ctl.get(addr, []), block, f'booty.ctl ${addr}', f'{name} ${addr}', n=0, lineterm=''
                ))
                if diff:
                    changed += 1
                    print('\n'.join(diff))
            print(f'{name}: {len(blocks) - changed} of {len(blocks)} rooms match')
            differences += changed
        return 1 if differences else 0

    def add_sprite(self, lines, addr, udgs):
        lines.append(f"B ${addr:04X},$02 Coordinates: #N(#PEEK(#PC))/ #N(#PEEK(#PC+$01)).")
        lines.append(f"B ${addr + 0x02:04X},$02 Horizontal/ vertical offset: #N(#PEEK(#PC))/ #N(#PEEK(#PC+$01)).")
        lines.append(f"B ${addr + 0x04:04X},$01 Horizontal movement: {self.movement(self.snapshot[addr + 0x04])}.")
        lines.append(f"B ${addr + 0x05:04X},$01 Vertical movement: {self.movement(self.snapshot[addr + 0x05])}.")
        lines.append(f"B ${addr + 0x06:04X},$01 UDG: #R(${udgs:04X}+(#PEEK(#PC))*$08) (#N(#PEEK(#PC))).")
        lines.append(f"B ${addr + 0x07:04X},$02 Sprite width/ height: #N(#PEEK(#PC))/ #N(#PEEK(#PC+$01)).")
        lines.append(f"B ${addr + 0x09:04X},$01 Colour: #INK(#PEEK(#PC)).")

    def add_room(self, lines, room_data):
        lines.append(f"N ${room_data:04X} The first seven bytes relate to the colours the room uses. See #R$AB44.")
        lines.append(f"B ${room_data:04X},$01 Key Colour: #INK(#PEEK(#PC)).")
        room_data += 0x01
        lines.append(f"B ${room_data:04X},$01 Closed Door Colour: #INK(#PEEK(#PC)).")
        room_data += 0x01
        lines.append(f"B ${room_data:04X},$01 Unused?: #INK(#PEEK(#PC)).")
        room_data += 0x01
        lines.append(f"B ${room_data:04X},$01 Scaffolding Colour: #INK(#PEEK(#PC)).")
        room_data += 0x01
        lines.append(f"B ${room_data:04X},$01 Border Colour: #INK(#PEEK(#PC)).")
        room_data += 0x01
        lines.append(f"B ${room_data:04X},$01 Paper Colour: #INK(#PEEK(#PC)).")
        room_data += 0x01
        lines.append(f"B ${room_data:04X},$01 Ladder Colour: #INK(#PEEK(#PC)).")
        room_data += 0x01
        lines.append(f"B ${room_data:04X},$01 Terminator.")
        room_data += 0x01
        lines.append(f"N ${room_data:04X} Room scaffolding:")
        count = 0x01
        while self.snapshot[room_data] != 0xFF:
            lines.append(f"N ${room_data:04X} Scaffold #{count:02d}.")
            lines.append(f"B ${room_data:04X},$02 Start Coordinates: #N(#PEEK(#PC))/ #N(#PEEK(#PC+$01)).")
            room_data += 0x02
            lines.append(f"B ${room_data:04X},$01 Length: #N(#PEEK(#PC)).")
            room_data += 0x01
            count += 0x01
        lines.append(f"B ${room_data:04X},$01 Terminator.")

        room_data += 0x01

        lines.append(f"N ${room_data:04X} Doors:")
        count = 0x01
        while self.snapshot[room_data] != 0xFF:
            lines.append(f"N ${room_data:04X} Door #{count:02d}.")
            lines.append(f"B ${room_data:04X},$02 Coordinates: #N(#PEEK(#PC))/ #N(#PEEK(#PC+$01)).")
            room_data += 0x02
            lines.append(f"B ${room_data:04X},$01 Colour: #INK(#PEEK(#PC)).")
            room_data += 0x01
            lines.append(f"B ${room_data:04X},$01 Leads to room: #N(#PEEK(#PC)).")
            room_data += 0x01
            count += 0x01
        lines.append(f"B ${room_data:04X},$01 Terminator.")

        room_data += 0x01

        lines.append(f"N ${room_data:04X} Ladders:")
        count = 0x01
        while self.snapshot[room_data] != 0xFF:
            lines.append(f"N ${room_data:04X} Ladder #{count:02d}.")
            lines.append(f"B ${room_data:04X},$02 Coordinates: #N(#PEEK(#PC))/ #N(#PEEK(#PC+$01)).")
            room_data += 0x02
            count += 0x01
        lines.append(f"B ${room_data:04X},$01 Terminator.")

        room_data += 0x01

        lines.append(f"N ${room_data:04X} Keys and locked doors.")
        count = 0x01
        while self.snapshot[room_data] != 0xFF:
            lines.append(f"N ${room_data:04X} Key/ Door #{count:02d}.")
            lines.append(f"B ${room_data:04X},$02 Locked-door coordinates: #N(#PEEK(#PC))/ #N(#PEEK(#PC+$01)).")
            room_data += 0x02
            lines.append(f"B ${room_data:04X},$02 Key coordinates: #N(#PEEK(#PC))/ #N(#PEEK(#PC+$01)).")
            room_data += 0x02
            lines.append(f"B ${room_data:04X},$01 Key ID: #N(#PEEK(#PC)).")
            room_data += 0x01
            lines.append(f"B ${room_data:04X},$01 Collected: #MAP(#PEEK(#PC))(?,$00:YES,$01:YES,$03:NO).")
            room_data += 0x01
            count += 0x01
        lines.append(f"B ${room_data:04X},$01 Terminator.")

        room_data += 0x01

        lines.append(f"N ${room_data:04X} Portholes:")
        count = 0x01
        while self.snapshot[room_data] != 0xFF:
            lines.append(f"N ${room_data:04X} Porthole #{count:02d}.")
            lines.append(f"B ${room_data:04X},$02 Coordinates: #N(#PEEK(#PC))/ #N(#PEEK(#PC+$01)).")
            room_data += 0x02
            lines.append(f"B ${room_data:04X},$01 UDG: #R($914C+(#PEEK(#PC))*$08) (#N(#PEEK(#PC))).")
            room_data += 0x01
            count += 0x01
        lines.append(f"B ${room_data:04X},$01 Terminator.")

        room_data += 0x01

        lines.append(f"N ${room_data:04X} Pirates:")
        count = 0x01
        while self.snapshot[room_data] != 0xFF:
            lines.append(f"N ${room_data:04X} Pirate #{count:02d}.")
            self.add_sprite(lines, room_data, 0x8E28)
            lines.append(f"B ${room_data + 0x0A:04X},$01 Not used by the game.")
            lines.append(f"B ${room_data + 0x0B:04X},$01 Previous horizontal offset: #N(#PEEK(#PC)).")
            lines.append(f"B ${room_data + 0x0C:04X},$01 Not used by the game.")
            lines.append(f"B ${room_data + 0x0D:04X},$02 Previous coordinates: #N(#PEEK(#PC))/ #N(#PEEK(#PC+$01)).")
            lines.append(f"B ${room_data + 0x0F:04X},$01 Previous vertical offset: #N(#PEEK(#PC)).")
            room_data += 0x10
            count += 0x01
        lines.append(f"B ${room_data:04X},$01 Terminator.")

        room_data += 0x01

        lines.append(f"N ${room_data:04X} Items:")
        count = 0x01
        while self.snapshot[room_data] != 0xFF:
            lines.append(f"N ${room_data:04X} Item #{count:02d}.")
            lines.append(f"B ${room_data:04X},$02 Coordinates: #N(#PEEK(#PC))/ #N(#PEEK(#PC+$01)).")
            room_data += 0x02
            lines.append(f"B ${room_data:04X},$02 Sprite width/ height: #N(#PEEK(#PC))/ #N(#PEEK(#PC+$01)).")
            room_data += 0x02
            lines.append(f"B ${room_data:04X},$01 Colour: #INK(#PEEK(#PC)).")
            room_data += 0x01
            lines.append(f"B ${room_data:04X},$01 Collected: #MAP(#PEEK(#PC))(?,$00:YES,$01:NO).")
            room_data += 0x01
            lines.append(f"B ${room_data:04X},$01 UDG: #R($8378+(#PEEK(#PC))*$08) (#N(#PEEK(#PC))).")
            room_data += 0x01
            count += 0x01
        lines.append(f"B ${room_data:04X},$01 Terminator.")
        room_data += 0x01

        lines.append(f"N ${room_data:04X} Furniture:")
        count = 0x01
        while self.snapshot[room_data] != 0xFF:
            lines.append(f"N ${room_data:04X} Item #{count:02d}.")
            lines.append(f"B ${room_data:04X},$02 Coordinates: #N(#PEEK(#PC))/ #N(#PEEK(#PC+$01)).")
            room_data += 0x02
            lines.append(f"B ${room_data:04X},$01 UDG: #R($8678+(#PEEK(#PC))*$08) (#N(#PEEK(#PC))).")
            room_data += 0x01
            lines.append(f"B ${room_data:04X},$01 Colour: #INK(#PEEK(#PC)).")
            room_data += 0x01
            count += 0x01
        lines.append(f"B ${room_data:04X},$01 Terminator.")
        room_data += 0x01

        lines.append(f"N ${room_data:04X} Lifts:")
        count = 0x01
        while self.snapshot[room_data] != 0xFF:
            lines.append(f"N ${room_data:04X} Lift #{count:02d}.")
            self.add_sprite(lines, room_data, 0xF17B)
            if self.snapshot[room_data + 0x04]:
                limits = (('Left', 'column'), ('Right', 'column'))
            else:
                limits = (('Top', 'row'), ('Bottom', 'row'))
            for offset, (name, unit) in zip((0x0A, 0x0C), limits):
                lines.append(f"B ${room_data + offset:04X},$02 {name} limit ({unit}/ offset): #N(#PEEK(#PC))/ #N(#PEEK(#PC+$01)).")
            lines.append(f"B ${room_data + 0x0E:04X},$02 Not used by the game.")
            room_data += 0x10
            count += 0x01
        lines.append(f"B ${room_data:04X},$01 Terminator.")
        room_data += 0x01

        lines.append(f"N ${room_data:04X} Disappearing floors:")
        count = 0x01
        while self.snapshot[room_data] != 0xFF:
            lines.append(f"N ${room_data:04X} Instance #{count:02d}.")
            lines.append(f"B ${room_data:04X},$02 Coordinates: #N(#PEEK(#PC))/ #N(#PEEK(#PC+$01)).")
            room_data += 0x02
            lines.append(f"B ${room_data:04X},$01 Width: #N(#PEEK(#PC)&$7F)")
            lines.append(". (#IF(#PEEK(#PC) >> 7)(DISAPPEARED,VISIBLE)).")
            room_data += 0x01
            lines.append(f"B ${room_data:04X},$01 Limit for \"VISIBLE\" timer.")
            room_data += 0x01
            lines.append(f"B ${room_data:04X},$01 Limit for \"DISAPPEARED\" timer.")
            room_data += 0x01
            lines.append(f"B ${room_data:04X},$01 Floor change timer.")
            room_data += 0x01
            count += 0x01
        lines.append(f"B ${room_data:04X},$01 Terminator.")
        room_data += 0x01

        return room_data


def get_blocks(text):
    blocks = {}
    for block in re.split(r'\n\s*\n', text):
        lines = block.strip('\n').split('\n')
        match = re.match(r'[bcgistuw] \$([0-9A-F]{4})', lines[0])
        if match:
            blocks[match.group(1)] = lines
    return blocks


def run(subcommand):
    if not os.path.isdir(BUILD_DIR):
        os.mkdir(BUILD_DIR)
    if not os.path.isfile(BOOTY_Z80):
        tap2sna.main(('-d', BUILD_DIR, '@{}/booty.t2s'.format(BOOTY_HOME)))
    booty = Booty(get_snapshot(BOOTY_Z80))
    if subcommand == 'check_rooms':
        sys.exit(booty.check_rooms())
    ctlfile = '{}/{}.ctl'.format(BUILD_DIR, subcommand)
    with open(ctlfile, 'wt') as f:
        f.write(getattr(booty, methods[subcommand][0])())


###############################################################################
# Begin
###############################################################################
methods = OrderedDict((
    ('room_data', ('get_room_data', 'Room Data (48331-52116)')),
    ('default_room_data', ('get_default_room_data', 'Default Room Data (43990-47777)')),
    ('check_rooms', ('check_rooms', 'Compare the room data with booty.ctl (writes nothing)')),
))
subcommands = '\n'.join('  {} - {}'.format(k, v[1]) for k, v in methods.items())
parser = argparse.ArgumentParser(
    usage='%(prog)s SUBCOMMAND',
    description="Produce or check ctl file snippets for \"Booty\". SUBCOMMAND must be one of:\n\n{}".format(
        subcommands),
    formatter_class=argparse.RawTextHelpFormatter,
    add_help=False
)
parser.add_argument('subcommand', help=argparse.SUPPRESS, nargs='?')
namespace, unknown_args = parser.parse_known_args()
if unknown_args or namespace.subcommand not in methods:
    parser.exit(2, parser.format_help())
run(namespace.subcommand)
