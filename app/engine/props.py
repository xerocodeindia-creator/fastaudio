"""Topic props for infographic reels: voxel 3D objects the script talks about (FSSAI building, bank, ATM, phone,
data center, factory, clock + calendar, truck, scooter...), standing on a lit ground over the black background.

A `set` scene: {"set": "govt", "label": "FSSAI", "who": "uncle", "mood": "shock", "screen": {...}, "fx": "x", ...}
Flat surfaces with writing (signboards, screens, clock, calendar, logo) are "panels": drawn as pictures and
warped onto the 3D face, so text sits on the object in perspective.
"""
import math

import cv2
import numpy as np
from PIL import Image, ImageDraw

from .render import FB, FX, font
from .gfx import fit_font

W, H = 1080, 1920


def B(n, x, y, z, w, h, d, c):
    return (n, x, y, z, w, h, d, tuple(int(v) for v in c), 0.0, 0.0)


def dk(c, f=0.75):
    return tuple(int(v * f) for v in c)


# ---------------- props: each returns (boxes, panels) around x=0, z=0, y=0 ground ----------------
def p_govt(sp, t):
    """Sarkari building: steps, pillars, dome, board on top (FSSAI / RBI / SEBI / court...)."""
    wall = (236, 226, 204); out = []
    out += [B("st1", -17, 0, -2, 34, 0.8, 6, (210, 204, 190)), B("st2", -16, 0.8, -3, 32, 0.8, 5, (220, 214, 200)),
            B("body", -15, 1.6, -9, 30, 13, 7, wall), B("roof", -16.5, 14.6, -10, 33, 1.6, 9, (200, 190, 170)),
            B("ped", -10, 16.2, -9, 20, 2.2, 7, (226, 216, 196))]
    for i in range(6):
        out.append(B(f"col{i}", -13.5 + i * 5.2, 1.6, -2.6, 1.8, 13, 1.8, (250, 248, 240)))
    out += [B("dome0", -5, 18.4, -8, 10, 1.6, 6, (210, 200, 180)), B("dome1", -4, 20, -7.5, 8, 1.8, 5, (190, 160, 90)),
            B("dome2", -2.6, 21.8, -6.8, 5.2, 1.6, 3.6, (200, 170, 100)), B("flagp", -0.2, 23.4, -5.2, 0.4, 5, 0.4, (90, 90, 96))]
    wave = 0.4 * math.sin(t * 5)
    out += [B("fl1", 0.2, 26.6 + wave * 0.2, -5.2, 3.4, 0.6, 0.2, (255, 153, 51)), B("fl2", 0.2, 26.0 + wave * 0.2, -5.2, 3.4, 0.6, 0.2, (250, 250, 250)),
            B("fl3", 0.2, 25.4 + wave * 0.2, -5.2, 3.4, 0.6, 0.2, (19, 136, 8))]
    out.append(B("door", -2, 1.6, -2.15, 4, 7, 0.2, (110, 76, 46)))
    pan = [dict(x=-9, y=16.4, z=-1.95, w=18, h=1.8, kind="sign", text=sp.get("label") or "SARKARI DAFTAR",
                bg=(20, 60, 140), fg=(255, 255, 255))]
    return out, pan


def p_bank(sp, t):
    out = [B("body", -14, 0, -8, 28, 12, 8, (240, 232, 214)), B("roof", -15.5, 12, -9.2, 31, 2.4, 10.4, (30, 70, 150)),
           B("roof2", -13, 14.4, -8, 26, 1, 8, (40, 90, 180)), B("step", -15, 0, -0.2, 30, 0.8, 2.6, (210, 206, 196))]
    for i in range(4):
        lit = (int(t * 2) + i) % 4 != 0
        out.append(B(f"win{i}", -12 + i * 6.6 + (1.5 if i > 1 else 0), 3.5, 0.0, 3.6, 4.5, 0.15, (255, 220, 120) if lit else (250, 236, 170)))
    out.append(B("door", -2, 0, 0.0, 4, 7.5, 0.2, (120, 80, 50)))
    pan = [dict(x=-11, y=12.3, z=1.25, w=22, h=1.9, kind="sign", text=sp.get("label") or "BANK", bg=(30, 70, 150), fg=(255, 255, 255))]
    return out, pan


def p_atm(sp, t):
    out = [B("body", -5, 0, -4, 10, 17, 6, (40, 46, 60)), B("top", -5.4, 15, -4.4, 10.8, 3.2, 7, (20, 90, 200)),
           B("ledge", -4.4, 6.4, 2, 8.8, 0.8, 1.6, (70, 76, 90)), B("keys", -2.6, 6.8, 2.6, 5.2, 0.3, 1.2, (180, 186, 196)),
           B("slot", -2.5, 4.6, 2.02, 5, 0.5, 0.2, (10, 10, 12))]
    scr = sp.get("screen") or {"title": "ERROR", "color": "red"}
    pan = [dict(x=-3.8, y=8.2, z=2.05, w=7.6, h=5.6, kind="screen", spec=scr, dark=True),
           dict(x=-4.6, y=15.6, z=2.65, w=9.2, h=2.2, kind="sign", text="ATM", bg=(20, 90, 200), fg=(255, 255, 255))]
    return out, pan


def p_phone(sp, t):
    out = [B("body", -6, 0.5, -1, 12, 22, 1.6, (24, 24, 28)), B("stand", -3, 0, -2, 6, 0.6, 4, (60, 60, 66)),
           B("cam", -0.6, 21.2, 0.62, 1.2, 0.5, 0.1, (60, 60, 70))]
    pan = [dict(x=-5.2, y=1.6, z=0.64, w=10.4, h=19.2, kind="screen", spec=sp.get("screen") or {"title": sp.get("label") or ""})]
    return out, pan


def p_laptop(sp, t):
    out = [B("base", -8, 0, -2, 16, 0.8, 9, (190, 194, 202)), B("kb", -7, 0.8, 1, 14, 0.1, 4.5, (60, 62, 70)),
           B("lid", -8, 0.8, -2.4, 16, 10.5, 0.6, (170, 174, 182))]
    pan = [dict(x=-7.3, y=1.5, z=-1.78, w=14.6, h=9.2, kind="screen", spec=sp.get("screen") or {"title": sp.get("label") or ""}, dark=True)]
    return out, pan


def p_datacenter(sp, t):
    out = []
    bad = (sp.get("fx") in ("x", "error", "fire"))
    for i in range(4):
        x = -15 + i * 7.6
        out.append(B(f"rack{i}", x, 0, -6, 6.4, 17, 5, (26, 28, 34)))
        for r in range(7):
            for k in range(3):
                on = (r * 5 + k * 3 + i * 7 + int(t * 6)) % 4 != 0
                c = (255, 60, 60) if (bad and i == 1 and t % 0.6 < 0.3) else ((60, 255, 140) if on else (20, 90, 50))
                out.append(B(f"led{i}_{r}_{k}", x + 1 + k * 1.6, 2 + r * 2.1, -0.95, 0.7, 0.5, 0.1, c))
    pan = [dict(x=-9, y=18, z=-1, w=18, h=2, kind="sign", text=sp.get("label") or "DATA CENTER", bg=(10, 40, 60), fg=(90, 220, 255))]
    return out, pan


def p_clock(sp, t):
    out = [B("cbox", -11, 0, -2, 10, 10, 1.4, (60, 46, 36)), B("calbox", 2, 0, -2, 9, 11, 1.4, (230, 230, 230))]
    pan = [dict(x=-10.6, y=0.4, z=-0.55, w=9.2, h=9.2, kind="clock", time=sp.get("time", "1:30")),
           dict(x=2.4, y=0.4, z=-0.55, w=8.2, h=10.2, kind="calendar", month=sp.get("month", "NOV"), day=str(sp.get("day", "6")))]
    return out, pan


def p_factory(sp, t):
    out = [B("hall", -15, 0, -10, 24, 10, 10, (170, 120, 90)), B("roof1", -15, 10, -10, 8, 2.5, 10, (120, 80, 60)),
           B("roof2", -7, 10, -10, 8, 2.5, 10, (120, 80, 60)), B("roof3", 1, 10, -10, 8, 2.5, 10, (120, 80, 60)),
           B("ch1", 10, 0, -9, 3, 20, 3, (150, 100, 80)), B("ch2", 14.5, 0, -8, 2.6, 15, 2.6, (150, 100, 80)),
           B("door", -4, 0, -0.1, 6, 6, 0.2, (90, 90, 96))]
    for i in range(3):
        out.append(B(f"win{i}", -13 + i * 3.4, 4, -0.1, 2.4, 2.6, 0.2, (255, 220, 120)))
    pan = [dict(x=-14, y=7, z=0.12, w=14, h=2, kind="sign", text=sp.get("label") or "FACTORY", bg=(60, 40, 30), fg=(255, 220, 160))]
    return out, pan


def p_shop(sp, t):
    out = [B("body", -12, 0, -6, 24, 13, 6, (250, 236, 210)), B("ctr", -10, 0, 1, 20, 4.5, 3, (180, 110, 60))]
    for i in range(6):
        out.append(B(f"aw{i}", -12 + i * 4, 13, 0, 4, 1.4, 4, (230, 70, 70) if i % 2 == 0 else (250, 250, 250)))
    cols = [(255, 196, 60), (90, 160, 255), (34, 197, 120), (240, 110, 150), (255, 140, 60)]
    for r in range(3):
        for k in range(8):
            out.append(B(f"p{r}_{k}", -10 + k * 2.5, 5 + r * 2.6, -5, 1.8, 2, 1.6, cols[(r + k) % 5]))
    pan = [dict(x=-9, y=14.6, z=0.2, w=18, h=2, kind="sign", text=sp.get("label") or "DUKAAN", bg=(200, 40, 50), fg=(255, 255, 255))]
    return out, pan


def p_tower(sp, t):
    """Company headquarters (Meesho / Ola / Reliance...), logo or name on top."""
    c = (60, 90, 140); out = [B("t", -7, 0, -7, 14, 24, 8, c), B("t2", -6, 24, -6.5, 12, 2, 7, dk(c, 0.8))]
    for r in range(6):
        for k in range(3):
            lit = (r * 3 + k + int(t * 1.5)) % 6 != 0
            out.append(B(f"w{r}_{k}", -5.5 + k * 4, 2 + r * 3.1, 1.02, 3, 2, 0.15, (150, 210, 255) if lit else (40, 60, 90)))
    pan = [dict(x=-6, y=19.2, z=1.05, w=12, h=4.2, kind="logo", ref=sp.get("logo") or (f"search:{sp['label']} logo" if sp.get("label") else None),
                text=sp.get("label") or "")]
    return out, pan


def p_house(sp, t):
    c = (240, 200, 150); out = [B("h", -8, 0, -6, 16, 10, 12, c)]
    for i in range(4):
        out.append(B(f"r{i}", -9 + i * 1.5, 10 + i * 1.6, -7 + i * 0.4, 18 - i * 3, 1.6, 13, (190, 70, 60)))
    out += [B("d", -1.5, 0, 6.02, 3, 6, 0.15, (120, 76, 44)), B("w1", -6, 4, 6.02, 3, 3, 0.15, (255, 220, 120)),
            B("w2", 3, 4, 6.02, 3, 3, 0.15, (255, 220, 120))]
    return out, ([dict(x=-6, y=7.2, z=6.2, w=12, h=1.8, kind="sign", text=sp["label"], bg=(60, 40, 30), fg=(255, 230, 180))] if sp.get("label") else [])


def p_truck(sp, t):
    out = [B("box", -12, 2, -4, 15, 9, 8, (240, 240, 240)), B("cab", 3.4, 2, -4, 7, 7, 8, (230, 70, 60)),
           B("glass", 6, 5.6, 4.02, 3.6, 2.6, 0.1, (150, 210, 250))]
    for x in (-9, 0.5, 7):
        out.append(B(f"wh{x}", x - 1.6, 0, 3.6, 3.2, 3.2, 1, (30, 30, 34)))
    pan = [dict(x=-11, y=4, z=4.05, w=13, h=5, kind="sign", text=sp.get("label") or "DELIVERY", bg=(240, 240, 240), fg=(30, 60, 150))]
    return out, pan


def p_scooter(sp, t):
    c = col_named(sp.get("color"), (40, 200, 120))
    out = [B("deck", -5, 2, -1.5, 10, 1.2, 3, (40, 40, 46)), B("body", 1.5, 2, -1.8, 5, 5, 3.6, c),
           B("seat", 1, 7, -1.4, 6, 1, 2.8, (30, 30, 34)), B("front", -6.5, 2, -1.6, 2.4, 9, 3.2, c),
           B("bar", -6.5, 11, -3, 1, 1, 6, (40, 40, 46)), B("light", -7, 8.4, -0.6, 0.6, 1.2, 1.2, (255, 240, 170)),
           B("w1", -7.4, 0, 1.4, 3.4, 3.4, 1, (24, 24, 28)), B("w2", 4, 0, 1.4, 3.4, 3.4, 1, (24, 24, 28))]
    return out, []


def p_safe(sp, t):
    out = [B("body", -8, 0, -6, 16, 15, 10, (110, 114, 122)), B("door", -6.5, 1.5, 4.02, 13, 12, 0.6, (140, 144, 152)),
           B("knob", -1.2, 6.6, 4.6, 2.4, 2.4, 0.8, (220, 190, 80))]
    for i in range(3):
        out.append(B(f"bolt{i}", 4, 3 + i * 4, 4.62, 1.2, 1, 0.3, (200, 200, 206)))
    return out, ([dict(x=-6, y=15.4, z=4.1, w=12, h=1.8, kind="sign", text=sp["label"], bg=(30, 30, 34), fg=(255, 210, 80))] if sp.get("label") else [])


def p_product(sp, t):
    """A product pack (noodles, biscuit, cola...): box with the name / logo printed on the front."""
    c = col_named(sp.get("color"), (250, 200, 40))
    out = [B("pack", -6, 0, -2, 12, 14, 4, c), B("top", -6.2, 14, -2.2, 12.4, 0.8, 4.4, dk(c, 0.8))]
    pan = [dict(x=-5.4, y=2.5, z=2.05, w=10.8, h=9, kind="logo" if sp.get("logo") else "sign", ref=sp.get("logo"),
                text=sp.get("label") or "", bg=dk(c, 0.55), fg=(255, 255, 255))]
    return out, pan


def p_cart(sp, t):
    out = [B("basket", -7, 4, -4, 14, 7, 8, (200, 206, 214)), B("handle", 7, 8, -4, 4, 0.8, 0.8, (60, 60, 66)),
           B("handle2", 7, 8, 3.2, 4, 0.8, 0.8, (60, 60, 66)), B("base", -6, 1.6, -3.6, 12, 0.6, 7, (90, 94, 100))]
    cols = [(255, 120, 60), (60, 160, 255), (34, 197, 120), (240, 200, 60)]
    for i in range(4):
        out.append(B(f"item{i}", -6 + i * 3.2, 8 + (i % 2) * 1.2, -3, 2.8, 4, 4, cols[i]))
    for x in (-5, 4):
        for z in (-3.6, 2.4):
            out.append(B(f"wh{x}{z}", x, 0, z, 1.6, 1.6, 1.2, (30, 30, 34)))
    return out, []


def p_billboard(sp, t):
    """Big screen / news board: 'BREAKING', a post, a chart, a price."""
    out = [B("leg1", -8, 0, -1, 1.2, 8, 1.2, (60, 60, 66)), B("leg2", 6.8, 0, -1, 1.2, 8, 1.2, (60, 60, 66)),
           B("board", -11, 7.5, -1.6, 22, 15, 1.2, (230, 232, 236))]
    pan = [dict(x=-10.4, y=8.1, z=-0.38, w=20.8, h=13.8, kind="screen", spec=sp.get("screen") or {"title": sp.get("label") or ""})]
    return out, pan


def p_court(sp, t):
    o, pan = p_govt({**sp, "label": sp.get("label") or "COURT"}, t)
    o.append(B("scale", -1.6, 25.2, -5.6, 3.2, 0.4, 0.4, (220, 190, 80)))
    return o, pan


def p_gold(sp, t):
    out = []
    for r, n in enumerate((4, 3, 2)):
        for i in range(n):
            out.append(B(f"g{r}{i}", -n * 2.6 + i * 5.2, r * 2.4, -2 + r * 0.3, 4.8, 2.3, 7 - r * 0.6, (240, 190, 50) if (i + r) % 2 else (225, 175, 40)))
    return out, []


def p_globe(sp, t):
    """Stand only; the sphere itself is painted flat (fast) by draw_globe."""
    return [B("gstand", -2, 0, -2, 4, 1.4, 4, (90, 70, 50)), B("gpole", -0.4, 1.4, -0.4, 0.8, 1.6, 0.8, (90, 70, 50))], [dict(kind="globe", x=-8, y=3, z=0, w=16, h=16)]


_GLOBE = {}


def draw_globe(arr, cx, cy, r, t):
    r = int(r)
    if r < 8:
        return
    key = r
    if key not in _GLOBE:
        yy, xx = np.mgrid[-r:r, -r:r].astype(np.float32) / r
        m = (xx ** 2 + yy ** 2) <= 1
        zz = np.sqrt(np.clip(1 - xx ** 2 - yy ** 2, 0, 1))
        lat = np.arcsin(np.clip(yy, -1, 1)); lon0 = np.arctan2(xx, zz)
        shade = np.clip(0.35 + 0.75 * (-0.4 * xx - 0.5 * yy + 0.75 * zz), 0.2, 1.1)
        _GLOBE[key] = (m, lat, lon0, shade)
    m, lat, lon0, shade = _GLOBE[key]
    lon = lon0 + t * 0.6
    land = (np.sin(lon * 2 + lat * 3) + np.cos(lon * 3 - lat * 2) + 0.6 * np.sin(lon * 5 + 1.3)) > 0.7
    col = np.where(land[..., None], np.array([60, 170, 80], np.float32), np.array([40, 90, 200], np.float32)) * shade[..., None]
    col = np.clip(col, 0, 255).astype(np.uint8)
    x0, y0 = int(cx - r), int(cy - r)
    ys, xs = slice(max(0, y0), min(arr.shape[0], y0 + 2 * r)), slice(max(0, x0), min(arr.shape[1], x0 + 2 * r))
    sub_m = m[ys.start - y0:ys.stop - y0, xs.start - x0:xs.stop - x0]
    arr[ys, xs][sub_m] = col[ys.start - y0:ys.stop - y0, xs.start - x0:xs.stop - x0][sub_m]


def p_crowd(sp, t):
    from . import voxel
    out = []
    whos = ["ashu", "riya", "bhaiya", "uncle", "rocky", "professor"]
    for r in range(2):
        for i in range(5):
            w = whos[(i + r * 2) % len(whos)]
            out += voxel.char_boxes(w, sp.get("mood", "happy"), "", t=t, ph=i * 0.7 + r, ox=-16 + i * 8 + r * 4, oz=-8 - r * 7,
                                    oy=0.6 * abs(math.sin(t * 6 + i)) if sp.get("mood") == "happy" else 0)
    return out, []


def p_trophy(sp, t):
    out = [B("base", -4, 0, -3, 8, 2, 6, (60, 40, 30)), B("stem", -1, 2, -1, 2, 4, 2, (230, 180, 40)),
           B("cup", -4, 6, -3, 8, 6, 6, (245, 195, 50)), B("cupr", -3.4, 12, -2.4, 6.8, 0.8, 4.8, (255, 215, 80)),
           B("h1", -6, 8, -0.8, 2, 3, 1.6, (230, 180, 40)), B("h2", 4, 8, -0.8, 2, 3, 1.6, (230, 180, 40))]
    return out, []


def p_warehouse(sp, t):
    out = [B("w", -16, 0, -12, 32, 11, 12, (160, 170, 180)), B("r", -17, 11, -13, 34, 2, 14, (110, 120, 130)),
           B("door1", -12, 0, 0.02, 8, 8, 0.2, (90, 96, 104)), B("door2", 4, 0, 0.02, 8, 8, 0.2, (90, 96, 104))]
    for i in range(5):
        out.append(B(f"box{i}", -14 + i * 3.2, 0, 2, 2.8, 2.4 + (i % 2) * 2.4, 2.8, (200, 150, 90)))
    pan = [dict(x=-10, y=8.6, z=0.12, w=20, h=2, kind="sign", text=sp.get("label") or "WAREHOUSE", bg=(40, 44, 52), fg=(255, 210, 80))]
    return out, pan


def p_car(sp, t):
    c = col_named(sp.get("color"), (230, 70, 80))
    out = [B("c", -7, 1.2, -3, 14, 3.4, 6, c), B("t", -4, 4.6, -2.7, 8, 2.8, 5.4, dk(c, 0.85)),
           B("g", -3.7, 5, 2.72, 7.4, 2, 0.1, (150, 200, 240))]
    for x in (-5.6, 3.2):
        out.append(B(f"w{x}", x, 0, 2.4, 2.6, 2.6, 1, (30, 30, 34)))
    return out, []


PROPS = {"govt": p_govt, "bank": p_bank, "atm": p_atm, "phone": p_phone, "laptop": p_laptop, "datacenter": p_datacenter,
         "clock": p_clock, "factory": p_factory, "shop": p_shop, "tower": p_tower, "house": p_house, "truck": p_truck,
         "scooter": p_scooter, "safe": p_safe, "product": p_product, "cart": p_cart, "billboard": p_billboard,
         "court": p_court, "gold": p_gold, "globe": p_globe, "crowd": p_crowd, "trophy": p_trophy,
         "warehouse": p_warehouse, "car": p_car}
ALIAS = {"office": "govt", "sarkari": "govt", "ministry": "govt", "fssai": "govt", "rbi": "govt", "sebi": "govt",
         "hq": "tower", "company": "tower", "building": "tower", "server": "datacenter", "servers": "datacenter",
         "mobile": "phone", "screen": "billboard", "news": "billboard", "tv": "billboard", "calendar": "clock",
         "packet": "product", "box": "product", "bike": "scooter", "ev": "scooter", "vault": "safe", "ghar": "house",
         "home": "house", "dukaan": "shop", "store": "shop", "godown": "warehouse", "people": "crowd", "log": "crowd"}


def name(s):
    s = (s or "").lower().strip()
    s = ALIAS.get(s, s)
    return s if s in PROPS else None


_NAMED = {"red": (230, 60, 60), "green": (34, 197, 120), "blue": (60, 130, 230), "gold": (245, 190, 50), "yellow": (250, 210, 40),
          "orange": (255, 140, 50), "white": (240, 240, 240), "black": (40, 40, 44), "purple": (150, 80, 200), "grey": (140, 144, 150),
          "pink": (240, 110, 160)}


def col_named(c, default):
    if isinstance(c, (list, tuple)) and len(c) == 3:
        return tuple(c)
    return _NAMED.get(str(c or "").lower(), default)


# ---------------- panel pictures ----------------
_PCACHE = {}


def _wrap(d, text, f, maxw):
    words, lines, cur = str(text).split(), [], ""
    for w in words:
        tt = (cur + " " + w).strip()
        if d.textlength(tt, font=f) <= maxw or not cur:
            cur = tt
        else:
            lines.append(cur); cur = w
    if cur:
        lines.append(cur)
    return lines


def panel_img(p, t, wpx, hpx):
    k = p["kind"]
    if k == "sign":
        key = ("sign", p.get("text"), p.get("bg"), wpx, hpx)
        if key not in _PCACHE:
            im = Image.new("RGB", (wpx, hpx), tuple(p.get("bg", (30, 70, 150)))); d = ImageDraw.Draw(im)
            txt = str(p.get("text", "")).upper()
            f = fit_font(d, txt, FX, int(hpx * 0.72), int(wpx * 0.92), 10)
            d.text((wpx / 2, hpx / 2), txt, font=f, fill=tuple(p.get("fg", (255, 255, 255))), anchor="mm")
            _PCACHE[key] = im
        return _PCACHE[key]
    if k == "logo":
        from . import gfx
        pic = gfx._pic(p.get("ref")) if p.get("ref") else None
        key = ("logo", p.get("ref"), p.get("text"), wpx, hpx, pic is not None)
        if key not in _PCACHE:
            im = Image.new("RGB", (wpx, hpx), (250, 250, 250)); d = ImageDraw.Draw(im)
            if pic is not None:
                pad = int(min(wpx, hpx) * 0.1); sc = min((wpx - 2 * pad) / pic.width, (hpx - 2 * pad) / pic.height)
                lg = pic.resize((max(1, int(pic.width * sc)), max(1, int(pic.height * sc))), Image.LANCZOS)
                im.paste(lg, ((wpx - lg.width) // 2, (hpx - lg.height) // 2), lg)
            else:
                f = fit_font(d, p.get("text") or "?", FX, int(hpx * 0.6), int(wpx * 0.9), 10)
                d.text((wpx / 2, hpx / 2), p.get("text") or "?", font=f, fill=(20, 20, 24), anchor="mm")
            _PCACHE[key] = im
        return _PCACHE[key]
    if k == "clock":
        im = Image.new("RGB", (wpx, hpx), (60, 46, 36)); d = ImageDraw.Draw(im)
        cx, cy, r = wpx / 2, hpx / 2, min(wpx, hpx) * 0.44
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(250, 246, 236), outline=(30, 30, 30), width=max(2, int(r * 0.08)))
        for i in range(12):
            a = i * math.pi / 6
            d.line((cx + r * 0.82 * math.sin(a), cy - r * 0.82 * math.cos(a), cx + r * 0.92 * math.sin(a), cy - r * 0.92 * math.cos(a)), fill=(30, 30, 30), width=max(2, int(r * 0.04)))
        try:
            hh, mm = [int(v) for v in str(p.get("time", "1:30")).split(":")[:2]]
        except ValueError:
            hh, mm = 1, 30
        spin = max(0.0, 1.2 - t) * 6.0    # hands spin into place
        am = (mm / 60) * 2 * math.pi + spin * 2 * math.pi; ah = ((hh % 12) + mm / 60) / 12 * 2 * math.pi + spin * 0.5
        d.line((cx, cy, cx + r * 0.5 * math.sin(ah), cy - r * 0.5 * math.cos(ah)), fill=(20, 20, 20), width=max(3, int(r * 0.09)))
        d.line((cx, cy, cx + r * 0.78 * math.sin(am), cy - r * 0.78 * math.cos(am)), fill=(220, 40, 40), width=max(2, int(r * 0.06)))
        d.ellipse((cx - r * 0.07, cy - r * 0.07, cx + r * 0.07, cy + r * 0.07), fill=(20, 20, 20))
        return im
    if k == "calendar":
        key = ("cal", p.get("month"), p.get("day"), wpx, hpx)
        if key not in _PCACHE:
            im = Image.new("RGB", (wpx, hpx), (250, 250, 250)); d = ImageDraw.Draw(im)
            d.rectangle((0, 0, wpx, hpx * 0.28), fill=(220, 50, 50))
            d.text((wpx / 2, hpx * 0.14), str(p.get("month", "")).upper(), font=fit_font(d, str(p.get("month", "")), FX, int(hpx * 0.2), int(wpx * 0.9), 8), fill=(255, 255, 255), anchor="mm")
            d.text((wpx / 2, hpx * 0.64), str(p.get("day", "")), font=fit_font(d, str(p.get("day", "")), FX, int(hpx * 0.55), int(wpx * 0.9), 8), fill=(30, 30, 34), anchor="mm")
            _PCACHE[key] = im
        return _PCACHE[key]
    # screen: title + lines (+ big X / check), types in over time
    sp = p.get("spec") or {}
    dark = p.get("dark")
    bgc = (16, 20, 28) if dark else (246, 247, 250)
    im = Image.new("RGB", (wpx, hpx), bgc); d = ImageDraw.Draw(im)
    acc = col_named(sp.get("color"), (230, 50, 60) if sp.get("x") or str(sp.get("title", "")).upper() in ("ERROR", "FAILED") else (40, 110, 230))
    y = hpx * 0.1
    title = str(sp.get("title", ""))
    if title:
        f = fit_font(d, title, FX, int(min(hpx * 0.16, wpx * 0.2)), int(wpx * 0.9), 10)
        for ln in _wrap(d, title, f, wpx * 0.9)[:3]:
            d.text((wpx / 2, y), ln, font=f, fill=acc, anchor="mt"); y += f.size * 1.15
    lines = sp.get("lines") or []
    n_show = int(len(lines) * min(1, max(0, (t - 0.3) / 1.2))) if lines else 0
    fb = font(FB, max(10, int(min(hpx * 0.075, wpx * 0.09))))
    y += hpx * 0.04
    for ln in lines[:n_show + 1][:6]:
        for sub in _wrap(d, str(ln), fb, wpx * 0.86)[:2]:
            d.text((wpx / 2, y), sub, font=fb, fill=(200, 205, 215) if dark else (50, 54, 64), anchor="mt"); y += fb.size * 1.25
    if sp.get("x") and t > 0.9:
        r = min(wpx, hpx) * 0.2; cx, cy = wpx / 2, hpx * 0.75
        d.line((cx - r, cy - r, cx + r, cy + r), fill=(230, 40, 50), width=max(4, int(r * 0.25)))
        d.line((cx - r, cy + r, cx + r, cy - r), fill=(230, 40, 50), width=max(4, int(r * 0.25)))
    if sp.get("check") and t > 0.9:
        r = min(wpx, hpx) * 0.2; cx, cy = wpx / 2, hpx * 0.75
        d.line((cx - r, cy, cx - r * 0.3, cy + r * 0.7, cx + r, cy - r * 0.6), fill=(34, 197, 120), width=max(4, int(r * 0.25)), joint="curve")
    if sp.get("stamp") and t > 1.1:   # e.g. FAKE / BAN / SOLD
        st = str(sp["stamp"]).upper(); f = fit_font(d, st, FX, int(hpx * 0.2), int(wpx * 0.8), 10)
        lay = Image.new("RGBA", (wpx, hpx), (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
        tw = ld.textlength(st, font=f)
        ld.rounded_rectangle((wpx / 2 - tw / 2 - 14, hpx * 0.55 - f.size * 0.7, wpx / 2 + tw / 2 + 14, hpx * 0.55 + f.size * 0.7), 12, outline=(230, 40, 50), width=6)
        ld.text((wpx / 2, hpx * 0.55), st, font=f, fill=(230, 40, 50), anchor="mm")
        lay = lay.rotate(12, resample=Image.BICUBIC, center=(wpx / 2, hpx * 0.55))
        im.paste(lay, (0, 0), lay)
    return im


# ---------------- projection (same camera as voxel.draw_boxes) ----------------
def project(pts, cx, base_y, scale, yaw, cam_h=13.0, pitch=13):
    D = 62.0; F = 62.0; pit = math.radians(pitch); cp, sp_ = math.cos(pit), math.sin(pit)
    cyw, syw = math.cos(yaw), math.sin(yaw); out = []
    for x, y, z in pts:
        x2 = x * cyw + z * syw; z2 = -x * syw + z * cyw
        y2 = y - cam_h; zc = D - z2
        yd = y2 * cp + zc * sp_ - D * sp_; zd = zc * cp - y2 * sp_
        out.append((cx + F * x2 / zd * scale, base_y - (cam_h + F * yd / zd) * scale))
    return np.array(out, np.float32)


def draw_panel(arr, p, t, cx, base_y, scale, yaw, pitch, dx=0.0, dy=0.0, dz=0.0):
    x, y, z, w, h = p["x"] + dx, p["y"] + dy, p["z"] + dz, p["w"], p["h"]
    if p["kind"] == "globe":
        c = project([(x + w / 2, y + h / 2, z), (x + w, y + h / 2, z)], cx, base_y, scale, yaw, pitch=pitch)
        draw_globe(arr, c[0][0], c[0][1], abs(c[1][0] - c[0][0]), t)
        return
    quad = project([(x, y + h, z), (x + w, y + h, z), (x + w, y, z), (x, y, z)], cx, base_y, scale, yaw, pitch=pitch)
    # skip if facing away
    v1 = quad[1] - quad[0]; v2 = quad[3] - quad[0]
    if v1[0] * v2[1] - v1[1] * v2[0] <= 0:
        return
    wpx = int(max(24, min(900, np.linalg.norm(quad[1] - quad[0]) * 1.2)))
    hpx = int(max(16, min(1200, np.linalg.norm(quad[3] - quad[0]) * 1.2)))
    src_im = panel_img(p, t, wpx, hpx)
    src = np.array(src_im.convert("RGB"))
    x0, y0 = np.floor(quad.min(0)).astype(int); x1, y1 = np.ceil(quad.max(0)).astype(int)
    x0, y0 = max(0, x0), max(0, y0); x1, y1 = min(arr.shape[1], x1), min(arr.shape[0], y1)
    if x1 - x0 < 2 or y1 - y0 < 2:
        return
    M = cv2.getPerspectiveTransform(np.float32([[0, 0], [wpx, 0], [wpx, hpx], [0, hpx]]), quad - np.float32([x0, y0]))
    warped = cv2.warpPerspective(src, M, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR)
    mask = cv2.warpPerspective(np.full((hpx, wpx), 255, np.uint8), M, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR)
    roi = arr[y0:y1, x0:x1]
    m = (mask.astype(np.float32) / 255.0)[..., None]
    roi[:] = (roi * (1 - m) + warped * m).astype(np.uint8)
