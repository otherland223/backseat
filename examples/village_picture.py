"""Draws the test village from above. Everything is made here, so the pictures can be shown to everybody."""
import cv2
import numpy as np

W, H, CELL = 1280, 720, 72
SIGHT = 5            # how far the hero sees, the same as in the game


def rgb(r, g, b):
    return b, g, r


def _chance(x, y, n):
    return np.random.default_rng((x * 7919 + y * 104729 + n) % 2**32).random()


def _shape(f, points, colour):
    cv2.fillPoly(f, [np.array(points, np.int32)], colour, cv2.LINE_AA)


def _ground(f, at, x, y):
    cx, cy = at(x, y)
    shade = int(10 * _chance(x, y, 1))
    cv2.rectangle(f, (cx - CELL // 2, cy - CELL // 2), (cx + CELL // 2, cy + CELL // 2), rgb(84 + shade, 116 + shade, 72 + shade), -1)
    for n in range(4):
        gx, gy = cx + int(CELL * (_chance(x, y, 10 + n) - 0.5)), cy + int(CELL * (_chance(x, y, 20 + n) - 0.5))
        cv2.line(f, (gx, gy), (gx + 3, gy - 8), rgb(112, 148, 90), 2, cv2.LINE_AA)


def _tree(f, cx, cy, size):
    cv2.ellipse(f, (cx + 8, cy + 24), (30, 11), 0, 0, 360, rgb(58, 84, 54), -1, cv2.LINE_AA)
    cv2.rectangle(f, (cx - 5, cy), (cx + 5, cy + 24), rgb(94, 68, 48), -1)
    for i, c in enumerate((rgb(44, 82, 58), rgb(56, 100, 68), rgb(72, 120, 78))):
        w, top = int((36 - 7 * i) * size), int(cy - 14 - 20 * i)
        _shape(f, [(cx - w, top + 28), (cx + w, top + 28), (cx, top - 20)], c)


def _house(f, cx, cy):
    cv2.rectangle(f, (cx - 74, cy - 30), (cx + 74, cy + 44), rgb(196, 176, 146), -1)
    for x in (-74, -26, 26, 74):
        cv2.line(f, (cx + x, cy - 30), (cx + x, cy + 44), rgb(112, 80, 56), 6)
    _shape(f, [(cx - 92, cy - 26), (cx + 92, cy - 26), (cx + 58, cy - 92), (cx - 58, cy - 92)], rgb(158, 82, 62))
    cv2.rectangle(f, (cx - 14, cy), (cx + 14, cy + 44), rgb(84, 58, 42), -1)
    cv2.rectangle(f, (cx + 38, cy - 8), (cx + 60, cy + 14), rgb(250, 214, 130), -1)


def _person(f, cx, cy, coat, hair, weapon=False):
    cv2.ellipse(f, (cx + 4, cy + 28), (22, 8), 0, 0, 360, rgb(58, 84, 54), -1, cv2.LINE_AA)
    _shape(f, [(cx - 17, cy + 28), (cx + 17, cy + 28), (cx + 11, cy - 8), (cx - 11, cy - 8)], coat)
    cv2.circle(f, (cx, cy - 18), 12, rgb(232, 192, 158), -1, cv2.LINE_AA)
    cv2.ellipse(f, (cx, cy - 21), (13, 11), 0, 180, 360, hair, -1, cv2.LINE_AA)
    if weapon:
        cv2.line(f, (cx + 14, cy + 8), (cx + 32, cy - 24), rgb(226, 230, 236), 5, cv2.LINE_AA)


def _wolf(f, cx, cy, dead):
    c = rgb(98, 102, 112)
    cv2.ellipse(f, (cx, cy + 20), (34, 9), 0, 0, 360, rgb(58, 84, 54), -1, cv2.LINE_AA)
    cv2.ellipse(f, (cx, cy + 4), (30, 14), 0, 0, 360, c, -1, cv2.LINE_AA)
    if dead:
        return
    for x in (-18, -8, 10, 20):
        cv2.line(f, (cx + x, cy + 8), (cx + x, cy + 24), c, 6)
    _shape(f, [(cx - 48, cy - 4), (cx - 24, cy - 18), (cx - 18, cy + 6)], c)
    _shape(f, [(cx - 32, cy - 14), (cx - 24, cy - 30), (cx - 20, cy - 12)], c)
    cv2.line(f, (cx + 28, cy), (cx + 46, cy - 14), c, 8, cv2.LINE_AA)
    cv2.circle(f, (cx - 30, cy - 9), 2, rgb(250, 214, 130), -1)


def _text(f, text, x, y, colour=rgb(236, 232, 222), size=0.72):
    cv2.putText(f, text, (x, y), cv2.FONT_HERSHEY_DUPLEX, size, colour, 1, cv2.LINE_AA)


def draw(game):
    f = np.zeros((H, W, 3), np.uint8)
    hx, hy = game.hero

    def at(x, y):
        return W // 2 + (x - hx) * CELL, H // 2 - (y - hy) * CELL      # north is up
    cells = [(x, y) for y in range(hy - 6, hy + 7) for x in range(hx - 10, hx + 11)]
    for x, y in cells:
        _ground(f, at, x, y)
    farm, places = game.npcs["farmer"], set(game.npcs.values())
    things = [(y, _tree, (*at(x, y), 0.8 + 0.4 * _chance(x, y, 3))) for x, y in cells
              if _chance(x, y, 2) > 0.86 and (x, y) not in places | {game.hero} and max(abs(x - farm[0]), abs(y - farm[1])) > 2]
    things.append((farm[1] + 0.9, _house, at(farm[0] + 1, farm[1] + 1)))
    things.append((farm[1], _person, (*at(*farm), rgb(150, 98, 60), rgb(120, 112, 104))))
    if game.near("wolf", SIGHT):
        things.append((game.npcs["wolf"][1], _wolf, (*at(*game.npcs["wolf"]), game.wolf_hp <= 0)))
    things.append((hy - 0.1, _person, (*at(hx, hy), rgb(62, 92, 146), rgb(92, 62, 40), game.armed)))
    for _, how, args in sorted(things, key=lambda t: -t[0]):          # the nearest last
        how(f, *args)

    # What the hero cannot see is dark: the player knows only what is in the light.
    yy, xx = np.mgrid[0:H, 0:W]
    far = np.maximum(abs(xx - W // 2), abs(yy - H // 2)) / CELL
    f = (f * np.clip(1.25 - 0.75 * (far - SIGHT + 1.2).clip(0), 0.35, 1)[..., None]).clip(0, 255).astype(np.uint8)

    cv2.rectangle(f, (24, H - 40), (224, H - 22), rgb(40, 30, 30), -1)
    cv2.rectangle(f, (24, H - 40), (24 + 2 * max(0, game.hp), H - 22), rgb(178, 58, 52), -1)
    if game.lines:
        box = f[H - 128:H - 24, 260:1020]
        box[:] = (box * 0.25).astype(np.uint8)
        _text(f, game.lines[-1][:62], 284, H - 92)
        if game.talking:
            _text(f, "1  I will help      2  Not my problem", 284, H - 52, rgb(236, 190, 110))
    return f


def save(path, frame):
    cv2.imwrite(str(path), frame)
