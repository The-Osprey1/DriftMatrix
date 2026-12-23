"""Original Ocean 5.0 sprite sheets. Run this after editing the art to repack the resident."""
from functools import lru_cache
from pathlib import Path
import re

SOURCE = Path(__file__).with_name("ocean-v5.0.ax")
KEY = "KWAORYLGTJICBDVP"
PALETTES = (
    "071733 FFFFF4 FFCA45 FF771B E53730 FFF58C 9CFF7B 27CC79 40EBBE 076461 B6FBFF 49CFFF 2160DD 2B408B 679CE4 C1C9FF",
    "020627 FFFFFA FFE55C FF7834 F13272 FFB382 AAFF67 0797AF 50FFD2 6B34B6 BCFBFF 26DCFF 3375E9 303583 9B87FF FF70CB",
)
# Facing right. Fin poses run 0,1,2,1. Travelling waves use a longer cycle.
# A dot leaves the water visible. Overlays can erase pigment with a hyphen.
NAMES = ("Clownfish", "Sea turtle", "Blue tang", "Whale shark", "Dolphin",
         "Lanternfish", "Moon jelly", "Anglerfish", "Giant squid", "Oarfish")
BODIES = (
    """
    ...........
    .....AA....
    ...AWOOIWA.
    ..ROWOOWOKA
    ..ROIWORWOO
    ...ORWROWO.
    .....OR....
    """,
    """
    .............
    .....LLLG....
    ...LGTGJGJ...
    ..GJGJGJGJ.LL
    .TGGGGGGGGGLK
    ...YYYYYY..GG
    .............
    """,
    """
    ...........
    .....CCBB..
    ...BDKKKBC.
    ..BBKCCBKKC
    ..BKKBBBBBB
    ...DBBBBDD.
    .....DDD...
    """,
    """
    .............B........
    ............BB........
    .......VVIVVIVVIVVIV..
    .....VBIBBBIBBBIBBBBV.
    ....BVBBBIBBIBBBBIBBKB
    .....DDBBBBBBBBDBBBIII
    ........IIIIIIIDIII...
    ..............D.......
    """,
    """
    ........D........
    .......VD........
    .....VVVVVVVV....
    ...VBBBBBBBBKV...
    ..BDDIIIIIIIIIVVV
    ...II...BD.......
    ........D........
    """,
    """
    ............
    .....BBV....
    ...DVBBBDD..
    ..DBDDDDDCW.
    ...DDDDDDBDD
    ....CTCTCTI.
    ......B.....
    """,
    """
    ....III....
    ..ICVVVCI..
    .CVVPPPVVC.
    .BVPPWPPVB.
    .CVICICIVC.
    ...........
    ...........
    ...........
    """,
    """
    ...........
    ...VVV.....
    ..VJJJJB...
    ..JDDWJJB..
    ..DDDADIKKK
    ..JDDJIK...
    ...BBBIKIKW
    ....DDDDDD.
    """,
    """
    ....................
    ............PP..R...
    ...........PRRRRRR..
    ........YYROOOOORRRP
    ........PPWKRRRRRRR.
    ..........IPPPRRR...
    ............RR......
    ....................
    """,
    """
    ...................R...
    ..................R.R..
    ..................RR...
    ..................PPVI.
    ..................IIIKW
    ...................VVV.
    ....................R..
    .....................R.
    """,
)
# Ocean 5.6 redraws the anglerfish: a lit stalk arching to the lure, a round
# dark body with a lit back and shaded belly, an eye, and an underbite of fangs.
ANGLER_56 = """
    ......JJJ..
    .....J...J.
    ....VVVV...
    ..VJJJJIJ..
    .JJJDDDDWKW
    .DDDDDDDKKK
    ..KDDDDDWKW
    ...KKDDDDDD
    """
# Ocean 5.6's rare, cautious visitor: an octopus, mantle first, arms trailing.
# It creeps in, thinks better of it and darts back out (the script turns it).
OCTOPUS_56 = """
    ......YYY..
    .....YYOOY.
    ....YOOOOOR
    ....OOOOOOR
    ...OWKOOOR.
    ..OOOOORR..
    ...........
    ...........
    """
# From 5.6 Bobbin is packed too, in the night palette: two eye stalks, a lit
# lilac crown, a shaded body with a pale highlight, and a flapping teal fin.
BOBBIN_56 = """
    .......
    ...W.W.
    ..PPPP.
    .PPPPK.
    .RYYRR.
    ..JJJ..
    .......
    .......
    """
# A California sea lion for the kelp forest, in its own brown palette: sunlit
# back, wet brown body, dark belly and flippers, eye and pale muzzle.
SEALION_PALETTE = "1E140E FFFFF4 FFCA45 FF771B E53730 FFF58C 9CFF7B 27CC79 40EBBE 076461 E8D2A8 49CFFF 2160DD 7A5232 C99A62 C1C9FF"
SEALION_56 = """
    .............
    .........VVV.
    ....VVVVVVVKV
    ..VVDDDDDDDDI
    .DDDDDDDDDKK.
    ...KKKKK.....
    .............
    .............
    """
TAIL = (((0, 1, "O"), (0, 2, "AO"), (0, 3, "RO"), (1, 4, "R")),
        ((0, 2, "O"), (0, 3, "AO"), (0, 4, "AO"), (0, 5, "R")),
        ((1, 3, "R"), (0, 4, "RO"), (0, 5, "AO"), (0, 6, "O")))
FLUKES = (((0, 2, "V"), (1, 3, "VB"), (2, 4, "BB"), (1, 5, "D")),
          ((0, 2, "V"), (0, 3, "VB"), (1, 4, "BBB"), (0, 5, "DB"), (0, 6, "D")),
          ((1, 3, "V"), (2, 4, "BB"), (1, 5, "DB"), (0, 6, "D"), (0, 7, "D")))


def angler_56(pose):
    # The bulb pulses at the end of the stalk; it stays at (9, 2) so the
    # script's halo lands on it. The tail sweeps and a pectoral fin paddles.
    yield 9, 2, "LAW"[pose]
    yield 0, (3, 4, 2)[pose], "V"
    yield 0, (5, 6, 4)[pose], "V"
    yield 3, (6, 7, 6)[pose], "J" if pose == 2 else "V"


def octopus_56(pose):
    # Three trailing arms ripple back from under the mantle.
    yield from (((0, 5, "RR"), (1, 6, "RR.RRR"), (0, 7, "R...R")),
                ((0, 4, "R"), (0, 5, "R"), (1, 6, "RRR.RR"), (1, 7, "R..R")),
                ((0, 6, "RRR"), (4, 6, "RR"), (1, 7, "R.R.R"), (0, 5, "R")))[pose]


def bobbin_56(pose):
    # Fin up, fin down, and a blink with the fin up.
    yield 0, (3, 4, 3)[pose], "T"
    if pose == 2:
        yield 3, 1, "J.J"


def sealion_56(pose):
    # Rear flippers scull and the fore-flipper strokes.
    yield 0, (3, 4, 2)[pose], "D"
    yield 0, (5, 5, 3)[pose], "K" if pose != 1 else "-"
    yield 6, (5, 6, 5)[pose], "DD" if pose != 2 else "D"


def motion(kind, pose):
    if kind in (0, 2, 5):
        colors = ("AOR", "YAO", "CBV")[(0, 2, 5).index(kind)]
        for x, y, row in TAIL[pose]:
            yield x, y, row.translate(str.maketrans("AOR", colors))
        if kind == 0:
            yield 5, 3 + pose // 2, "A"
        if kind == 5:
            yield 4 + pose * 2, 5, "W"
    elif kind == 1:
        yield 2, 5, "JG"
        yield 1, 5 + pose // 2, "G"
        yield 7, 4, "TT"
        yield 7 - pose, 5, "GG"
        yield 6 - pose, 6, "JG"
        yield 5 - pose, 7, "L"
    elif kind == 3:
        yield from FLUKES[pose]
        yield 12 + pose, 5, "D"
        yield 11 + pose, 6, "DB"
        yield 10 + pose, 7, "D"
    elif kind == 4:
        yield from (((0, 2, "V"), (1, 3, "B"), (0, 4, "D"), (1, 4, "B")),
                    ((0, 4, "VV"), (1, 5, "B"), (0, 6, "D")),
                    ((1, 5, "B"), (0, 6, "VB"), (0, 7, "D")))[pose]
    elif kind == 6:
        for x in (2, 4, 6, 8):
            dx = (x // 2 + pose) % 3 - 1
            yield x, 5, "V"
            yield x + dx, 6, "P" if x in (4, 6) else "B"
            if x in (4, 6):
                yield x + dx - 1, 7, "C"
        if pose == 1:
            yield 1, 4, "-V"
            yield 8, 4, "V-"
        if pose == 2:
            yield 0, 4, "V"
            yield 10, 4, "V"
    elif kind == 7:
        yield 4, 1, "BBBBB"
        yield 7, 0, "BCB"
        yield 9, 1, "C"
        yield 9, 2, "LAW"[pose]
        yield 8, 2, "G" if pose == 1 else "C"
        yield 10, 2, "G"
        yield 0, 3 + pose, "VJ"
        yield 1, 4, "J"
    elif kind == 8:
        for y, color in ((2, "P"), (4, "O"), (6, "R")):
            for i in range(5):
                wave = (0, -1, 0, 1)[(i + y // 2 + pose) % 4] if i < 4 else 0
                yield i * 2, y + wave, color * 2 if i else "Y" + color
    elif kind == 9:
        for i in range(9):
            y = 4 + (0, -1, -1, 0, 1, 1)[(i + pose) % 6]
            yield i * 2, y - 1, "RR"
            yield i * 2, y, "VI" if i % 2 else "II"
            if i >= 4:
                yield i * 2, y + 1, "BB"


def pose_rows(kind, pose, angler=False):
    new = angler and kind == 7
    body = (OCTOPUS_56 if kind == 10 else BOBBIN_56 if kind == 11
            else SEALION_56 if kind == 12 else ANGLER_56 if new else BODIES[kind])
    rows = [list(row.strip()) for row in body.strip().splitlines()]
    assert len(rows) <= 8 and len({len(row) for row in rows}) == 1
    w = len(rows[0])
    rows.extend([list("." * w) for _ in range(8 - len(rows))])
    moves = (octopus_56(pose) if kind == 10 else bobbin_56(pose) if kind == 11
             else sealion_56(pose) if kind == 12
             else angler_56(pose) if new else motion(kind, pose))
    for x, y, strip in moves:
        assert 0 <= x and x + len(strip) <= w and 0 <= y < 8
        rows[y][x:x+len(strip)] = strip.replace("-", ".")
    return rows


def runs(rows):
    for y, row in enumerate(rows):
        x = 0
        while x < len(row):
            end = x + 1
            while end < min(x + 16, len(row)) and row[end] == row[x]:
                end += 1
            if row[x] != ".":
                yield x | ((end - x - 1) << 5) | (y << 9) | (KEY.index(row[x]) << 12)
            x = end


def atlas(angler=False):
    # Store each shared run once. Offsets index bytes, not run counts.
    data = bytearray()
    table = bytearray()
    # From 5.6 the octopus is kind 10, Bobbin 11 and the sea lion 12.
    for kind in range(len(NAMES) + (3 if angler else 0)):
        count = 6 if kind == 9 else 4 if kind == 8 else 3
        poses = [pose_rows(kind, i, angler) for i in range(count)]
        table.append(len(poses[0][0]))
        sets = [set(runs(rows)) for rows in poses]
        common = set.intersection(*sets)
        for layer in [common] + [s - common for s in sets]:
            table.extend(len(data).to_bytes(2, "little"))
            for run in sorted(layer):
                data.extend(run.to_bytes(2, "little"))
        for _ in range(7 - count):
            table.extend(len(data).to_bytes(2, "little"))
    ink = PALETTES + ((SEALION_PALETTE,) if angler else ())
    return [bytes.fromhex(" ".join(ink)), bytes(table), bytes(data)]


# Fixed shoreline contours in screen coordinates. Dots leave open water.
# Keep the middle clear for the foreground swimmer.
REEFS = (
    (
        "FFCC78 FF8554 EB4350 AB344F 77384C 48374F FFE297 D67C4E 117172 134851",
        (
            "........  ........  ........  ........",
            "...10...  ........  ........  ........",
            "01.2..1.  ........  ........  ........",
            ".222.21.  ........  ........  .......8",
            "433.22..  ........  ........  ....8889",
            "54444366  6.......  .....667  ..889999",
            "55554.77  ...7..6.  ....77..  .7999999",
        ),
    ),
    (
        "060A20 101537 151F53 1A3370 24528E 2396A4",
        (
            "........  ........  ........  ........",
            "........  ........  ........  .......4",
            "........  ........  ........  .....332",
            "4.......  ........  ........  ......21",
            "24..5...  ........  ........  ....5421",
            "12322...  ........  ........  ...42111",
            "0111224.  ........  ........  ...21100",
        ),
    ),
)

# Ocean 5.3 keeps the 5.2 silhouettes and palettes but merges neighbouring
# shades, so each frame makes about a third fewer scenery calls.
REEFS_53 = (
    (
        REEFS[0][0],
        (
            "........  ........  ........  ........",
            "...10...  ........  ........  ........",
            "01.2..1.  ........  ........  ........",
            ".222.22.  ........  ........  .......8",
            "333.22..  ........  ........  ....8889",
            "44444366  6.......  .....666  ..889999",
            "55555.77  ...7..6.  ....77..  .9999999",
        ),
    ),
    (
        REEFS[1][0],
        (
            "........  ........  ........  ........",
            "........  ........  ........  .......4",
            "........  ........  ........  .....333",
            "4.......  ........  ........  ......22",
            "22..5...  ........  ........  ....5422",
            "12222...  ........  ........  ...22111",
            "1111222.  ........  ........  ...21111",
        ),
    ),
)


# Ocean 5.7 paints the wreck and the vents from the same stroke list as the
# reef. Each is composed over its reef first, so nothing is drawn twice.
SCENES_57 = (
    (
        "5A7A3A 7C6E5C 5A4E42 3E362F D9773A 241E19 8A5A9A C9AE80",
        (
            "........  ........  ........  ........",
            "........  ........  ........  ......0.",
            "........  ........  .1...2..  ......1.",
            "........  ........  ..3..2..  3.....2.",
            "........  ........  ..3..3..  3..21223",
            "........  ........  42225222  62225223",
            "........  ......77  53333333  3333377.",
        ),
    ),
    (
        "F0EEE2 9A8A78 62574D A8692C 3A332E E8263E F2F0E6 C4C2B2",
        (
            "........  ........  ........  ........",
            "........  ........  ....0...  ........",
            "........  ........  ...12...  ........",
            "........  ........  ...123..  ........",
            "........  .0......  ...1224.  ........",
            "........  12.....5  6.123244  .65.....",
            ".....771  4244...4  44122244  444.....",
        ),
    ),
)


def fewest_strokes(row):
    """Strokes (x, width, ink), at most 8 wide, that paint ``row`` in order.

    A later stroke may cover the middle of an earlier one, so A B A takes two.
    None marks open water, which no stroke may touch.
    """
    @lru_cache(None)
    def best(first, last):
        while first <= last and row[first] is None:
            first += 1
        if first > last:
            return ()
        found = None
        for end in range(first, min(last, first + 7) + 1):
            if row[end] is None:
                break
            if row[end] != row[first]:
                continue
            inner, start = (), first
            for x in range(first, end + 1):
                if row[x] == row[first]:
                    inner += best(start, x - 1)
                    start = x + 1
            plan = ((first, end - first + 1, row[first]),) + inner + best(end + 1, last)
            if found is None or len(plan) < len(found):
                found = plan
        return found
    return best(0, len(row) - 1)


def scenery_bytes(reefs=REEFS_53, scenes=SCENES_57):
    """Four stroke lists (reef, wreck, channel, vents) behind one palette.

    Returns five list boundaries counted in strokes, 32 colours, and the
    strokes as x:5, y:3, width minus one:3, colour:5.
    """
    palette, lists = [], []
    for colors, _ in (*reefs, *scenes):
        palette.append(bytes.fromhex(colors))
    base = [sum(map(len, palette[:i])) // 3 for i in range(4)]
    for i, (_, reef) in enumerate(reefs):
        for scene in (None, scenes[i][1]):
            data = bytearray()
            for y, text in enumerate(reef, 1):
                row = [None if c == "." else base[i] + int(c) for c in text.replace(" ", "")]
                if scene:
                    for x, c in enumerate(scene[y - 1].replace(" ", "")):
                        if c != ".":
                            row[x] = base[2 + i] + int(c)
                assert len(row) == 32
                for x, width, ink in fewest_strokes(tuple(row)):
                    data.extend((x | y << 5, width - 1 | ink << 3))
            lists.append(bytes(data))
    colors = b"".join(palette)
    assert len(colors) == 96
    starts, at = [], 0
    for data in lists:
        starts.append(at)
        at += len(data) // 2
    return bytes((*starts, at)), colors, b"".join(lists)


def art_bytes(reefs=REEFS_53, angler=True):
    """Ocean 5.7's one art table: every separate table cost the panel ~100 B.

    Stroke boundaries 0, scenery colours 5, sprite inks 101, pose index 245
    (offsets count from the table's start), strokes 466, then sprite runs.
    """
    bounds, colors, strokes = scenery_bytes(reefs)
    ink, table, runs_ = atlas(angler)
    assert (len(bounds), len(colors), len(ink), len(table)) == (5, 96, 144, 221)
    base = 466 + len(strokes)
    index = bytearray(table)
    for at in range(0, len(index), 17):
        for slot in range(at + 1, at + 17, 2):
            offset = int.from_bytes(index[slot:slot + 2], "little") + base
            index[slot:slot + 2] = offset.to_bytes(2, "little")
    return bounds + colors + ink + bytes(index) + strokes + runs_


def reef_bytes(reefs=REEFS):
    """Encode horizontal strokes as x:5, y:3, width minus one:3, pigment:5."""
    data = bytearray()
    colors = bytearray()
    for palette, rows in reefs:
        offset = len(colors) // 3
        colors.extend(bytes.fromhex(palette))
        for y, text in enumerate(rows, 1):
            row = text.replace(" ", "")
            assert len(row) == 32
            x = 0
            while x < 32:
                end = x+1
                while end < min(32, x+8) and row[x] == row[end]:
                    end += 1
                if row[x] != ".":
                    ink = offset + int(row[x])
                    data.extend((x | y << 5, end-x-1 | ink << 3))
                x = end
        if not offset:
            split = len(data)
    return bytes(colors + data), len(colors), len(colors)+split


def packed(*, scenery=False, reefs=REEFS, angler=False, combined=False):
    if combined:
        return f'    self.art=bytes("{art_bytes(reefs, angler).hex().upper()}")'
    fields = dict(zip(("ink", "idx", "art"), atlas(angler), strict=True))
    if scenery:
        data, start, split = reef_bytes(reefs)
        fields["reef"] = bytes((start+3, split+3, len(data)+3)) + data
    return "\n".join(f'    self.{name}=bytes("{raw.hex().upper()}")'
                     for name, raw in fields.items())


def build(source=SOURCE):
    src = source.read_text(encoding="utf-8")
    first, last = "# ATLAS START\n", "\n    # ATLAS END"
    reefs = REEFS_53 if re.search(r"\b\w+\.rc=", src) else REEFS
    version = re.search(r"# @version (\d+)\.(\d+)", src)
    angler = version is not None and tuple(map(int, version.groups())) >= (5, 6)
    art = packed(scenery="var reef," in src, reefs=reefs, angler=angler,
                 combined="def scenery(" in src)
    return src.split(first)[0] + first + art + last + src.split(last)[1]


if __name__ == "__main__":
    for name in ("ocean-v5.2.ax", "ocean-v5.3.ax", "ocean-v5.4.ax", "ocean-v5.5.ax", "ocean-v5.6.ax",
                 "ocean-v5.7.ax"):
        current = SOURCE.with_name(name)
        current.write_text(build(current), encoding="utf-8", newline="\n")
