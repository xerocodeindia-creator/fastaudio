"""Coloured 3D (voxel) environments for character / impact / stack scenes:
sky gradient + sun + drifting clouds, a ground plane, and blocky props (trees, buildings, shop, bank, home, office...).
Infographic data scenes stay black; these 3D scenes get colour and a world around the characters."""
import math
import numpy as np, cv2
from .render import W, H

# sky top, sky bottom, ground, ground edge
ENVS = {
    "street":  ((92, 170, 245), (198, 228, 255), (120, 124, 132), (96, 100, 108)),
    "park":    ((86, 168, 250), (196, 232, 255), (98, 178, 82), (78, 150, 66)),
    "city":    ((255, 150, 110), (255, 214, 160), (110, 112, 122), (88, 90, 98)),
    "night":   ((14, 20, 52), (58, 44, 104), (40, 44, 60), (30, 32, 46)),
    "shop":    ((255, 214, 150), (255, 238, 200), (196, 150, 104), (170, 126, 86)),
    "bank":    ((120, 176, 236), (214, 234, 252), (206, 206, 214), (176, 176, 186)),
    "home":    ((120, 190, 250), (214, 238, 255), (112, 186, 90), (90, 160, 72)),
    "office":  ((214, 228, 240), (240, 246, 250), (150, 120, 92), (126, 100, 76)),
    "village": ((255, 186, 110), (255, 226, 170), (176, 150, 80), (150, 126, 66)),
    "studio":  ((44, 26, 98), (20, 92, 150), (26, 36, 70), (20, 28, 56)),
}
ALIAS = {"road": "street", "market": "shop", "bazaar": "shop", "garden": "park", "house": "home", "ghar": "home", "dukaan": "shop",
         "farm": "village", "gaon": "village", "sheher": "city"}


def name(env):
    e = str(env or "").lower().strip()
    e = ALIAS.get(e, e)
    return e if e in ENVS else None


_GRADS = {}


def sky(env, t):
    top, bot, _, _ = ENVS[env]
    if env not in _GRADS:
        y = np.linspace(0, 1, H)[:, None, None]
        g = np.array(top, np.float32) * (1 - y) + np.array(bot, np.float32) * y
        _GRADS[env] = np.repeat(g, W, axis=1).astype(np.uint8)
    img = _GRADS[env].copy()
    if env in ("night", "studio"):
        for i in range(40):  # stars / sparkles
            x = (i * 97 + 31) % W; y = (i * 53 + 17) % 900 + 60; a = 0.5 + 0.5 * math.sin(t * 2 + i)
            cv2.circle(img, (x, y), 2 if i % 3 else 3, tuple(int(200 + 55 * a) for _ in range(3)), -1, cv2.LINE_AA)
        if env == "night":
            cv2.circle(img, (820, 330), 70, (250, 244, 214), -1, cv2.LINE_AA)
        else:
            ov = img.copy()
            for k in range(5):
                ang = t * 0.25 + k * 1.25
                p1 = (int(W / 2 + 1400 * math.cos(ang)), int(-200 + 1400 * math.sin(ang)))
                p2 = (int(W / 2 + 1400 * math.cos(ang + 0.12)), int(-200 + 1400 * math.sin(ang + 0.12)))
                cv2.fillConvexPoly(ov, np.array([[W // 2, -200], p1, p2], np.int32), (120, 90, 200))
            cv2.addWeighted(ov, 0.18, img, 0.82, 0, dst=img)
    else:
        sun = (255, 236, 170) if env != "city" else (255, 210, 120)
        ov = img.copy(); cv2.circle(ov, (840, 300), 160, sun, -1, cv2.LINE_AA)
        cv2.addWeighted(ov, 0.35, img, 0.65, 0, dst=img)
        cv2.circle(img, (840, 300), 72, sun, -1, cv2.LINE_AA)
        for i, (cx, cy, s) in enumerate([(150, 260, 1.0), (520, 180, 0.8), (900, 420, 0.7), (330, 470, 0.6)]):
            x = int((cx + t * (18 + 6 * i)) % (W + 400) - 200)
            for dx, dy, r in ((0, 0, 46), (50, -18, 58), (110, 0, 44), (55, 14, 48)):
                cv2.circle(img, (int(x + dx * s), int(cy + dy * s)), int(r * s), (252, 252, 255), -1, cv2.LINE_AA)
    return img


def ground_boxes(env):
    _, _, g, e = ENVS[env]
    out = [("ground", -90, -0.6, -70, 180, 0.6, 95, g, 0.0, 0.0)]
    if env in ("street", "city"):
        out.append(("road", -90, -0.55, -8, 180, 0.6, 9, (70, 72, 80), 0.0, 0.0))
        for i in range(-8, 9):
            out.append((f"dash{i}", i * 10, -0.5, -4, 4, 0.6, 0.7, (240, 240, 240), 0.0, 0.0))
    return out


def B(n, x, y, z, w, h, d, c):
    return (n, x, y, z, w, h, d, c, 0.0, 0.0)


def tree(n, x, z, s=1.0, t=0.0, leaf=(64, 160, 70)):
    sw = 0.25 * math.sin(t * 1.4 + x)
    dark = tuple(int(v * 0.8) for v in leaf)
    return [B(n + "tr", x - 1 * s, 0, z - 1 * s, 2 * s, 9 * s, 2 * s, (120, 82, 50)),
            B(n + "l1", x - 5 * s + sw, 8 * s, z - 4.5 * s, 10 * s, 5 * s, 9 * s, leaf),
            B(n + "l2", x - 3.5 * s + sw * 1.4, 12.5 * s, z - 3.2 * s, 7 * s, 4 * s, 6.5 * s, dark),
            B(n + "l3", x - 2 * s + sw * 1.8, 16 * s, z - 2 * s, 4 * s, 2.6 * s, 4 * s, leaf)]


def bush(n, x, z, c=(74, 170, 76)):
    return [B(n, x - 2.5, 0, z - 2, 5, 3, 4, c), B(n + "f", x - 0.6, 3, z - 0.6, 1.2, 1.2, 1.2, (240, 90, 120))]


def building(n, x, z, w, h, c, t=0.0):
    out = [B(n, x, 0, z, w, h, 8, c), B(n + "roof", x - 0.5, h, z - 0.5, w + 1, 1, 9, tuple(int(v * 0.75) for v in c))]
    rows = int(h // 5)
    for r in range(rows):
        for k in range(int(w // 4)):
            lit = (r * 3 + k + int(t * 0.5)) % 5 != 0
            out.append(B(f"{n}w{r}_{k}", x + 1 + k * 4, 2 + r * 5, z + 8.02, 2.2, 2.6, 0.15, (255, 232, 150) if lit else (60, 80, 110)))
    return out


def lamp(n, x, z):
    return [B(n, x - 0.4, 0, z - 0.4, 0.8, 14, 0.8, (60, 62, 70)), B(n + "h", x - 1.6, 14, z - 1, 3.2, 1, 2, (255, 226, 140))]


def bench(n, x, z):
    return [B(n + "s", x - 4, 2.2, z - 1.2, 8, 0.6, 2.4, (150, 96, 56)), B(n + "b", x - 4, 3.4, z - 1.4, 8, 2, 0.5, (150, 96, 56)),
            B(n + "l1", x - 3.6, 0, z - 1, 0.6, 2.2, 2, (60, 60, 64)), B(n + "l2", x + 3, 0, z - 1, 0.6, 2.2, 2, (60, 60, 64))]


def car(n, x, z, c=(230, 70, 80)):
    return [B(n, x - 6, 1, z - 2.6, 12, 3, 5.2, c), B(n + "t", x - 3.5, 4, z - 2.3, 7, 2.4, 4.6, tuple(int(v * 0.85) for v in c)),
            B(n + "g", x - 3.3, 4.3, z + 2.31, 6.6, 1.8, 0.1, (150, 200, 240)),
            B(n + "w1", x - 4.8, 0, z + 2.0, 2.4, 2.4, 1, (30, 30, 34)), B(n + "w2", x + 2.4, 0, z + 2.0, 2.4, 2.4, 1, (30, 30, 34))]


def shop(n, x, z):
    out = [B(n, x - 12, 0, z - 6, 24, 14, 6, (250, 236, 210)), B(n + "c", x - 10, 0, z + 1, 20, 4.5, 3, (180, 110, 60))]
    for i in range(6):
        out.append(B(f"{n}aw{i}", x - 12 + i * 4, 14, z, 4, 1.4, 4, (230, 70, 70) if i % 2 == 0 else (250, 250, 250)))
    cols = [(255, 196, 60), (90, 160, 255), (34, 197, 120), (240, 110, 150), (255, 140, 60)]
    for r in range(3):
        for k in range(8):
            out.append(B(f"{n}p{r}_{k}", x - 10 + k * 2.5, 5 + r * 3, z - 5, 1.8, 2.2, 1.6, cols[(r + k) % 5]))
    return out


def bank(n, x, z):
    out = [B(n, x - 16, 0, z - 6, 32, 16, 6, (240, 236, 226)), B(n + "rf", x - 17, 16, z - 7, 34, 2.4, 8, (210, 200, 180)),
           B(n + "st", x - 17, 0, z, 34, 1, 3, (220, 216, 206))]
    for i in range(5):
        out.append(B(f"{n}col{i}", x - 14 + i * 7, 1, z - 1, 2, 15, 2, (250, 248, 240)))
    out.append(B(n + "atm", x + 18, 0, z - 2, 4, 8, 3, (40, 90, 170)))
    out.append(B(n + "atms", x + 18.6, 4.5, z + 1.02, 2.8, 2, 0.1, (120, 220, 255)))
    return out


def house(n, x, z, c=(240, 200, 150)):
    out = [B(n, x - 8, 0, z - 6, 16, 10, 12, c)]
    for i in range(4):
        out.append(B(f"{n}r{i}", x - 9 + i * 1.5, 10 + i * 1.6, z - 7 + i * 0.4, 18 - i * 3, 1.6, 13, (190, 70, 60)))
    out += [B(n + "d", x - 1.5, 0, z + 6.02, 3, 6, 0.15, (120, 76, 44)), B(n + "w1", x - 6, 4, z + 6.02, 3, 3, 0.15, (150, 210, 255)),
            B(n + "w2", x + 3, 4, z + 6.02, 3, 3, 0.15, (150, 210, 255))]
    return out


def office(n, x, z):
    out = [B(n + "wall", -40, 0, z - 8, 80, 26, 1, (226, 232, 240))]
    for i in range(4):
        out.append(B(f"{n}win{i}", -30 + i * 16, 8, z - 6.9, 12, 12, 0.2, (160, 210, 250)))
    out += [B(n + "desk", x - 8, 4, z, 16, 1, 6, (150, 106, 70)), B(n + "dl", x - 7, 0, z + 0.5, 1, 4, 1, (90, 70, 50)),
            B(n + "dr", x + 6, 0, z + 0.5, 1, 4, 1, (90, 70, 50)), B(n + "mon", x - 3, 5, z + 1, 6, 4, 0.6, (30, 32, 40)),
            B(n + "scr", x - 2.6, 5.4, z + 1.62, 5.2, 3.2, 0.1, (90, 190, 255)),
            B(n + "pot", x + 10, 0, z + 1, 2.4, 2.4, 2.4, (200, 110, 70)), B(n + "plant", x + 9.4, 2.4, z + 0.4, 3.6, 4, 3.6, (60, 160, 80))]
    return out


def hut(n, x, z):
    out = [B(n, x - 7, 0, z - 5, 14, 8, 10, (210, 170, 110))]
    for i in range(4):
        out.append(B(f"{n}r{i}", x - 8 + i * 1.6, 8 + i * 1.5, z - 6 + i * 0.5, 16 - i * 3.2, 1.5, 11, (200, 160, 70)))
    out.append(B(n + "d", x - 1.5, 0, z + 5.02, 3, 5, 0.15, (100, 70, 40)))
    return out


def layout(env, t=0.0):
    """Scenery boxes around the stage (characters stand near x=0, z=0)."""
    e = env; out = []
    if e in ("street", "city"):
        out += building("b1", -34, -36, 14, 34, (230, 120, 100), t) + building("b2", -16, -42, 12, 44, (120, 150, 220), t)
        out += building("b3", 6, -40, 14, 30, (250, 200, 110), t) + building("b4", 24, -34, 12, 38, (140, 200, 170), t)
        out += lamp("l1", -16, -10) + lamp("l2", 18, -10) + car("car", -28 + (t * 9) % 70, -3.5) + tree("t1", 30, -14, 0.8, t)
    elif e == "park":
        out += tree("t1", -20, -14, 1.0, t) + tree("t2", 19, -18, 1.1, t) + tree("t3", -6, -32, 1.3, t) + tree("t4", 30, -34, 1.2, t)
        out += bush("bu1", -12, -6) + bush("bu2", 12, -5) + bench("be", -22, -4) + tree("t5", -34, -30, 1.1, t)
    elif e == "shop":
        out += shop("sh", 0, -16) + bush("bu1", -20, -10) + lamp("l1", 20, -8)
    elif e == "bank":
        out += bank("bk", 0, -20) + tree("t1", -26, -14, 0.9, t) + tree("t2", 26, -16, 0.9, t)
    elif e == "home":
        out += house("h1", 0, -24) + tree("t1", -20, -16, 1.0, t) + tree("t2", 20, -20, 0.9, t) + bush("bu1", 10, -8) + bush("bu2", -10, -8)
    elif e == "office":
        out += office("of", 9, -12)
    elif e == "village":
        out += hut("hu", -12, -24) + tree("t1", 14, -20, 1.2, t) + tree("t2", 26, -30, 1.0, t)
        out += [B(f"hay{i}", -28 + i * 4, 0, -12, 3.5, 3 - i * 0.5, 3.5, (230, 196, 90)) for i in range(3)]
    elif e == "night":
        out += building("b1", -30, -38, 14, 34, (60, 70, 110), t + 7) + building("b2", -10, -44, 14, 46, (70, 60, 110), t + 3)
        out += building("b3", 10, -40, 14, 30, (50, 80, 100), t + 5) + lamp("l1", -16, -10) + lamp("l2", 18, -10)
    elif e == "studio":
        for i, (x, z, h, c) in enumerate([(-26, -26, 18, (255, 194, 75)), (24, -24, 14, (34, 197, 120)), (-14, -40, 26, (90, 160, 255)),
                                         (16, -42, 22, (255, 77, 94))]):
            out.append(B(f"pl{i}", x - 3, 0, z - 3, 6, h * (0.9 + 0.1 * math.sin(t * 1.5 + i)), 6, c))
    return out
