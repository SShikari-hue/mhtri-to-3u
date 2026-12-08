"""DEV ONLY: game addresses of the emulated routines for each game version.

MH3_REGION=us (default, MH3 Ultimate USA/EU: the EU code has the same addresses) or jp (Monster Hunter 3G Rev 1,
code.bin from MH3U_CODE). The 3G addresses are the same routines / tables found in the 3G code
(work/regions/xlate.py and byte comparison of the tables, see GAME_DATA.md)."""
import os

REGION = os.environ.get('MH3_REGION', 'us')

JP = {
    # functions
    0x590c80: 0x588024,    # RNG
    0x5dfcb4: 0x5d7180,
    0x41561c: 0x40fb6c,
    0x5f2cb0: 0x5e9fe0,    # story unlock helper
    0x606f3c: 0x5fe108,    # port updateKey
    0x60c4c4: 0x60368c,    # village updateKey
    0x5ab7bc: 0x5a30e4, 0x5ab8a8: 0x5a31d0, 0x5ab8e0: 0x5a3208, 0x5ab920: 0x5a3248,   # RTC
    0x893f38: 0x88a090,    # equipment data lookup
    0x898d7c: 0x88eebc,    # award check
    0x99ac20: 0x9905e0,    # guild card refresh
    # data
    0xc43360: 0xc394c8, 0xc3b978: 0xc31ae0, 0xc406a0: 0xc36808, 0xc40728: 0xc36890, 0xc406c0: 0xc36828,
    0xc1bd40: 0xc11ea8, 0xc179d0: 0xc0db38, 0xc179a8: 0xc0db10, 0xc40738: 0xc368a0, 0xcc0298: 0xcb6168,
    0xbffdb8: 0xbf5f20, 0xbffe7c: 0xbf5fe4, 0xc43370: 0xc394d8,
}
# sUserData block offsets used by the oracles (block coordinates; obj = block - 0x18)
JP_BLK = {0x5E46: 0x62AE, 0x6E74: 0x6E5C, 0x7478: 0x7470}


def A(x):
    return JP[x] if REGION == 'jp' else x


def BLK(o):
    return JP_BLK[o] if REGION == 'jp' else o
