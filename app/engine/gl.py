"""Real 3D renderer: draws the voxel boxes + panels with three.js in headless Chromium (soft shadows, real light),
returns a transparent layer that is laid over the 2D frame. Falls back to the CPU painter if Chromium/WebGL is missing.
"""
import base64, hashlib, io, math, os, threading

import numpy as np
from PIL import Image

SITE = os.path.join(os.path.dirname(__file__), "glsite")
_tl = threading.local()   # one headless browser per thread (worker thread, thumbnail requests...)
_lock = threading.Lock()


class _S(dict):
    pass


def _st():
    if not hasattr(_tl, "s"):
        _tl.s = _S(pw=None, browser=None, page=None, ok=None, tid=threading.get_ident())
    return _tl.s
DISABLED = os.environ.get("REEL_GL", "1") == "0"


def _start():
    from playwright.sync_api import sync_playwright
    pw = sync_playwright().start()
    br = pw.chromium.launch(args=["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader",
                                  "--ignore-gpu-blocklist", "--disable-dev-shm-usage", "--no-sandbox"])
    pg = br.new_page(viewport={"width": 1080, "height": 1920})

    def route(r):
        name = r.request.url.split("gl.local/", 1)[-1].split("?")[0] or "index.html"
        path = os.path.join(SITE, os.path.basename(name))
        if not os.path.exists(path):
            return r.fulfill(status=404, body="")
        ct = "text/html" if path.endswith(".html") else "application/javascript"
        r.fulfill(status=200, body=open(path, "rb").read(), headers={"Content-Type": ct})
    pg.route("http://gl.local/**", route)
    pg.goto("http://gl.local/index.html")
    pg.wait_for_function("window.glReady === true", timeout=30000)
    _st().update(pw=pw, browser=br, page=pg, ok=True)


def available():
    if DISABLED:
        return False
    st = _st()
    if st["ok"] is None:
        try:
            _start()
        except Exception as e:  # noqa: BLE001
            print("GL renderer not available:", e)
            st["ok"] = False
    return bool(st["ok"])


def disable_here():
    """Never start a browser in this thread (web request threads): the CPU painter is used instead."""
    st = _st()
    if st["ok"] is None:
        st["ok"] = False


def stop():
    st = _st()
    try:
        if st["browser"]:
            st["browser"].close()
        if st["pw"]:
            st["pw"].stop()
    except Exception:  # noqa: BLE001
        pass
    st.update(pw=None, browser=None, page=None, ok=None)


_EMI = ("win", "led", "scr", "light", "lamp", "atms", "w")


def _is_emissive(name, col):
    n = name.split("_")[0]
    return (n.startswith(("win", "led", "scr", "atms", "light")) or (n.startswith("w") and len(n) < 6 and sum(col) > 560))


_URLS = {}


def _panel_url(img):
    buf = io.BytesIO(); img.convert("RGB").save(buf, "PNG")
    raw = buf.getvalue(); key = hashlib.md5(raw).hexdigest()[:16]
    if key not in _URLS:
        _URLS[key] = "data:image/png;base64," + base64.b64encode(raw).decode()
        if len(_URLS) > 400:
            _URLS.pop(next(iter(_URLS)))
    return key, _URLS[key]


def render(canvas, corners, colors, names, cx, base_y, scale, yaw, cam_h, pitch, panels=(), alpha=1.0, shadow=True, ground=None):
    """corners: list of 8 (x,y,z) tuples per box. Draws onto canvas (H,W,3 uint8) in place."""
    H, W = canvas.shape[:2]
    flat = np.asarray(corners, np.float32).reshape(-1).round(3).tolist()
    payload = {"W": W, "H": H, "n": len(colors), "corners": flat, "colors": [int(v) for c in colors for v in c],
               "emissive": [1 if _is_emissive(nm, c) else 0 for nm, c in zip(names, colors)],
               "cx": float(cx), "py": float(base_y - cam_h * scale), "f": float(62.0 * scale),
               "yaw": float(yaw), "pitch": float(pitch), "camH": float(cam_h), "shadow": shadow, "panels": [],
               "ground": [int(v) for v in ground] if ground else None}
    for q in panels:
        key, url = _panel_url(q["img"])
        payload["panels"].append({"key": key, "url": url, "quad": q["quad"]})
    url = _st()["page"].evaluate("p => window.renderFrame(p)", payload)
    im = Image.open(io.BytesIO(base64.b64decode(url.split(",", 1)[1]))).convert("RGBA")
    a = np.asarray(im, np.uint8)
    m = a[..., 3:4].astype(np.float32) / 255.0 * alpha
    canvas[:] = (canvas.astype(np.float32) * (1 - m) + a[..., :3].astype(np.float32) * m).astype(np.uint8)
    if ground:   # darken the floor under the caption so white captions stay readable
        y0, y1 = int(H * 0.70), int(H * 0.86)
        g = np.ones(H, np.float32); g[y0:y1] = np.linspace(1.0, 0.42, y1 - y0); g[y1:] = 0.42
        canvas[y0:] = (canvas[y0:].astype(np.float32) * g[y0:, None, None]).astype(np.uint8)
    return canvas
