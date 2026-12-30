"""Draw Scrap Roll's keyboard guide and activation hints as passive Scaleform movies.

The quest chooses the movie. All lettering is original vector artwork, so the
guide works independently of the game language, font mapping and AS3 runtime.
"""
from struct import pack

if __package__:
    from .shutters import DIR, ROOT, FPS, add, box, disk, rect, rounded, shape, tag
else:
    from shutters import DIR, ROOT, FPS, add, box, disk, rect, rounded, shape, tag


# Outlines on a 12-unit cap height. Each subsequent contour cuts a counter.
# The chamfers leave the small bowls open at 720p without a bitmap font.
LETTERS = {
    'A': '0,12 2.8,0 5.6,0 8.4,12 6.3,12 5.7,9.2 2.7,9.2 2.1,12|3.1,7.3 5.3,7.3 4.2,2',
    'B': '0,0 6,0 7.6,1.6 7.6,4.8 6.5,5.8 7.9,7.1 7.9,10.3 6.2,12 0,12'
         '|2,2 2,5 5,5 5.6,4.4 5.6,2.6 5,2|2,6.9 2,10 5.3,10 5.9,9.4 5.9,7.5 5.3,6.9',
    'C': '0,1.9 1.9,0 6.1,0 8,1.9 8,4 6,4 6,2.8 5.2,2 2.8,2 2,2.8 2,9.2 2.8,10 5.2,10 '
         '6,9.2 6,8 8,8 8,10.1 6.1,12 1.9,12 0,10.1',
    'D': '0,0 5.6,0 8,2.4 8,9.6 5.6,12 0,12|2,2 2,10 4.8,10 6,8.8 6,3.2 4.8,2',
    'E': '0,0 7.3,0 7.3,2 2,2 2,5 6.6,5 6.6,6.9 2,6.9 2,10 7.3,10 7.3,12 0,12',
    'F': '0,0 7.3,0 7.3,2 2,2 2,5.2 6.6,5.2 6.6,7.2 2,7.2 2,12 0,12',
    'H': '0,0 2,0 2,5 6,5 6,0 8,0 8,12 6,12 6,7 2,7 2,12 0,12',
    'I': '0,0 2,0 2,12 0,12',
    'J': '5,0 7,0 7,10 5,12 1.8,12 0,10.2 0,8 2,8 2,9.3 2.7,10 4.2,10 5,9.2',
    'K': '0,0 2,0 2,5.5 5.9,0 8.3,0 4.5,5.3 8.5,12 6.1,12 3.2,7 2,8.6 2,12 0,12',
    'L': '0,0 2,0 2,10 7,10 7,12 0,12',
    'M': '0,0 2.4,0 5,6.3 7.6,0 10,0 10,12 8,12 8,4 5.7,9.3 4.3,9.3 2,4 2,12 0,12',
    'N': '0,0 2.1,0 6.3,8 6.3,0 8.3,0 8.3,12 6.2,12 2,4 2,12 0,12',
    'O': '0,2 2,0 6.2,0 8.2,2 8.2,10 6.2,12 2,12 0,10'
         '|2,2.8 2,9.2 2.8,10 5.4,10 6.2,9.2 6.2,2.8 5.4,2 2.8,2',
    'P': '0,0 6.1,0 7.9,1.8 7.9,5.7 6.1,7.5 2,7.5 2,12 0,12'
         '|2,2 2,5.5 5.2,5.5 5.9,4.8 5.9,2.7 5.2,2',
    'R': '0,0 6.1,0 7.9,1.8 7.9,5.4 6.2,7.1 5.8,7.1 8.4,12 6,12 3.6,7.3 2,7.3 2,12 0,12'
         '|2,2 2,5.3 5.2,5.3 5.9,4.6 5.9,2.7 5.2,2',
    'S': '0,1.8 1.8,0 6,0 7.8,1.8 7.8,3.6 5.8,3.6 5.8,2.6 5.2,2 2.6,2 2,2.6 2,4.2 '
         '2.5,4.7 6.4,5.6 8,7.2 8,10.2 6.2,12 1.8,12 0,10.2 0,8.4 2,8.4 2,9.4 2.6,10 '
         '5.4,10 6,9.4 6,7.9 5.4,7.3 1.5,6.4 0,4.9',
    'T': '0,0 8,0 8,2 5,2 5,12 3,12 3,2 0,2',
    'U': '0,0 2,0 2,9.2 2.8,10 5.2,10 6,9.2 6,0 8,0 8,10 6,12 2,12 0,10',
    'V': '0,0 2.2,0 4.3,9.8 6.4,0 8.6,0 5.7,12 2.9,12',
    'W': '0,0 2,0 3.3,9 5,1.7 6.9,1.7 8.6,9 9.9,0 11.9,0 9.9,12 7.5,12 5.95,5.2 '
         '4.4,12 2,12',
    'X': '0,0 2.3,0 4.3,4.2 6.4,0 8.6,0 5.5,5.9 8.8,12 6.4,12 4.3,7.7 2.2,12 0,12 3.2,5.9',
    'Y': '0,0 2.3,0 4.4,5 6.5,0 8.8,0 5.4,7.2 5.4,12 3.4,12 3.4,7.2',
    '3': '0,0 7.6,0 7.6,1.9 4.7,5 6.2,5 7.8,6.6 7.8,10.2 6,12 1.8,12 0,10.2 0,8.5 '
         '2,8.5 2,9.4 2.6,10 5.2,10 5.8,9.4 5.8,7.5 5.2,6.9 2.3,6.9 2.3,5.1 5.1,2 0,2',
    '4': '0,7.5 4.4,0 7,0 7,7.1 8.3,7.1 8.3,9 7,9 7,12 5,12 5,9 0,9|2.3,7.1 5,7.1 5,2.4',
    '6': '0,2 2,0 6,0 7.8,1.8 7.8,3.3 5.8,3.3 5.8,2.6 5.2,2 2.8,2 2,2.8 2,5.3 2.7,4.8 '
         '6.1,4.8 7.9,6.6 7.9,10.2 6.1,12 1.8,12 0,10.2'
         '|2,7.4 2,9.4 2.6,10 5.3,10 5.9,9.4 5.9,7.4 5.3,6.8 2.6,6.8',
    '7': '0,0 7.8,0 7.8,2 3.7,12 1.4,12 5.6,2 0,2',
    '8': '0,1.8 1.8,0 6,0 7.8,1.8 7.8,4.8 6.6,5.9 8,7.2 8,10.2 6.2,12 1.8,12 0,10.2 '
         '0,7.2 1.4,5.9 0,4.8|2,2.6 2,4.4 2.6,5 5.2,5 5.8,4.4 5.8,2.6 5.2,2 2.6,2'
         '|2,7.5 2,9.4 2.6,10 5.4,10 6,9.4 6,7.5 5.4,6.9 2.6,6.9',
    '/': '0,12 4.1,0 6,0 1.9,12',
}


def lettering(label, height, tracking=1.9):
    scale = height / 12
    paths = []
    origin = 0
    for letter in label:
        if letter == ' ':
            origin += 4.2
            continue
        contours = [[tuple(map(float, pair.split(','))) for pair in ring.split()]
                    for ring in LETTERS[letter].split('|')]
        for points in contours:
            paths.append([((origin + x) * scale, y * scale) for x, y in points])
        origin += max(x for x, _ in contours[0]) + tracking
    return paths, (origin - tracking) * scale


INK, PANEL = 0x091910, 0x031A0F
MINT, GREEN = 0x9DFDA8, 0x58F67D
KEY, EDGE = 0xFFE19F, 0xAA6F2B
ORANGE, SUN = 0xFF8828, 0xFFC14C


class Movie:
    def __init__(self):
        self.layers = []

    def paint(self, color, *paths, alpha=255):
        self.layers.append((color, paths, alpha))

    def text(self, label, x, y, height, color, *, center=False, limit=None, tracking=1.9):
        paths, width = lettering(label, height, tracking)
        if limit is not None:
            assert width <= limit, (label, width, limit)
        if center:
            x -= width / 2
        self.paint(color, *[[(x + a, y - height / 2 + b) for a, b in path] for path in paths])

    def key(self, label, x, y, width, height=16, cap=10):
        left, top = x - width / 2, y - height / 2
        self.paint(EDGE, rounded(left, top + 1.5, width, height, 2.4))
        self.paint(KEY, rounded(left, top, width, height, 2.4))
        self.text(label, x, y, cap, INK, center=True, limit=width - 5, tracking=1.55)

    def encode(self):
        # Match shutters.py's transparent 16:9 stage. There is no script, input
        # handler or animation timeline to run while a hint remains on screen.
        body = rect(0, 1280, 0, 720) + pack('<HH', FPS * 256, 1)
        body += tag(69, pack('<I', 8)) + tag(9, bytes(3))
        body += b''.join(shape(i, *layer) for i, layer in enumerate(self.layers, 1))
        body += b''.join(add(i, i) for i in range(1, len(self.layers) + 1)) + tag(1) + tag(0)
        return b'FWS\x0f' + pack('<I', 8 + len(body)) + body


def ball(m, x, y, r):
    m.paint(ORANGE, disk(x, y, r, 28))
    m.paint(SUN, disk(x - .14*r, y - .17*r, .77*r, 24))
    m.paint(0xFFF6DC, disk(x - .33*r, y - .35*r, .24*r, 16))
    m.paint(KEY, box(x - 2.16*r, y - .32*r, .91*r, .21*r),
            box(x - 1.84*r, y + .14*r, .58*r, .21*r))


def panel(m, x, y, width, height):
    # Bracket ends match the shape of the stock tutorial and compass frames.
    m.paint(PANEL, box(x, y, width, height), alpha=211)
    for side, sign in ((x, 1), (x + width, -1)):
        frame = [(0, 0), (9, 0), (9, 2), (2, 2), (2, height - 2),
                 (9, height - 2), (9, height), (0, height)]
        m.paint(GREEN, [(side + sign*a, y + b) for a, b in frame])


def controls(timed):
    rows = [
        ('MOUSE', 'STEER'), ('W S', 'FORWARD / BACK'), ('A D', 'STRAFE'),
        ('SPACE', 'JUMP'), ('E', 'ENTER / EXIT'),
        ('F3', 'MUSIC'), ('F4', 'PARTY HAT'), ('F6', 'END RUN'),
        ('F7', 'RECENTER'), ('HOLD F7', 'ESCAPE'), ('F8', 'TRAVEL'),
    ]
    if not timed:
        rows.append(('ENTER', 'FINISH'))
    m = Movie()
    x, y, width = 1024, 77, 202
    panel(m, x, y, width, 44 + len(rows)*21)
    ball(m, x + 29, y + 15, 7.5)
    m.text('CONTROLS', x + 45, y + 15, 11, GREEN, tracking=2.8)
    m.paint(GREEN, box(x + 133, y + 14, width - 145, 1.5), box(x + 12, y + 29, width - 24, 1),
            box(x + 12, y + 140, width - 24, 1), alpha=146)
    for i, (key, action) in enumerate(rows):
        cy = y + 43 + i * 21 + (4 if i >= 5 else 0)
        if key in ('W S', 'A D'):
            m.key(key[0], x + 25, cy, 23)
            m.key(key[2], x + 51, cy, 23)
        else:
            w = 52 if key in ('MOUSE', 'SPACE', 'ENTER', 'HOLD F7') else 32
            m.key(key, x + 38, cy, w, cap=9 if key == 'HOLD F7' else 10)
        m.text(action, x + 72, cy, 11, MINT, limit=width - 83)
    return m


def prompt(kind):
    m = Movie()
    label = {'Hat': 'WEAR PARTY HAT', 'Start': 'START SCRAP ROLL', 'Door': 'USE DOOR'}[kind]
    height = 15
    text_width = lettering(label, height)[1]
    keys_width = 115 if kind == 'Start' else 27
    # Leave space between the divider and the ball's two speed lines.
    icon_width = 48 if kind == 'Start' else 44
    width = 14 + keys_width + 12 + text_width + 11 + icon_width
    left, cy = 640 - width / 2, 519
    panel(m, left, cy - 22, width, 44)
    m.key('E', left + 27.5, cy, 27, 24, 15)
    if kind == 'Start':
        m.text('/', left + 49, cy, 14, MINT)
        m.key('ENTER', left + 97, cy, 64, 24, 14)
    m.text(label, left + 26 + keys_width, cy, height, MINT)
    x = left + width - 26
    m.paint(GREEN, box(left + width - icon_width, cy - 11, 1, 22), alpha=135)
    if kind == 'Start':
        ball(m, x + 4, cy, 9.5)
    elif kind == 'Hat':
        m.paint(GREEN, [(x-10, cy+9), (x, cy-10), (x+10, cy+9)])
        m.paint(0x157658, [(x-7, cy+3), (x+4, cy-2), (x+6, cy+2), (x-9, cy+8)])
        m.paint(KEY, disk(x, cy-10, 2.8, 16), rounded(x-11, cy+8, 22, 3, 1.5))
    else:
        m.paint(GREEN, [(x-9, cy+11), (x-9, cy-11), (x+8, cy-11), (x+8, cy+11),
                        (x+6, cy+11), (x+6, cy-9), (x-7, cy-9), (x-7, cy+11)])
        m.paint(MINT, [(x-6, cy-8), (x+3, cy-5), (x+3, cy+12), (x-6, cy+10)])
        m.paint(INK, disk(x+.5, cy+3, 1.35, 12))
    return m


def files():
    movies = {'Keys': controls(False), 'TimedKeys': controls(True)}
    movies.update({key: prompt(key) for key in ('Hat', 'Start', 'Door')})
    return {f'Interface/ScrapRoll{key}.swf': movie.encode() for key, movie in movies.items()}


if __name__ == '__main__':
    DIR.mkdir(parents=True, exist_ok=True)
    for path, data in files().items():
        file = ROOT / 'build/Arcade' / path
        assert file.resolve().parent == DIR.resolve() and not file.is_symlink()
        file.write_bytes(data)
        print(file.name, len(data))
