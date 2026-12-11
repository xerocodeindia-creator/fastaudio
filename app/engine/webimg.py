"""Real logos and photos from Wikimedia Commons (license + author known, so a credit line can be added).

A scene names an image as a Commons file ("File:Meesho logo.svg") or by a search ("search:Ola Electric logo").
Only Wikimedia hosts are ever contacted.
"""
import hashlib, json, os, re, time, urllib.parse, urllib.request

DATA = os.environ.get("DATA_DIR", "/data")
CACHE = os.path.join(DATA, "webimg")
API = "https://commons.wikimedia.org/w/api.php"
UA = {"User-Agent": "ReelStudio/1.0 (reels.thetask.tech; ashuclaud@gmail.com)"}
OK_HOSTS = ("upload.wikimedia.org", "thumb.wikimedia.org", "commons.wikimedia.org", "en.wikipedia.org")
WIKI = "https://en.wikipedia.org/w/api.php"


def _get(url, timeout=20):
    import urllib.error
    host = urllib.parse.urlparse(url).hostname or ""
    if host not in OK_HOSTS:
        raise ValueError("only Wikimedia")
    time.sleep(0.4)
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (429, 503) and i < 2:
                time.sleep(3 + 5 * i); continue
            raise


def _api(base=API, **p):
    p.update(format="json", formatversion="2")
    return json.loads(_get(base + "?" + urllib.parse.urlencode(p)))


def _strip(h):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", h or "")).strip()


def _page_logo(name):
    """The picture in a Wikipedia article's infobox (for companies this is usually the logo)."""
    for t in (f"{name} (company)", name, f"{name}.com", f"{name} Limited"):
        r = _api(WIKI, action="query", titles=t, prop="pageimages", piprop="name", pilicense="any", redirects=1)
        for pg in r.get("query", {}).get("pages", []):
            img = pg.get("pageimage") or ""
            # only accept a real logo, not a building / product photo from the article
            if img and ("logo" in img.lower() or img.lower().endswith(".svg")):
                return "File:" + img
    return None


def _search(q, base=API):
    if base == WIKI and q.lower().endswith(" logo"):
        hit = _page_logo(q[:-5].strip())
        if hit:
            return hit
    r = _api(base, action="query", list="search", srsearch=q, srnamespace=6, srlimit=8)
    hits = [h["title"] for h in r.get("query", {}).get("search", [])]
    want = "logo" in q.lower()
    for h in hits:
        if re.search(r"\.(svg|png|jpe?g|webp)$", h, re.I) and (not want or "logo" in h.lower()):
            return h
    return hits[0] if hits else None


def resolve(ref, width=960):
    """ref -> {"path", "credit", "title"} or None. Cached on disk."""
    if not ref:
        return None
    ref = str(ref).strip()
    os.makedirs(CACHE, exist_ok=True)
    key = hashlib.sha1(f"v5|{ref}|{width}".encode()).hexdigest()[:16]
    meta = os.path.join(CACHE, key + ".json")
    if os.path.exists(meta):
        m = json.load(open(meta))
        if m.get("path") and os.path.exists(m["path"]):
            return m
        if m.get("missing") and time.time() - os.path.getmtime(meta) < 86400:
            return None
    try:
        order = (WIKI, API) if ref.lower().startswith("search:") and ref.lower().endswith(" logo") else (API, WIKI)
        try:
            m = _fetch(ref, key, width, order[0])
        except LookupError:
            # many company logos are not on Commons, only on English Wikipedia (logo shown to identify the company)
            m = _fetch(ref, key, width, order[1])
    except LookupError as e:
        m = {"missing": True, "error": str(e)[:200]}
    except Exception:  # noqa: BLE001  (network trouble: try again next time, do not cache)
        return None
    json.dump(m, open(meta, "w"))
    return None if m.get("missing") else m


def _fetch(ref, key, width, base):
    if True:  # noqa: SIM108
        title = ref
        if ref.lower().startswith("search:"):
            title = _search(ref[7:].strip(), base)
        elif ref.startswith("http"):
            u = urllib.parse.urlparse(ref)
            name = urllib.parse.unquote(u.path.rsplit("/", 1)[-1])
            if "/thumb/" in u.path:
                name = urllib.parse.unquote(u.path.split("/")[-2])
            title = name.replace("File:", "")
        if not title:
            raise LookupError("not found")
        if not title.startswith("File:"):
            title = "File:" + title
        r = _api(base, action="query", titles=title, prop="imageinfo", iiprop="url|extmetadata|mime", iiurlwidth=width)
        pg = (r.get("query", {}).get("pages") or [{}])[0]
        ii = (pg.get("imageinfo") or [None])[0]
        if not ii:
            raise LookupError("not found")
        url = ii.get("thumburl") or ii["url"]
        ext = ".png" if (ii.get("mime", "").endswith("svg+xml") or url.lower().endswith(".png")) else ".jpg"
        path = os.path.join(CACHE, key + ext)
        open(path, "wb").write(_get(url, 40))
        em = ii.get("extmetadata", {})
        artist = _strip(em.get("Artist", {}).get("value"))
        lic = _strip(em.get("LicenseShortName", {}).get("value"))
        name = pg.get("title", title).replace("File:", "")
        src = "Wikimedia Commons" if base == API else "Wikipedia"
        credit = f"{name}: {artist + ', ' if artist else ''}{lic or src} ({src})"
        return {"path": path, "credit": credit, "title": pg.get("title", title)}


def refs(script):
    """All image refs a script's scenes use."""
    out = []
    for sc in script.get("scenes", []):
        g = sc.get("gfx") or {}
        k = sc.get("kind")
        if k in ("logo", "photo"):
            out.append(g.get("img") or g.get("logo") or (f"search:{g['name']} logo" if k == "logo" and g.get("name") else None))
        elif k == "set" and (g.get("logo") or (g.get("label") and ("tower" in str(g.get("set"))))):
            out.append(g.get("logo") or f"search:{g['label']} logo")
        elif k == "versus":
            for side in ("left", "right"):
                s = g.get(side) or {}
                out.append(s.get("logo") or s.get("img") or (f"search:{s['name']} logo" if s.get("name") else None))
    return [r for r in out if r]


def prepare(script):
    """Download everything, return (credits list, missing refs)."""
    credits, missing = [], []
    for r in refs(script):
        m = resolve(r)
        if m:
            if m["credit"] not in credits:
                credits.append(m["credit"])
        else:
            missing.append(r)
    return credits, missing
