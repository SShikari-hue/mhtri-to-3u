"""Port (Tanzia) key quests by updater case (0x606f3c, case = port phase), decoded from code.bin."""
PCASE = {0x32: [11105, 11109, 11110, 11112], 0x33: [12201], 0x34: [11204, 11205, 11208, 11210], 0x35: [12202],
         0x36: [11306, 11311, 11312, 11317], 0x37: [12401], 0x38: [11411, 11412, 11413], 0x39: [12501],
         0x3a: [11504, 11505, 11508, 11509], 0x3b: [12502], 0x3c: [11609, 11611, 11616, 11618],
         0x3d: [11619, 11622, 11623, 11628], 0x3e: [12701], 0x3f: [11703, 11705, 11710, 11714],
         0x40: [11715, 11720], 0x41: [12801], 0x43: [11824], 0x45: [11825]}
# every port key quest: clearing these is what moves the Tanzia story and the HR on
PORT_KEYS = sorted({q for qs in PCASE.values() for q in qs})
