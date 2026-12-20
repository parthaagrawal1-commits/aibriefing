"""Generated editorial graphics for aibriefing.io (v4).

No photos and no licensed art: every image is drawn at build time. Story and article covers are abstract,
section-coded compositions (one visual motif per beat, varied by a seed) with at most a section label and the
story's key figure; the headline lives in the page, not in the picture. Social cards (OG) carry the headline.
Type is the site's own Newsreader and Inter (variable WOFF2 files in _src/fonts), so graphics match the pages.
Everything is drawn at 2x and downsampled for smooth edges.
"""
import os, re, hashlib, math, random
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, "fonts")
SERIF_FILE = os.path.join(FONTS, "newsreader-latin-wght-normal.woff2")
SANS_FILE = os.path.join(FONTS, "inter-latin-wght-normal.woff2")
_FALLBACK = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

def _font(path, size, weight=None):
    for p in (path, _FALLBACK):
        try:
            f = ImageFont.truetype(p, size)
            if weight and p == path:
                try: f.set_variation_by_axes([weight])
                except Exception: pass
            return f
        except Exception:
            continue
    return ImageFont.load_default()
def serif(size, weight=600): return _font(SERIF_FILE, size, weight)
def sans(size, weight=600): return _font(SANS_FILE, size, weight)

# Back-compat names used by older build code.
SERIF = SERIF_FILE; SANS = SANS_FILE; SANSB = SANS_FILE; SANSR = SANS_FILE
def font(name, size): return _font(name if os.path.isabs(str(name)) else SANS_FILE, size)

# ---------- palettes: (deep, mid, accent) per section ----------
PAL = {
    "security": ((30, 8, 14), (96, 20, 32), (255, 128, 102)),
    "health":   ((4, 34, 38), (10, 92, 90), (120, 236, 212)),
    "markets":  ((6, 30, 22), (14, 84, 58), (140, 238, 176)),
    "robotics": ((20, 20, 24), (62, 54, 46), (255, 190, 92)),
    "models":   ((18, 14, 52), (60, 40, 140), (178, 156, 255)),
    "policy":   ((18, 24, 40), (46, 60, 96), (250, 206, 92)),
    "business": ((6, 22, 50), (18, 64, 128), (132, 186, 255)),
    "tools":    ((28, 12, 40), (88, 32, 110), (240, 170, 252)),
    "learn":    ((14, 30, 46), (24, 84, 110), (160, 226, 255)),
    "default":  ((16, 16, 20), (46, 46, 58), (128, 150, 255)),
}
SECTION_LABEL = {"security": "Security", "health": "Health", "markets": "Markets", "robotics": "Robotics", "models": "Models",
                 "policy": "Policy", "business": "Business", "tools": "Developer tools", "learn": "Explainer", "default": "AI Briefing"}
TAG_SECTION = {"security": "security", "health": "health", "research": "models", "markets": "markets", "funding": "markets", "IPO": "markets",
               "M&A": "markets", "robotics": "robotics", "models": "models", "policy": "policy", "regulation": "policy", "geopolitics": "policy",
               "business": "business", "adoption": "business", "data": "business", "infrastructure": "business", "consumer": "business",
               "tools": "tools", "pricing": "tools", "agents": "tools"}
VENDOR_TAGS = {"OpenAI", "Anthropic", "Google", "Nvidia", "Meta", "Microsoft", "Amazon", "Apple", "xAI", "Mistral", "DeepSeek"}

def section_for(tags=None, section=None):
    if section in PAL: return section
    for t in tags or []:
        if t in TAG_SECTION: return TAG_SECTION[t]
    return "default"
def palette(tags):  # back-compat
    return PAL[section_for(tags)]

# ---------- stat extraction (unchanged behaviour) ----------
_STAT = re.compile(r"(\$\s?\d[\d.,]*\s?(?:trillion|billion|million|bn|m|k)?(?:\s?/\s?\$\s?\d[\d.,]*)?|\d[\d.,]*\s?%|\d+\+|\b(?:[A-Z][a-z]+ \d{1,2})\b|\b\d{1,3}(?:,\d{3})+\b|\b\d+(?:\.\d+)?\s?(?:trillion|billion|million)\b)")
def key_stat(text):
    m = _STAT.search(text or "")
    if not m: return None
    s = m.group(0).strip()
    s = re.sub(r"\s?trillion\b", "T", s); s = re.sub(r"\s?billion\b", "B", s); s = re.sub(r"\s?million\b", "M", s)
    s = s.replace("$ ", "$").replace(" / ", "/")
    return s if len(s) <= 12 else None

# ---------- drawing helpers ----------
def _rng(seed): return random.Random(int(hashlib.md5(str(seed).encode()).hexdigest(), 16))
def _mix(a, b, t): return tuple(int(a[i] * (1 - t) + b[i] * t) for i in range(3))

def _background(W, H, pal, r):
    deep, mid, acc = pal
    # diagonal two-tone gradient with a soft radial glow
    D = int(math.hypot(W, H)) + 2
    sq = Image.linear_gradient("L").resize((D, D)).rotate(r.choice([35, 45, 135, 145]), resample=Image.BICUBIC)
    base = sq.crop(((D - W) // 2, (D - H) // 2, (D - W) // 2 + W, (D - H) // 2 + H))
    a = Image.new("RGB", (W, H), deep); b = Image.new("RGB", (W, H), mid)
    img = Image.composite(b, a, base)
    glow = Image.new("L", (W, H), 0); gd = ImageDraw.Draw(glow)
    cx, cy = int(W * r.uniform(0.55, 0.9)), int(H * r.uniform(0.05, 0.5)); rad = int(W * r.uniform(0.35, 0.55))
    gd.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=120)
    glow = glow.filter(ImageFilter.GaussianBlur(W // 9))
    img = Image.composite(Image.new("RGB", (W, H), _mix(mid, acc, 0.35)), img, glow)
    return img

def _grain(img, amount=10):
    W, H = img.size
    n = Image.effect_noise((W, H), 48).convert("RGB")
    return ImageChops.add(img, ImageChops.subtract(n, Image.new("RGB", (W, H), (128, 128, 128))), scale=1.0, offset=0) if amount <= 0 else Image.blend(img, ImageChops.overlay(img, n), amount / 100)

def _ov(size): o = Image.new("RGBA", size, (0, 0, 0, 0)); return o, ImageDraw.Draw(o)

def _motif(key, W, H, acc, r):
    """Section motif on a transparent layer (drawn at the working resolution)."""
    o, d = _ov((W, H)); s = W / 1200
    A = lambda a: acc + (int(a),)
    if key == "security":  # radar rings and a sweep
        cx, cy = int(W * r.uniform(0.62, 0.8)), int(H * r.uniform(0.35, 0.6))
        for i in range(1, 9):
            rr = int(i * 62 * s); d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=A(150 - i * 13), width=max(2, int(2.2 * s)))
        a0 = r.uniform(0, 360)
        d.pieslice([cx - int(500 * s), cy - int(500 * s), cx + int(500 * s), cy + int(500 * s)], a0, a0 + 34, fill=A(26))
        for _ in range(7):
            ang = math.radians(r.uniform(0, 360)); rr = r.uniform(80, 460) * s; x, y = cx + rr * math.cos(ang), cy + rr * math.sin(ang); k = r.uniform(5, 10) * s
            d.ellipse([x - k, y - k, x + k, y + k], fill=A(230))
    elif key == "health":  # stacked vital-sign waves
        n = r.randint(7, 10); amp = r.uniform(18, 34) * s; f = r.uniform(1.6, 2.6)
        for i in range(n):
            y0 = H * 0.22 + i * (H * 0.62 / n); pts = []
            for x in range(0, W + 1, max(2, int(6 * s))):
                t = x / W; spike = math.exp(-((t - 0.62 - i * 0.012) ** 2) / 0.0009) * amp * 3.2
                pts.append((x, y0 + math.sin(t * math.pi * 2 * f + i * 0.55) * amp * (0.4 + t) - spike))
            d.line(pts, fill=A(70 + i * 14), width=max(2, int(2.6 * s)), joint="curve")
    elif key == "markets":  # rising bars over a grid with a trend line
        for gy in range(1, 6): d.line([(W * 0.42, H * gy / 6), (W, H * gy / 6)], fill=A(36), width=max(1, int(1.5 * s)))
        n = 9; bw = (W * 0.5) / n; x0 = W * 0.46; vals = []
        v = r.uniform(0.25, 0.4)
        for i in range(n):
            v = max(0.12, min(0.95, v + r.uniform(-0.08, 0.16))); vals.append(v)
            top = H * (0.88 - v * 0.7)
            d.rounded_rectangle([x0 + i * bw + bw * 0.14, top, x0 + (i + 1) * bw - bw * 0.14, H * 0.88], radius=int(8 * s), fill=A(200 if i == n - 1 else 70 + i * 12))
        d.line([(x0 + (i + 0.5) * bw, H * (0.86 - vals[i] * 0.7) - 30 * s) for i in range(n)], fill=A(235), width=max(3, int(4 * s)), joint="curve")
    elif key == "robotics":  # jointed lattice
        cols, rows = 9, 6; pts = {}
        for i in range(cols):
            for j in range(rows):
                x = W * 0.38 + i * (W * 0.6 / (cols - 1)) + r.uniform(-14, 14) * s; y = H * 0.14 + j * (H * 0.74 / (rows - 1)) + r.uniform(-14, 14) * s
                pts[(i, j)] = (x, y)
        for (i, j), p in pts.items():
            for di, dj in ((1, 0), (0, 1), (1, 1)):
                q = pts.get((i + di, j + dj))
                if q and r.random() < (0.55 if (di, dj) != (1, 1) else 0.25): d.line([p, q], fill=A(80), width=max(2, int(2.4 * s)))
        for p in pts.values():
            k = r.choice([5, 6, 8, 12]) * s; d.ellipse([p[0] - k, p[1] - k, p[0] + k, p[1] + k], fill=A(210 if k > 9 * s else 140))
    elif key == "models":  # layered network
        layers = [r.randint(3, 5), r.randint(5, 7), r.randint(6, 8), r.randint(4, 6), r.randint(2, 3)]
        xs = [W * (0.44 + 0.13 * i) for i in range(len(layers))]; nodes = []
        for i, n in enumerate(layers):
            nodes.append([(xs[i], H * 0.5 + (j - (n - 1) / 2) * (H * 0.7 / max(n, 6))) for j in range(n)])
        for i in range(len(nodes) - 1):
            for p in nodes[i]:
                for q in nodes[i + 1]:
                    if r.random() < 0.6: d.line([p, q], fill=A(r.choice([30, 45, 70])), width=max(1, int(1.8 * s)))
        for i, layer in enumerate(nodes):
            for p in layer:
                k = (11 if i in (0, len(nodes) - 1) else 8) * s; d.ellipse([p[0] - k, p[1] - k, p[0] + k, p[1] + k], fill=A(225 if r.random() < 0.3 else 150))
    elif key == "policy":  # columns and a dome of arcs
        cx, base = W * r.uniform(0.66, 0.74), H * 0.86
        for i in range(7):
            x = cx - W * 0.21 + i * W * 0.07
            d.rounded_rectangle([x - 12 * s, base - H * 0.42, x + 12 * s, base], radius=int(6 * s), fill=A(70 + i * 8))
        d.rectangle([cx - W * 0.26, base, cx + W * 0.26, base + 10 * s], fill=A(160))
        for i in range(1, 6):
            rr = W * (0.07 + 0.045 * i); d.arc([cx - rr, base - H * 0.42 - rr * 0.8, cx + rr, base - H * 0.42 + rr * 0.8], 180, 360, fill=A(170 - i * 22), width=max(2, int(2.6 * s)))
    elif key == "business":  # overlapping discs (market share / adoption)
        for _ in range(5):
            rr = r.uniform(110, 230) * s; x = r.uniform(W * 0.5, W * 0.9); y = r.uniform(H * 0.25, H * 0.75)
            d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=A(r.uniform(28, 60)), outline=A(150), width=max(2, int(2.4 * s)))
    elif key == "tools":  # code lines
        y = H * 0.17; lh = 34 * s; indent = 0
        while y < H * 0.84:
            indent = max(0, min(4, indent + r.choice([-1, 0, 0, 1])))
            x = W * 0.44 + indent * 34 * s; x_end = x + r.uniform(90, 420) * s
            while x < min(x_end, W - 40 * s):
                w = r.uniform(30, 150) * s; d.rounded_rectangle([x, y, min(x + w, W - 40 * s), y + 14 * s], radius=int(7 * s), fill=A(r.choice([60, 90, 140, 220])))
                x += w + 16 * s
            y += lh
    else:  # contour lines (learn/default)
        cx, cy = W * r.uniform(0.6, 0.85), H * r.uniform(0.3, 0.7)
        for i in range(1, 14):
            rr = i * 38 * s; pts = []
            for k in range(0, 361, 6):
                a = math.radians(k); wob = 1 + 0.12 * math.sin(a * 3 + i * 0.7) + 0.06 * math.sin(a * 5 + i)
                pts.append((cx + rr * wob * math.cos(a), cy + rr * wob * 0.72 * math.sin(a)))
            d.line(pts, fill=A(150 - i * 9), width=max(2, int(2.2 * s)), joint="curve")
    return o

def _canvas(W, H, key, seed, motif_alpha=1.0):
    S = 2; w, h = W * S, H * S; r = _rng(seed); pal = PAL.get(key, PAL["default"])
    img = _background(w, h, pal, r).convert("RGBA")
    mo = _motif(key, w, h, pal[2], r)
    if motif_alpha < 1: mo.putalpha(mo.getchannel("A").point(lambda v: int(v * motif_alpha)))
    img = Image.alpha_composite(img, mo)
    # fade the motif under the text column on the left
    fade = Image.linear_gradient("L").rotate(90, expand=True).resize((w, h))  # left dark -> right light
    shade = Image.new("RGBA", (w, h), pal[0] + (255,)); shade.putalpha(fade.point(lambda v: int(max(0, 150 - v * 0.9))))
    img = Image.alpha_composite(img, shade)
    img = img.convert("RGB").resize((W, H), Image.LANCZOS)
    return _grain(img, 6), pal

def _label(d, xy, text, fill, size=19, tracking=0.14):
    f = sans(size, 640); x, y = xy
    for ch in text.upper():
        d.text((x, y), ch, font=f, fill=fill); x += d.textlength(ch, font=f) + size * tracking
    return x

def _wrap(d, text, f, maxw):
    words = text.split(); lines = []; cur = ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) <= maxw: cur = t
        else:
            if cur: lines.append(cur)
            cur = w
    if cur: lines.append(cur)
    return lines

def _brandmark(d, W, y, fill, size=18):
    f = serif(size + 4, 640); t = "AI Briefing"; w = d.textlength(t, font=f)
    d.text((W - 56 - w, y - 2), t, font=f, fill=fill)

# ---------- public API ----------
def story_card(out_path, title, tags=None, date_label=None, source_name=None, stat=None, W=1200, H=675, variant=None, section=None, label=None):
    """Cover graphic for a story or article. `title` only seeds the composition; it is not drawn."""
    key = section_for(tags, section)
    img, pal = _canvas(W, H, key, title)
    d = ImageDraw.Draw(img); white = (255, 255, 255); soft = (255, 255, 255, 210)
    _label(d, (56, 46), label or SECTION_LABEL[key], _mix(pal[2], white, 0.25))
    _brandmark(d, W, 44, (236, 236, 240))
    if stat:
        f = serif(168 if len(stat) <= 6 else (128 if len(stat) <= 9 else 104), 600)
        d.text((52, H - 70), stat, font=f, fill=white, anchor="ls")
    img.save(out_path, quality=82, method=6)

def og_card(out_path, headline, label, date_label, section=None, tags=None, W=1200, H=630, kicker=None):
    """Social card with the headline set in Newsreader."""
    key = section_for(tags, section)
    img, pal = _canvas(W, H, key, headline, motif_alpha=0.55)
    d = ImageDraw.Draw(img); white = (255, 255, 255)
    _label(d, (64, 56), label, _mix(pal[2], white, 0.2))
    size = 70; f = serif(size, 600); lines = _wrap(d, headline, f, W - 160)
    while len(lines) > 3 and size > 50:
        size -= 6; f = serif(size, 600); lines = _wrap(d, headline, f, W - 160)
    lines = lines[:4]; lh = int(size * 1.12); y = 140 + max(0, (3 - len(lines))) * lh // 2
    for ln in lines: d.text((64, y), ln, font=f, fill=white); y += lh
    d.line([(64, H - 96), (W - 64, H - 96)], fill=_mix(pal[2], pal[0], 0.35), width=2)
    d.text((64, H - 74), "AI Briefing", font=serif(30, 640), fill=white)
    meta = f"{kicker + '  ·  ' if kicker else ''}{date_label}  ·  aibriefing.io"
    mf = sans(22, 500); d.text((W - 64 - d.textlength(meta, font=mf), H - 66), meta, font=mf, fill=(222, 222, 230))
    img.convert("RGB").save(out_path, quality=86, optimize=True, progressive=True)

def brief_og(out_path, headline, date_label, n_items):
    og_card(out_path, headline, "The daily brief", date_label, section="default", kicker=f"{n_items} stories")

def explainer_cover(out_path, title, level, W=1200, H=675):
    img, pal = _canvas(W, H, "learn", title)
    d = ImageDraw.Draw(img)
    _label(d, (56, 46), f"Explainer · {level}", _mix(pal[2], (255, 255, 255), 0.25))
    _brandmark(d, W, 44, (236, 236, 240))
    img.save(out_path, quality=82, method=6)

def hub_cover(out_path, name, who, key, W=1200, H=675):
    sec = {"executives": "business", "finance": "markets", "security": "security", "ml": "models", "developers": "tools", "beginners": "learn"}.get(key, "default")
    img, pal = _canvas(W, H, sec, name)
    d = ImageDraw.Draw(img); white = (255, 255, 255)
    _label(d, (56, 46), "Written for", _mix(pal[2], white, 0.25))
    _brandmark(d, W, 44, (236, 236, 240))
    d.text((52, H - 120), name, font=serif(110, 600), fill=white, anchor="ls")
    d.text((58, H - 70), who, font=sans(28, 500), fill=_mix(pal[2], white, 0.4), anchor="ls")
    img.save(out_path, quality=82, method=6)

def site_og(out_path, tagline):
    img, pal = _canvas(1200, 630, "default", "aibriefing-home", motif_alpha=0.7)
    d = ImageDraw.Draw(img); white = (255, 255, 255)
    _label(d, (72, 64), "Daily AI news", _mix(pal[2], white, 0.25))
    d.text((68, 300), "AI Briefing", font=serif(124, 620), fill=white, anchor="ls")
    d.text((74, 360), tagline, font=sans(34, 500), fill=(214, 216, 230), anchor="ls")
    d.text((74, 560), "aibriefing.io", font=sans(26, 600), fill=_mix(pal[2], white, 0.3), anchor="ls")
    img.convert("RGB").save(out_path, optimize=True)

def app_icon(out_path, s):
    img = Image.new("RGB", (s * 2, s * 2), (14, 15, 18)); d = ImageDraw.Draw(img)
    d.text((s, s * 1.08), "A", font=serif(int(s * 1.45), 640), fill=(250, 250, 252), anchor="mm")
    d.rounded_rectangle([s * 0.62, s * 1.62, s * 1.38, s * 1.72], radius=int(s * 0.05), fill=(90, 120, 255))
    img.resize((s, s), Image.LANCZOS).save(out_path)
