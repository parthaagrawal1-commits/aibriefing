#!/usr/bin/env python3
"""aibriefing.io static site generator (v2: visual edition).

Reads _src/data/** and writes the finished site to the repo root (../).
Run:  cd _src && python3 build.py
"""
import json, os, re, html, datetime, shutil, glob, hashlib
from collections import defaultdict, Counter
import art

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
OUT = os.path.abspath(os.path.join(HERE, ".."))
ROOT = "https://aibriefing.io"
BRAND = "AI Briefing"
TAGLINE = "Daily AI news, explained for your job."
TODAY = datetime.date.today().isoformat()
CFG = json.load(open(os.path.join(DATA, "config.json"), encoding="utf-8"))

AUDIENCES = [
    ("executives", "Executives", "Leaders & decision-makers", "What changed, what it costs, what to do about it. No jargon."),
    ("finance", "Finance", "Investors, analysts & CFOs", "Capital, valuations, unit economics and the numbers behind the headlines."),
    ("security", "Security", "CISOs & security engineers", "New attack surfaces, vendor incidents, defensive tooling and policy."),
    ("ml", "ML engineers", "Researchers & model builders", "Model releases, benchmarks, training and inference techniques."),
    ("developers", "Developers", "Software engineers shipping with AI", "APIs, pricing changes, tooling, agents and what to build with."),
    ("beginners", "Beginners", "Curious, non-technical readers", "Plain-English explanations of what matters and why."),
]
AUD = {a[0]: a for a in AUDIENCES}

SECTIONS = [
    ("security", "Security", "Incidents, vulnerabilities, offensive and defensive AI, and what to patch.", "security"),
    ("health", "Health & medicine", "Clinical AI, drug discovery, lab automation, regulation and evidence.", "research"),
    ("markets", "Finance & markets", "Funding, IPOs, valuations, earnings and the economics of AI.", "funding"),
    ("robotics", "Robotics", "Humanoids, warehouse and factory automation, simulation and embodied AI.", "agents"),
    ("models", "Models & research", "Releases, benchmarks, papers and what actually changed.", "models"),
    ("policy", "Policy & regulation", "Laws, export controls, data centres, elections and public backlash.", "policy"),
    ("business", "Enterprise & business", "Adoption data, vendor strategy, pricing power and what companies are really doing.", "adoption"),
    ("tools", "Developer tools", "APIs, pricing, agents, coding tools and how to build with them.", "pricing"),
]
SEC = {x[0]: x for x in SECTIONS}
VENDOR_TAGS = {"OpenAI", "Anthropic", "Google", "Nvidia", "Meta", "Microsoft", "Amazon", "Apple", "xAI", "Mistral", "DeepSeek"}
EXPLAINER_FOR_TAG = {"pricing": "llm-api-pricing-explained", "tools": "llm-api-pricing-explained", "agents": "what-is-an-ai-agent", "consumer": "what-is-an-ai-agent", "security": "prompt-injection-explained", "models": "ai-model-tiers-explained", "research": "how-to-read-an-ai-benchmark", "health": "how-to-read-an-ai-benchmark", "funding": "open-weights-vs-closed-models", "IPO": "ai-model-tiers-explained", "M&A": "what-is-an-ai-agent", "infrastructure": "what-is-a-context-window", "policy": "open-weights-vs-closed-models", "regulation": "open-weights-vs-closed-models", "adoption": "rag-explained-for-business", "data": "rag-explained-for-business", "business": "rag-explained-for-business", "robotics": "what-is-an-ai-agent", "markets": "ai-model-tiers-explained"}

# Per-section "Start here" reading paths (ordered explainer slugs) and glossary terms; missing slugs are skipped at build time.
START_HERE = {
    "security": (["prompt-injection-explained", "ai-agents-security-checklist-for-cisos", "ai-incident-response-plan", "what-are-non-human-identities"], ["Prompt injection", "Indirect prompt injection", "Non-human identity", "Sandbox escape", "LLMjacking"]),
    "health": (["how-to-read-an-ai-benchmark", "rag-explained-for-business", "open-source-ai-licenses-explained"], ["510(k) clearance", "Hallucination", "Grounding", "Evaluation (eval)"]),
    "markets": (["ai-data-center-economics", "what-is-inference-and-why-it-costs-so-much", "ai-model-tiers-explained", "llm-api-pricing-explained"], ["Lock-up period", "Adjusted operating loss", "Spot compute", "Compute", "Frontier model"]),
    "robotics": (["what-is-an-ai-agent", "how-to-read-an-ai-benchmark", "open-weights-vs-closed-models"], ["World action model", "Physics engine (robot simulation)", "Agent harness", "Synthetic data"]),
    "models": (["ai-model-tiers-explained", "how-to-read-an-ai-benchmark", "open-weights-vs-closed-models", "what-is-a-context-window"], ["Mixture of experts (MoE)", "Active parameters", "Reasoning model", "Distillation", "NVFP4"]),
    "policy": (["open-weights-vs-closed-models", "open-source-ai-licenses-explained", "ai-incident-response-plan"], ["Frontier AI framework", "Public nuisance (AI litigation)", "Staged release", "Deepfake"]),
    "business": (["rag-explained-for-business", "what-is-an-ai-agent", "llm-api-pricing-explained", "ai-data-center-economics"], ["Cost per task", "Sub-processor", "Spend cap (API)", "Network token (payments)", "Agent"]),
    "tools": (["llm-api-pricing-explained", "what-is-an-ai-agent", "what-is-a-context-window", "what-is-inference-and-why-it-costs-so-much"], ["Prompt caching", "Batch API", "Model Context Protocol (MCP)", "Semantic versioning", "Tool use (function calling)"]),
}
def start_here(key, explainers):
    slugs, terms = START_HERE.get(key, ([], []))
    bys = {e["slug"]: e for e in explainers}
    ex = [bys[x] for x in slugs if x in bys][:4]
    byt = {t["term"].lower(): t for t in GLOSSARY}
    ts = [byt[t.lower()] for t in terms if t.lower() in byt][:6]
    if not ex and not ts: return "", None
    steps = "".join(f'<a class="story tile sh" href="/learn/{e["slug"]}/"><div class="b"><div class="kicker">Step {n}</div><h3>{esc(e["title"])}</h3><p>{esc(e["summary"][:140])}…</p><p class="meta">{read_time(e["words"])} min · {esc(e.get("level", "beginner"))}</p></div></a>' for n, e in enumerate(ex, 1))
    pills = "".join(f'<a class="pill" href="/glossary/{slugify(t["term"])}/" title="{esc(t["short"])}">{esc(t["term"])}</a>' for t in ts)
    html_ = (f'<div class="band" id="start-here"><div class="hd"><h2>Start here</h2><a href="/learn/">All explainers →</a></div><p class="meta" style="margin:-6px 0 12px">New to this beat? Read these in order, then the key terms.</p><div class="grid g{min(4, max(1, len(ex)))}">{steps}</div>'
             + (f'<p style="margin-top:14px"><strong>Key terms:</strong> {pills}</p>' if pills else "") + '</div>')
    ld = {"@context": "https://schema.org", "@type": "ItemList", "name": f"Start here: {SEC[key][1]}", "itemListOrder": "https://schema.org/ItemListOrderAscending", "numberOfItems": len(ex), "itemListElement": [{"@type": "ListItem", "position": n, "name": e["title"], "url": ROOT + f"/learn/{e['slug']}/"} for n, e in enumerate(ex, 1)]}
    return html_, ld

# ---------- helpers ----------
LATEST = {"date": ""}
ICON = {
    "search": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>',
    "theme": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><circle cx="12" cy="12" r="8.5"/><path d="M12 3.5a8.5 8.5 0 0 1 0 17z" fill="currentColor"/></svg>',
    "menu": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"/></svg>',
    "close": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg>',
    "play": '<svg viewBox="0 0 24 24" width="14" height="14" fill="currentColor" aria-hidden="true"><path d="M7 5v14l12-7z"/></svg>',
    "rss": '<svg viewBox="0 0 24 24" width="14" height="14" fill="currentColor" aria-hidden="true"><circle cx="6" cy="18" r="2"/><path d="M4 10a10 10 0 0 1 10 10h-2.5A7.5 7.5 0 0 0 4 12.5zM4 4a16 16 0 0 1 16 16h-2.5A13.5 13.5 0 0 0 4 6.5z"/></svg>',
}
def short_hed(t, limit=90):
    """Fallback display headline when an item or article has no 'hed': the first clause of the long title, kept under `limit` characters."""
    t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", re.sub(r"[*`]", "", t)).strip()
    if len(t) <= limit: return t
    cut = [t.find(sep) for sep in ("; ", ": ", ". ", " — ", " – ") if 28 <= t.find(sep) <= limit]
    if cut: return t[:min(cut)].rstrip(".,")
    cands = [m.start() for m in re.finditer(r", | while | as | with | after ", t) if 35 <= m.start() <= limit]
    if cands: return t[:max(cands)].rstrip(".,")
    return t[:limit].rsplit(" ", 1)[0].rstrip(".,;:") + "…"
def clip(t, n=155):
    t = re.sub(r"\s+", " ", strip_md(str(t))).strip()
    return t if len(t) <= n else t[:n - 1].rsplit(" ", 1)[0].rstrip(",;:") + "…"
def latest_brief_url(): return f"/brief/{LATEST['date']}/" if LATEST["date"] else "/brief/"
def esc(s): return html.escape(str(s), quote=True)
def money(v):
    if v is None: return "—"
    return ("$%.2f" % v) if v < 10 else ("$%g" % v)
def slugify(s): return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
def jd(o): return json.dumps(o, ensure_ascii=False)
def md_inline(s):
    s = esc(s)
    s = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+|/[^)\s]*)\)", r'<a href="\2">\1</a>', s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"`(.+?)`", r"<code>\1</code>", s)
    s = re.sub(r"(?<!\*)\*(?!\*)(.+?)\*(?!\*)", r"<em>\1</em>", s)
    return s
def strip_md(s): return re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", re.sub(r"[*`]", "", s))
def md_block(text):
    out, buf, lst = [], [], None
    def flush():
        nonlocal buf
        if buf: out.append("<p>" + md_inline(" ".join(buf)) + "</p>"); buf = []
    for line in text.strip().split("\n"):
        l = line.rstrip()
        if not l:
            flush()
            if lst: out.append(f"</{lst}>"); lst = None
            continue
        if l.startswith("### "): flush(); out.append(f'<h3 id="{slugify(strip_md(l[4:]))}">{md_inline(l[4:])}</h3>'); continue
        if l.startswith("## "): flush(); out.append(f'<h2 id="{slugify(strip_md(l[3:]))}">{md_inline(l[3:])}</h2>'); continue
        if l.startswith("- "):
            flush()
            if lst != "ul":
                if lst: out.append(f"</{lst}>")
                out.append("<ul>"); lst = "ul"
            out.append(f"<li>{md_inline(l[2:])}</li>"); continue
        if re.match(r"^\d+\. ", l):
            flush()
            if lst != "ol":
                if lst: out.append(f"</{lst}>")
                out.append("<ol>"); lst = "ol"
            out.append(f"<li>{md_inline(re.sub(r'^\d+\. ', '', l))}</li>"); continue
        buf.append(l)
    flush()
    if lst: out.append(f"</{lst}>")
    return "\n".join(out)
def fmt_date(iso): return datetime.date.fromisoformat(iso).strftime("%A, %B %-d, %Y")
def short_date(iso): return datetime.date.fromisoformat(iso).strftime("%b %-d, %Y")
def read_time(words): return max(1, round(words / 230))
def write(path, content):
    if path.endswith(".html"): content = optimize_html(content)
    p = os.path.join(OUT, path); os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f: f.write(content)
def ensure_dir(path): os.makedirs(os.path.join(OUT, path), exist_ok=True)

# ---------- data ----------
def load_briefs():
    briefs = []
    for p in sorted(glob.glob(os.path.join(DATA, "briefs", "*.json"))):
        b = json.load(open(p, encoding="utf-8")); b["date"] = os.path.basename(p)[:-5]
        for i, it in enumerate(b["items"]):
            it.setdefault("id", f"{b['date']}-{i+1}")
            it.setdefault("audiences", list(it.get("why", {}).keys()))
            it.setdefault("tags", [])
            it["sources"] = it.get("sources") or ([it["source"]] if it.get("source") else [])
            it["stat"] = it.get("stat") or art.key_stat(it["title"]) or art.key_stat(it["summary"])
            it["img"] = f"/img/stories/{it['id']}.webp"
            it["words"] = len((it["title"] + " " + it["summary"] + " " + " ".join(it.get("why", {}).values())).split())
            it["title_long"] = it["title"]; it["title"] = it.get("hed") or short_hed(it["title"])
        b["words"] = sum(it["words"] for it in b["items"]) + len(b.get("intro", "").split()) + len(b.get("one_thing", "").split())
        briefs.append(b)
    briefs.sort(key=lambda b: b["date"], reverse=True)
    return briefs
def load_articles():
    arts = []
    for p in sorted(glob.glob(os.path.join(DATA, "articles", "*.json"))):
        a = json.load(open(p, encoding="utf-8"))
        a.setdefault("slug", os.path.basename(p)[:-5][11:]); a.setdefault("updated", a["published"])
        a.setdefault("tags", []); a["sources"] = a.get("sources") or []
        a["stat"] = a.get("stat") or art.key_stat(a["title"]) or art.key_stat(a.get("dek", ""))
        a["art"] = f"/img/articles/{a['slug']}.webp"; a["og"] = f"/img/og/{a['slug']}.jpg"
        ph = a.get("photo") or {}
        a["img"] = ph["file"] if ph.get("file") and os.path.exists(os.path.join(OUT, ph["file"].lstrip("/"))) else a["art"]
        if a["img"] == a["art"]: a.pop("photo", None)
        a["words"] = len(a["body"].split()); a["url"] = f"/{a['section']}/{a['slug']}/"
        a["title_long"] = a["title"]; a["title"] = a.get("hed") or short_hed(a["title"])
        arts.append(a)
    arts.sort(key=lambda a: (a["published"], a["slug"]), reverse=True)
    return arts
def load_explainers():
    ex = []
    for p in sorted(glob.glob(os.path.join(DATA, "explainers", "*.json"))):
        e = json.load(open(p, encoding="utf-8")); e.setdefault("slug", os.path.basename(p)[:-5])
        e["img"] = f"/img/learn/{e['slug']}.webp"; e["words"] = len(e["body"].split()); ex.append(e)
    ex.sort(key=lambda e: e.get("updated", ""), reverse=True)
    return ex
GLOSSARY = json.load(open(os.path.join(DATA, "glossary.json"), encoding="utf-8"))
TRACKERS = {os.path.basename(p)[:-5]: json.load(open(p, encoding="utf-8")) for p in glob.glob(os.path.join(DATA, "trackers", "*.json"))}
CAL_PATH = os.path.join(DATA, "calendar.json")
CALENDAR = json.load(open(CAL_PATH, encoding="utf-8")) if os.path.exists(CAL_PATH) else {"title": "Dates to watch", "intro": "", "events": []}

# ---------- assets ----------
CSS = r"""
/* AI Briefing v4 design system. Self-hosted variable fonts (SIL OFL 1.1; files in /assets/fonts/, licences alongside) */
@font-face{font-family:Inter;font-style:normal;font-weight:100 900;font-display:swap;src:url(/assets/fonts/inter-latin-wght-normal.woff2) format('woff2-variations');unicode-range:U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD}
@font-face{font-family:Inter;font-style:normal;font-weight:100 900;font-display:swap;src:url(/assets/fonts/inter-latin-ext-wght-normal.woff2) format('woff2-variations');unicode-range:U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF}
@font-face{font-family:Newsreader;font-style:normal;font-weight:200 800;font-display:swap;src:url(/assets/fonts/newsreader-latin-wght-normal.woff2) format('woff2-variations');unicode-range:U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD}
@font-face{font-family:Newsreader;font-style:normal;font-weight:200 800;font-display:swap;src:url(/assets/fonts/newsreader-latin-ext-wght-normal.woff2) format('woff2-variations');unicode-range:U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF}
@font-face{font-family:Newsreader;font-style:italic;font-weight:200 800;font-display:swap;src:url(/assets/fonts/newsreader-latin-wght-italic.woff2) format('woff2-variations');unicode-range:U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD}
@font-face{font-family:Newsreader;font-style:italic;font-weight:200 800;font-display:swap;src:url(/assets/fonts/newsreader-latin-ext-wght-italic.woff2) format('woff2-variations');unicode-range:U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF}

:root{--paper:#fbfaf8;--paper2:#f3f1ec;--paper3:#e9e6df;--ink:#121212;--ink2:#3d3b37;--mute:#6a665f;--line:#e5e1d9;--line2:#d4cfc5;--acc:#2445d6;--acc-h:#1a33a6;--acc2:#edf0fd;--red:#c0271f;--ok:#1d7a4a;--warn:#9a5f0c;
--serif:Newsreader,Georgia,"Times New Roman",serif;--sans:Inter,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;--max:1240px;--r:6px;--head:64px;color-scheme:light}
@media(prefers-color-scheme:dark){:root:not([data-theme=light]){--paper:#0f1012;--paper2:#16171a;--paper3:#1f2125;--ink:#f1efea;--ink2:#c9c5bd;--mute:#8d8981;--line:#25272b;--line2:#33363b;--acc:#93a6ff;--acc-h:#b6c3ff;--acc2:#1a2042;--red:#ff6f63;--ok:#5bd394;--warn:#f0b35a;color-scheme:dark}}
:root[data-theme=dark]{--paper:#0f1012;--paper2:#16171a;--paper3:#1f2125;--ink:#f1efea;--ink2:#c9c5bd;--mute:#8d8981;--line:#25272b;--line2:#33363b;--acc:#93a6ff;--acc-h:#b6c3ff;--acc2:#1a2042;--red:#ff6f63;--ok:#5bd394;--warn:#f0b35a;color-scheme:dark}

*{box-sizing:border-box}html{-webkit-text-size-adjust:100%;scroll-behavior:smooth;scroll-padding-top:calc(var(--head) + 16px)}
body{margin:0;background:var(--paper);color:var(--ink);font:400 17px/1.6 var(--sans);-webkit-font-smoothing:antialiased;-moz-osx-font-smoothing:grayscale;text-rendering:optimizeLegibility;font-feature-settings:"cv11","ss01"}
a{color:var(--acc);text-decoration:none}a:hover{color:var(--acc-h);text-decoration:underline;text-underline-offset:3px;text-decoration-thickness:1px}
main p a:not(.btn),.lede a,.trust a,.tl .meta a,td a{text-decoration:underline;text-decoration-thickness:1px;text-underline-offset:3px;text-decoration-color:color-mix(in srgb,currentColor 40%,transparent)}
main p a:not(.btn):hover{text-decoration-color:currentColor}
img{max-width:100%;height:auto;display:block}
:focus-visible{outline:2px solid var(--acc);outline-offset:2px;border-radius:2px}
h1,h2,h3,h4,.serif{font-family:var(--serif);font-weight:600;letter-spacing:-.012em;line-height:1.12;font-optical-sizing:auto;text-wrap:balance}
h1{font-size:clamp(32px,4.2vw,50px);line-height:1.06;margin:.15em 0 .35em;letter-spacing:-.02em}
h2{font-size:clamp(24px,2.6vw,30px);margin:1.6em 0 .5em}h3{font-size:21px;margin:1em 0 .4em}
p{margin:0 0 1em;text-wrap:pretty}
code{font:14px ui-monospace,SFMono-Regular,Menlo,monospace;background:var(--paper2);padding:1px 5px;border-radius:4px}
.wrap{max-width:var(--max);margin:0 auto;padding:0 24px}
@media(max-width:600px){.wrap{padding:0 18px}body{font-size:16.5px}}
.vh{position:absolute!important;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}

/* ---------- masthead ---------- */
#prog{position:fixed;top:0;left:0;height:2px;width:0;background:var(--acc);z-index:60;transition:width .12s linear}
.skipnav{position:absolute;left:-9999px;top:8px;z-index:1000;background:var(--ink);color:var(--paper);padding:10px 14px;border-radius:6px;font-weight:600}.skipnav:focus{left:8px}main:focus{outline:none}
header.mast{position:sticky;top:0;z-index:40;background:color-mix(in srgb,var(--paper) 88%,transparent);-webkit-backdrop-filter:saturate(1.6) blur(14px);backdrop-filter:saturate(1.6) blur(14px);border-bottom:1px solid var(--line)}
header.mast .bar{display:flex;align-items:center;gap:28px;height:var(--head)}
.logo{display:inline-flex;align-items:center;gap:10px;color:var(--ink);white-space:nowrap;flex:0 0 auto}.logo:hover{text-decoration:none;color:var(--ink)}
.logo .mk{display:inline-grid;place-items:center;width:30px;height:30px;border-radius:7px;background:var(--ink);color:var(--paper);font:640 20px/1 var(--serif);position:relative}
.logo .mk:after{content:"";position:absolute;left:8px;right:8px;bottom:5px;height:2px;border-radius:2px;background:var(--acc)}
.logo .wm{font:620 23px/1 var(--serif);letter-spacing:-.02em}
nav.main{display:flex;gap:2px;flex:1 1 auto;min-width:0;overflow:hidden}
nav.main a{color:var(--ink2);padding:8px 10px;font-size:14.5px;font-weight:500;white-space:nowrap;border-radius:6px;position:relative}
nav.main a:hover{color:var(--ink);text-decoration:none;background:var(--paper2)}
nav.main a.on{color:var(--ink)}nav.main a.on:after{content:"";position:absolute;left:10px;right:10px;bottom:-12px;height:2px;background:var(--ink)}
.tools{display:flex;gap:4px;align-items:center;margin-left:auto;flex:0 0 auto}
.ibtn{display:inline-grid;place-items:center;width:38px;height:38px;border:0;background:transparent;color:var(--ink);border-radius:8px;cursor:pointer;padding:0}
.ibtn:hover{background:var(--paper2);text-decoration:none;color:var(--ink)}.ibtn svg{width:19px;height:19px}
#menuBtn{display:none}
@media(max-width:1100px){nav.main{display:none}#menuBtn{display:inline-grid}}
@media(max-width:560px){.logo .wm{font-size:21px}.tools .btn{display:none}}

/* ---------- buttons, pills, labels ---------- */
.btn{display:inline-flex;align-items:center;gap:8px;background:var(--ink);color:var(--paper);padding:10px 18px;border-radius:999px;font:600 15px/1.2 var(--sans);border:1px solid var(--ink);cursor:pointer;white-space:nowrap}
.btn:hover{text-decoration:none;color:var(--paper);background:var(--ink2);border-color:var(--ink2)}
.btn.sm{padding:8px 14px;font-size:14px}
.btn.ghost{background:transparent;color:var(--ink);border-color:var(--line2)}.btn.ghost:hover{border-color:var(--ink);background:transparent;color:var(--ink)}
.btn.acc{background:var(--acc);border-color:var(--acc);color:#fff}.btn.acc:hover{background:var(--acc-h);border-color:var(--acc-h)}
.kicker{color:var(--acc);font:650 12px/1.3 var(--sans);letter-spacing:.11em;text-transform:uppercase}
.kicker a{color:inherit}.kicker .sep{color:var(--mute);margin:0 6px}
.pill{display:inline-block;font:500 12.5px/1.5 var(--sans);padding:3px 10px;border-radius:999px;border:1px solid var(--line2);color:var(--ink2);margin:0 6px 6px 0;background:transparent}
a.pill:hover{border-color:var(--ink);color:var(--ink);text-decoration:none}
.chip{flex:0 0 auto;display:inline-block;font:650 11px/1.5 var(--sans);letter-spacing:.08em;text-transform:uppercase;color:var(--acc);min-width:108px;padding-top:2px}
.dev{display:inline-flex;align-items:center;gap:6px;color:var(--red);font:650 11px/1 var(--sans);letter-spacing:.09em;text-transform:uppercase;margin-right:10px;vertical-align:.18em;white-space:nowrap}
.dev:before{content:"";width:7px;height:7px;border-radius:50%;background:currentColor;box-shadow:0 0 0 3px color-mix(in srgb,currentColor 18%,transparent)}
.badge{background:var(--acc);color:#fff;border-radius:999px;font-size:11px;padding:2px 8px;margin-left:8px;font-weight:700;display:none;letter-spacing:.04em}
.meta{color:var(--mute);font-size:14px}
.lede{font-size:clamp(18px,1.8vw,21px);line-height:1.5;color:var(--ink2);max-width:780px}

/* ---------- layout primitives ---------- */
main{padding:28px 0 72px}
.grid{display:grid;gap:32px 26px}.g2{grid-template-columns:repeat(2,minmax(0,1fr))}.g3{grid-template-columns:repeat(3,minmax(0,1fr))}.g4{grid-template-columns:repeat(4,minmax(0,1fr))}.g1{grid-template-columns:minmax(0,1fr)}
@media(max-width:980px){.g3,.g4{grid-template-columns:repeat(2,minmax(0,1fr))}}@media(max-width:640px){.g2,.g3,.g4{grid-template-columns:minmax(0,1fr)}}
.band{margin:56px 0 0}
.band .hd{display:flex;align-items:baseline;justify-content:flex-start;gap:8px 18px;flex-wrap:wrap;border-top:2px solid var(--ink);padding-top:12px;margin-bottom:22px}
.band .hd h2{margin:0 auto 0 0;font:700 13px/1.3 var(--sans);letter-spacing:.13em;text-transform:uppercase;color:var(--ink)}
.band .hd a{font-size:14px;font-weight:500;white-space:nowrap;color:var(--ink2)}.band .hd a:hover{color:var(--acc)}
.band .hd .meta{font-size:13px}
.card{background:var(--paper2);border:1px solid var(--line);border-radius:10px;padding:20px 22px;color:inherit;display:block}.card h3{margin:4px 0 6px}.card p{margin:0;color:var(--ink2);font-size:15px}
a.card:hover{text-decoration:none;border-color:var(--line2);background:var(--paper3)}
.tile{display:block;color:inherit}.tile:hover{text-decoration:none;color:inherit}.tile:hover h3{color:var(--acc)}
.hero{padding:8px 0 10px;max-width:900px}.hero h1{max-width:900px}.dateline{font-size:15px;color:var(--mute)}

/* ---------- story cards ---------- */
.story{display:flex;flex-direction:column;color:inherit;min-width:0}
.story img{aspect-ratio:16/9;object-fit:cover;width:100%;border-radius:var(--r);background:var(--paper3)}
.story .b{padding:14px 0 0}.story .kicker{margin-bottom:6px}
.story h3{font-size:21px;line-height:1.2;margin:0 0 8px;transition:color .15s}
.story p{color:var(--ink2);font-size:15px;line-height:1.5;margin:0;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
.story .m{font-size:13px;color:var(--mute);margin-top:10px;display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.story.tile.sh{display:block}.story.tile.sh .b{padding:18px;background:var(--paper2);border:1px solid var(--line);border-radius:10px;height:100%}.story.tile.sh .kicker{margin-bottom:4px}
.statbig{font:600 46px/1 var(--serif);color:var(--ink);letter-spacing:-.02em;font-variant-numeric:lining-nums}

/* ---------- home front ---------- */
.dayline{display:flex;flex-wrap:wrap;align-items:baseline;justify-content:space-between;gap:8px 20px;border-bottom:1px solid var(--line);padding:0 0 14px;margin:0 0 26px}
.dayline .d{font:650 13px/1.3 var(--sans);letter-spacing:.12em;text-transform:uppercase;color:var(--ink)}
.dayline .m{font-size:14px;color:var(--mute)}.dayline .m a{color:var(--ink2);font-weight:500}
.front{display:grid;grid-template-columns:minmax(0,1.72fr) minmax(0,1fr);gap:44px;align-items:start}
.front .hero-s{display:block;color:inherit}.front .hero-s:hover{text-decoration:none}
.front .hero-s img{aspect-ratio:16/9;object-fit:cover;width:100%;border-radius:var(--r);margin-bottom:18px}
.front .hero-s h1{font-size:clamp(30px,3.5vw,46px);margin:.25em 0 .35em;transition:color .15s}.front .hero-s:hover h1{color:var(--acc)}
.front .hero-s p{color:var(--ink2);font-size:18px;line-height:1.55;max-width:720px}
.front .hero-s .m{font-size:14px;color:var(--mute)}
.front .side{display:flex;flex-direction:column;gap:0;border-left:1px solid var(--line);padding-left:32px}
.side .lbl{font:700 13px/1.3 var(--sans);letter-spacing:.13em;text-transform:uppercase;margin:0 0 6px}
.topl{list-style:none;margin:0 0 18px;padding:0;counter-reset:t}
.topl li{counter-increment:t;border-bottom:1px solid var(--line)}.topl li:last-child{border-bottom:0}
.topl a{display:grid;grid-template-columns:30px 1fr;gap:4px 10px;padding:15px 0;color:inherit}
.topl a:before{content:counter(t);grid-row:1/3;font:600 26px/1 var(--serif);color:var(--line2);padding-top:2px}
.topl a:hover{text-decoration:none}.topl a:hover .t{color:var(--acc)}
.topl .k{font:650 11px/1.3 var(--sans);letter-spacing:.1em;text-transform:uppercase;color:var(--acc)}
.topl .t{font:600 19px/1.25 var(--serif);letter-spacing:-.01em;transition:color .15s}
.one{margin:48px 0 0;display:grid;grid-template-columns:180px 1fr;gap:24px;border-top:1px solid var(--line);border-bottom:1px solid var(--line);padding:26px 0}
.one .kicker{padding-top:6px}
.one p{font:500 clamp(21px,2.2vw,27px)/1.38 var(--serif);letter-spacing:-.01em;margin:0;color:var(--ink);font-style:italic}
@media(max-width:700px){.one{grid-template-columns:1fr;gap:8px}}
.nums{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:24px}
.nums a{display:block;color:inherit;border-top:1px solid var(--line2);padding-top:14px}.nums a:hover{text-decoration:none}.nums a:hover .statbig{color:var(--acc)}
.nums p{font-size:14.5px;line-height:1.45;color:var(--ink2);margin:10px 0 0}
@media(max-width:960px){.front{grid-template-columns:1fr;gap:28px}.front .side{border-left:0;padding-left:0;border-top:2px solid var(--ink);padding-top:12px}}

/* lens strip */
.lensbar{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin:0}
.lensbar .l{font:650 12px/1 var(--sans);letter-spacing:.11em;text-transform:uppercase;color:var(--mute);margin-right:6px}
.lensbar button{font:500 14px/1 var(--sans);padding:9px 14px;border-radius:999px;border:1px solid var(--line2);background:transparent;color:var(--ink2);cursor:pointer}
.lensbar button:hover{border-color:var(--ink);color:var(--ink)}.lensbar button[aria-pressed=true]{background:var(--ink);border-color:var(--ink);color:var(--paper)}
.lensout{margin-top:18px}

/* headline lists */
.hl{border-top:0}
.hl a{display:grid;grid-template-columns:190px 1fr;gap:6px 18px;align-items:baseline;padding:14px 0;border-bottom:1px solid var(--line);color:inherit;font:600 19px/1.3 var(--serif);letter-spacing:-.005em}
.hl a:first-child{padding-top:4px}.hl a:hover{text-decoration:none;color:var(--acc)}
.hl .k{font:600 11.5px/1.5 var(--sans);letter-spacing:.09em;text-transform:uppercase;color:var(--mute)}
@media(max-width:700px){.hl a{grid-template-columns:1fr;gap:4px}}

/* section columns */
.secband{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:36px 26px}
@media(max-width:1100px){.secband{grid-template-columns:repeat(2,minmax(0,1fr))}}@media(max-width:620px){.secband{grid-template-columns:1fr}}
.secband .col h3{margin:0 0 12px;font:700 12.5px/1.3 var(--sans);letter-spacing:.12em;text-transform:uppercase;border-top:1px solid var(--ink);padding-top:10px}
.secband .col h3 a{color:var(--ink)}
.secband .col .t{display:block;color:inherit;padding:12px 0;border-top:1px solid var(--line);font:600 17.5px/1.28 var(--serif)}
.secband .col .t:first-of-type{border-top:0;padding-top:0}
.secband .col .t:hover{color:var(--acc);text-decoration:none}
.secband .col .t small{display:block;font:400 13px/1.45 var(--sans);color:var(--mute);margin-top:6px}
.secband .col img{aspect-ratio:16/9;object-fit:cover;border-radius:var(--r);margin-bottom:12px;width:100%}
.roles{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px}
.roles a{display:block;padding:16px 18px;border:1px solid var(--line);border-radius:10px;color:inherit;background:var(--paper)}
.roles a:hover{border-color:var(--ink);text-decoration:none}.roles b{display:block;font:600 19px/1.2 var(--serif);margin-bottom:4px}.roles span{font-size:13.5px;color:var(--mute);line-height:1.4;display:block}

/* ---------- section page front ---------- */
.sec2{display:grid;grid-template-columns:132px 1fr;gap:14px;color:inherit;align-items:start;padding:16px 0;border-bottom:1px solid var(--line)}
.sec2:first-child{padding-top:0}.sec2:last-child{border-bottom:0}
.sec2 img{border-radius:4px;aspect-ratio:16/9;object-fit:cover}.sec2 h3{font-size:18px;line-height:1.25;margin:0 0 6px;transition:color .15s}.sec2 p{font-size:13px;color:var(--mute);margin:0}
.sec2:hover{text-decoration:none}.sec2:hover h3{color:var(--acc)}
.lead{display:grid;grid-template-columns:1.2fr 1fr;gap:36px;align-items:center;margin:4px 0 10px}.lead img{border-radius:var(--r);aspect-ratio:16/9;object-fit:cover;width:100%}.lead h1{margin:.1em 0 .3em}
@media(max-width:860px){.lead{grid-template-columns:1fr}}

/* ---------- brief items ---------- */
.item{border-top:1px solid var(--line);padding:34px 0;display:grid;grid-template-columns:minmax(0,1fr) 300px;gap:36px;align-items:start}
.item:first-of-type{border-top:0}
.item>a{order:2}.item>div{order:1;min-width:0}
.item img{border-radius:var(--r);aspect-ratio:16/9;object-fit:cover;width:100%}
@media(max-width:860px){.item{grid-template-columns:1fr;gap:16px}.item>a{order:0}}
.item h3{margin:0 0 10px;font-size:clamp(23px,2.3vw,28px);line-height:1.16}
.item .standfirst{font:500 18px/1.5 var(--serif);color:var(--ink);margin:0 0 10px}
.item .sum{max-width:760px;font-size:16.5px;color:var(--ink2)}
.why{display:grid;gap:0;margin:16px 0 12px;border-top:1px solid var(--line)}
.why div{display:flex;gap:14px;align-items:flex-start;font-size:15px;line-height:1.5;color:var(--ink2);padding:9px 10px;border-bottom:1px solid var(--line)}
.why div.me{background:var(--acc2);color:var(--ink)}
.src{font-size:13.5px;color:var(--mute)}.src a{color:var(--mute);text-decoration:underline;text-underline-offset:2px}
.next{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px}
.next a{font-size:13.5px;padding:6px 12px;border-radius:999px;border:1px solid var(--line2);color:var(--ink2)}
.next a:hover{border-color:var(--ink);color:var(--ink);text-decoration:none}.next a b{color:var(--ink);font-weight:600}
.share{display:flex;gap:6px;flex-wrap:wrap}
.share button,.share a{font:500 13px/1 var(--sans);padding:8px 12px;border-radius:999px;border:1px solid var(--line2);background:transparent;color:var(--ink2);cursor:pointer}
.share button:hover,.share a:hover{border-color:var(--ink);color:var(--ink);text-decoration:none}
.toolbar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:18px 0 8px}
.toolbar .btn{padding:8px 14px;font-size:14px}
.toolbar select,select.lens{padding:8px 12px;border-radius:999px;border:1px solid var(--line2);background:var(--paper);color:var(--ink);font:500 14px var(--sans)}
.toc{border:1px solid var(--line);border-radius:10px;padding:20px 24px;background:var(--paper2);margin:8px 0 26px}
.toc ol{margin:8px 0 0;padding-left:22px}.toc li{margin:8px 0;line-height:1.45}.toc li a:first-child{font-weight:500;color:var(--ink)}
.toc li .pill{margin:0 0 0 8px;vertical-align:.08em;font-size:11.5px;padding:2px 9px;min-height:24px;display:inline-flex;align-items:center}.toc li .dev{margin:0 0 0 8px}
.trust{border-top:1px solid var(--line);margin-top:28px;padding-top:14px;font-size:13px;color:var(--mute)}

/* ---------- article ---------- */
.art-head{max-width:860px;padding-top:6px}
.art-head h1{font-size:clamp(34px,4.6vw,54px);margin:.18em 0 .3em}
.art-head .lede{font:400 clamp(19px,1.9vw,22px)/1.5 var(--serif);color:var(--ink2)}
.byline{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:12px 20px;border-top:1px solid var(--line);border-bottom:1px solid var(--line);padding:12px 0;margin:22px 0 26px}
.byline .who{font-size:14px;color:var(--ink2)}.byline .who b{color:var(--ink);font-weight:600}.byline .who span{color:var(--mute)}
.byline .toolbar{margin:0}
figure.cover{margin:0 0 30px;max-width:1040px}figure.cover img{width:100%;border-radius:var(--r);aspect-ratio:16/9;object-fit:cover}
figure.cover figcaption{font-size:13px;color:var(--ink2);margin-top:8px;line-height:1.45;max-width:760px}figure.cover figcaption .credit{color:var(--mute);font-size:12px;margin-left:4px}figure.cover figcaption a{color:var(--mute);text-decoration:underline;text-underline-offset:2px}
.cover{border-radius:var(--r);margin:0 0 22px;max-width:1040px}
.art-body{display:grid;grid-template-columns:minmax(0,700px) minmax(0,300px);gap:56px;align-items:start}
@media(max-width:1060px){.art-body{grid-template-columns:1fr;gap:8px}}

.article{max-width:700px}
.article p,.article li{font:400 19.5px/1.68 var(--serif);color:var(--ink)}
.article h2{font-size:27px;margin:1.6em 0 .5em}.article h3{font-size:22px}
.article ul,.article ol{padding-left:1.2em}.article li{margin:.3em 0}
.article a{color:var(--ink);text-decoration:underline;text-decoration-color:var(--acc);text-underline-offset:3px;text-decoration-thickness:1.5px}.article a:hover{color:var(--acc)}
.article a.gl{text-decoration-style:dotted;text-decoration-color:var(--mute)}.article a.gl:hover{text-decoration-style:solid}
.whybox{border:1px solid var(--line);border-radius:10px;padding:18px 20px 8px;margin:0 0 26px;background:var(--paper2)}
.whybox .why{margin:10px 0 4px;border-top:0}.whybox .why div{padding:9px 0;flex-direction:column;gap:2px}.whybox .why div:last-child{border-bottom:0}
.whybox .why div.me{background:transparent;color:var(--ink)}.whybox .why div.me .chip{color:var(--ink)}
.whybox .more{display:none;margin:4px 0 12px;font:600 13.5px var(--sans);color:var(--acc);background:none;border:0;padding:0;cursor:pointer}
@media(max-width:760px){.whybox:not(.open) .why div:nth-child(n+3){display:none}.whybox:not(.open) .more{display:inline-block}}
.srcbox{border-top:2px solid var(--ink);padding:12px 0 6px;margin:28px 0;max-width:700px}
aside .srcbox{margin-top:0}
.srcbox h2.h4{margin:0 0 8px;font:700 12px/1.3 var(--sans);letter-spacing:.12em;text-transform:uppercase;color:var(--ink)}
.srcbox a{display:block;padding:5px 0;font-size:14.5px;line-height:1.4}
.sofar ol{margin:0;padding-left:18px}.sofar li{padding:4px 0;font-size:14.5px}.sofar li a{display:inline;padding:0}
.sofar .d{color:var(--mute);font:500 12px var(--sans);margin-right:6px;white-space:nowrap}
.kterms ul{margin:0;padding-left:0;list-style:none}.kterms li{padding:6px 0;font-size:14px;line-height:1.45;border-bottom:1px solid var(--line)}
.kterms li a{display:inline;padding:0;font-weight:600}.kterms .kd,.sofar .kd{color:var(--mute);font-size:13px;display:block}.kterms>a{margin-top:8px;font-size:13.5px}
.pn{display:grid;grid-template-columns:1fr 1fr;gap:14px;max-width:1040px;margin:30px 0 6px}
.pn a{display:block;border:1px solid var(--line);border-radius:10px;padding:14px 16px;color:inherit}.pn a:hover{border-color:var(--ink);text-decoration:none}
.pn .k{display:block;font:650 11px/1.3 var(--sans);letter-spacing:.1em;text-transform:uppercase;color:var(--mute);margin-bottom:6px}
.pn .t{font:600 17px/1.3 var(--serif)}.pn .next{text-align:right;display:block;margin:0}
@media(max-width:640px){.pn{grid-template-columns:1fr}.pn .next{text-align:left}}

/* ---------- data, misc ---------- */
table{border-collapse:collapse;width:100%;font-size:15px;margin:10px 0 18px}
th,td{text-align:left;padding:11px 12px;border-bottom:1px solid var(--line);vertical-align:top}
th{font:650 11.5px/1.3 var(--sans);letter-spacing:.09em;text-transform:uppercase;color:var(--mute);border-bottom:1px solid var(--ink)}
td.num{font-variant-numeric:tabular-nums;white-space:nowrap}tbody tr:hover td{background:var(--paper2)}
.tscroll{overflow-x:auto;-webkit-overflow-scrolling:touch}
.conf-primary{color:var(--ok)}.conf-secondary{color:var(--warn)}
.list a{display:block;padding:14px 0;border-bottom:1px solid var(--line);color:inherit;font:600 18px/1.3 var(--serif)}.list a:hover{text-decoration:none;color:var(--acc)}
.list small{display:block;color:var(--mute);font:400 13.5px/1.5 var(--sans);margin-top:4px}
.chart{width:100%;height:auto;margin:6px 0 18px}.chart text{font-family:var(--sans)}
.tl{border-left:1px solid var(--line2);margin:10px 0 0 6px;padding-left:22px}.tl .ev{position:relative;padding:0 0 20px}
.tl .ev:before{content:"";position:absolute;left:-27px;top:7px;width:9px;height:9px;border-radius:50%;background:var(--acc);box-shadow:0 0 0 3px var(--paper)}.tl .d{font-size:13px;color:var(--mute)}
#q{width:100%;padding:16px 18px;font:400 19px var(--sans);border-radius:12px;border:1px solid var(--line2);background:var(--paper);color:var(--ink)}#q:focus{outline:2px solid var(--acc);border-color:transparent}
.faq{max-width:760px}.faq details{border-top:1px solid var(--line);padding:14px 0}.faq details:last-child{border-bottom:1px solid var(--line)}
.faq summary{cursor:pointer;font:600 18px/1.35 var(--serif);list-style:none}.faq summary::-webkit-details-marker{display:none}.faq summary:after{content:"+";float:right;color:var(--mute);font-family:var(--sans)}.faq details[open] summary:after{content:"–"}
.faq details p{margin:10px 0 0;color:var(--ink2)}

/* follow box (newsletter box when a provider is configured) */
.nl{border-top:2px solid var(--ink);margin:64px 0 0;padding:22px 0 0;display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:28px;align-items:center}
.nl h2{margin:0 0 6px;font-size:28px}.nl p{color:var(--ink2);margin:0}.nl small{color:var(--mute);display:block;margin-top:8px;font-size:13px}
.nl form{display:flex;gap:8px;flex-wrap:wrap}.nl input[type=email]{flex:1 1 220px;padding:12px 16px;border-radius:999px;border:1px solid var(--line2);background:var(--paper);color:var(--ink);font-size:16px}
.nl button{padding:12px 20px;border-radius:999px;border:0;background:var(--ink);color:var(--paper);font-weight:600;font-size:15px;cursor:pointer}
.nl .follow{display:flex;flex-wrap:wrap;gap:8px}
@media(max-width:760px){.nl{grid-template-columns:1fr;gap:14px}}

/* ---------- footer ---------- */
footer.foot{margin-top:24px;border-top:1px solid var(--line);background:var(--paper2);padding:44px 0 56px;font-size:14px;color:var(--mute)}
footer.foot .cols{display:grid;grid-template-columns:1.4fr repeat(3,1fr);gap:28px}
footer.foot h2.h4{margin:0 0 12px;font:700 12px/1.3 var(--sans);letter-spacing:.12em;text-transform:uppercase;color:var(--ink)}
footer.foot a{color:var(--ink2);display:block;padding:3px 0}
footer.foot a.logo{display:inline-flex;padding:0}footer.foot a:hover{color:var(--ink)}
footer.foot .about p{margin:12px 0 0;max-width:340px;line-height:1.55}
footer.foot .legal{border-top:1px solid var(--line);margin-top:34px;padding-top:18px;display:flex;flex-wrap:wrap;justify-content:space-between;gap:10px;font-size:13px}
footer.foot .legal a{display:inline;padding:0;margin-left:14px}
@media(max-width:860px){footer.foot .cols{grid-template-columns:1fr 1fr}footer.foot .about{grid-column:1/-1}}

/* ---------- menu ---------- */
#menu{display:none;position:fixed;inset:0;background:var(--paper);z-index:80;overflow:auto;padding:0 0 48px}#menu.on{display:block}
#menu .top{display:flex;justify-content:space-between;align-items:center;height:var(--head);border-bottom:1px solid var(--line);margin-bottom:8px}
#menu h2.h4{margin:24px 0 6px;color:var(--mute);font:650 12px/1.3 var(--sans);letter-spacing:.12em;text-transform:uppercase}
#menu a.i{display:block;padding:12px 0;border-bottom:1px solid var(--line);color:var(--ink);font:600 20px/1.25 var(--serif)}#menu a.i:hover{text-decoration:none;color:var(--acc)}
#menu .meta{font:400 13px var(--sans)}

#stick{position:fixed;left:0;right:0;bottom:-160px;background:var(--ink);color:var(--paper);padding:12px 16px;z-index:30;transition:bottom .3s}#stick.on{bottom:0}
#stick .wrap{display:flex;gap:10px;align-items:center;flex-wrap:wrap;justify-content:space-between}#stick form{display:flex;gap:6px;flex:1 1 300px}#stick input{flex:1;padding:10px 12px;border-radius:999px;border:0;font-size:15px}#stick button{padding:10px 16px;border-radius:999px;border:0;background:var(--acc);color:#fff;font-weight:600}#stick .x{background:none;border:0;color:#aaa;font-size:22px;cursor:pointer}

@media (prefers-reduced-motion:reduce){*,*::before,*::after{animation-duration:.01ms!important;animation-iteration-count:1!important;transition-duration:.01ms!important;scroll-behavior:auto!important}}
@media print{@page{margin:16mm}html,body{background:#fff!important;color:#000!important}header.mast,#menu,#stick,#prog,.skipnav,.toolbar,.share,.nl,footer.foot,.lensbar,.ibtn,button,.next,.pn,.secband,[data-forlens],aside{display:none!important}body{font-size:11pt}main,.wrap{max-width:none!important;padding:0!important}.art-body{display:block}.item,.tile,.card,.band{break-inside:avoid;page-break-inside:avoid;box-shadow:none!important}.item{display:block!important}.item img,.story img,figure.cover,.cover img{display:none!important}a{color:#000!important;text-decoration:none!important}.src a[href^="http"]::after,.srcbox a[href^="http"]::after{content:" (" attr(href) ")";font-size:9pt;color:#444;word-break:break-all}h1,h2,h3{page-break-after:avoid}}
"""

JS = r"""
(function(){
var d=document,ls=window.localStorage,root=d.documentElement;function g(k){try{return ls.getItem(k)}catch(e){return null}}function s(k,v){try{ls.setItem(k,v)}catch(e){}}
var tb=d.getElementById('themeBtn');if(tb){tb.onclick=function(){var cur=root.getAttribute('data-theme')||(matchMedia('(prefers-color-scheme:dark)').matches?'dark':'light');var n=cur==='dark'?'light':'dark';root.setAttribute('data-theme',n);s('theme',n)}}
var pr=d.getElementById('prog');if(pr&&d.querySelector('.article,.item')){addEventListener('scroll',function(){var h=d.documentElement.scrollHeight-innerHeight;pr.style.width=(h>0?Math.min(100,scrollY/h*100):0)+'%'},{passive:true})}
var AUD={executives:'Executives',finance:'Finance',security:'Security',ml:'ML engineers',developers:'Developers',beginners:'Beginners'};
function applyLens(k){d.querySelectorAll('.why').forEach(function(w){var rows=[].slice.call(w.children);rows.forEach(function(r){r.classList.toggle('me',!!k&&r.getAttribute('data-aud')===k)});if(k){rows.filter(function(r){return r.getAttribute('data-aud')===k}).forEach(function(r){w.insertBefore(r,w.firstChild)})}});
d.querySelectorAll('[data-forlens]').forEach(function(e){e.style.display=(k&&e.getAttribute('data-forlens')===k)?'':'none'});
d.querySelectorAll('[data-setlens]').forEach(function(b){b.setAttribute('aria-pressed',String((b.getAttribute('data-setlens')||'')===(k||'')))});
d.querySelectorAll('select.lens').forEach(function(o){o.value=k||''})}
function setLens(k){s('lens',k||'');applyLens(k)}
d.querySelectorAll('[data-setlens]').forEach(function(b){b.onclick=function(){setLens(b.getAttribute('data-setlens'))}});
d.querySelectorAll('select.lens').forEach(function(sel){sel.onchange=function(){setLens(sel.value)}});
applyLens(g('lens')||'');
d.querySelectorAll('.whybox .more').forEach(function(b){b.onclick=function(){b.parentNode.classList.add('open')}});
var mb=d.getElementById('menuBtn'),mn=d.getElementById('menu');if(mb&&mn){mb.onclick=function(){mn.classList.add('on');mb.setAttribute('aria-expanded','true');var c=mn.querySelector('.close');if(c)c.focus()};var mc=mn.querySelector('.close');if(mc)mc.onclick=function(){mn.classList.remove('on');mb.setAttribute('aria-expanded','false');mb.focus()};addEventListener('keydown',function(e){if(e.key==='Escape'&&mn.classList.contains('on')&&mc)mc.click()})}
var lb=d.getElementById('listenBtn');if(lb){if(!('speechSynthesis' in window)){lb.style.display='none'}else{var speaking=false,lbl=lb.innerHTML;lb.onclick=function(){if(speaking){speechSynthesis.cancel();speaking=false;lb.innerHTML=lbl;return}var txt=[].map.call(d.querySelectorAll('[data-speak]'),function(e){return e.textContent}).join('. ');var u=new SpeechSynthesisUtterance(txt);u.rate=1.02;u.onend=function(){speaking=false;lb.innerHTML=lbl};speechSynthesis.cancel();speechSynthesis.speak(u);speaking=true;lb.textContent='Stop'}}}
d.querySelectorAll('[data-share]').forEach(function(b){b.onclick=function(){var url=b.getAttribute('data-share'),ti=b.getAttribute('data-title')||d.title;if(navigator.share){navigator.share({title:ti,url:url}).catch(function(){})}else{if(navigator.clipboard)navigator.clipboard.writeText(url);b.textContent='Link copied'}}});
var last=g('lastSeen'),cur=d.body.getAttribute('data-latest');if(cur){if(last&&last<cur){d.querySelectorAll('.badge').forEach(function(b){b.style.display='inline-block';b.textContent='New'})}s('lastSeen',cur)}
var st=d.getElementById('stick');if(st&&!g('nl_dismissed')&&!g('nl_pending')){var shown=false;addEventListener('scroll',function(){if(!shown){var h=d.documentElement.scrollHeight-innerHeight;if(h>0&&scrollY/h>0.6){st.classList.add('on');shown=true}}},{passive:true});var x=st.querySelector('.x');if(x)x.onclick=function(){st.classList.remove('on');s('nl_dismissed','1')}}
d.querySelectorAll('form.nlf').forEach(function(f){f.addEventListener('submit',function(){var e=f.querySelector('input[type=email]');if(e)s('nl_pending',e.value)})});
var q=d.getElementById('q');if(q){var idx=null,res=d.getElementById('res');var esc=function(t){return String(t).replace(/[&<>"]/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})};var run=function(){var v=q.value.trim().toLowerCase();if(!idx||v.length<2){res.innerHTML='';return}var terms=v.split(/\s+/);var hits=idx.map(function(it){var h=(it.t+' '+it.s).toLowerCase(),sc=0;terms.forEach(function(w){if(it.t.toLowerCase().indexOf(w)>=0)sc+=3;if(h.indexOf(w)>=0)sc+=1});return[sc,it]}).filter(function(x){return x[0]>0}).sort(function(a,b){return b[0]-a[0]}).slice(0,30);res.innerHTML=hits.map(function(x){var it=x[1];return'<a href="'+esc(it.u)+'">'+esc(it.t)+'<small>'+esc(it.k)+' · '+esc(it.s.slice(0,150))+'</small></a>'}).join('')||'<p class="meta">No matches.</p>'};q.oninput=run;var qs=new URLSearchParams(location.search).get('q');if(qs)q.value=qs;fetch('/search.json').then(function(r){return r.json()}).then(function(j){idx=j;run()});q.focus()}
if('serviceWorker' in navigator){navigator.serviceWorker.register('/sw.js').catch(function(){})}
})();
"""

SW = r"""
const C='aib-v5';self.addEventListener('install',e=>{e.waitUntil(caches.open(C).then(c=>c.addAll(['/','/brief/','/assets/site.css','/assets/site.js'])).then(()=>self.skipWaiting()))});
self.addEventListener('activate',e=>{e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(x=>x!==C).map(x=>caches.delete(x)))).then(()=>self.clients.claim()))});
self.addEventListener('fetch',e=>{const r=e.request;if(r.method!=='GET'||!r.url.startsWith(self.location.origin))return;e.respondWith(fetch(r).then(res=>{const cp=res.clone();caches.open(C).then(c=>c.put(r,cp));return res}).catch(()=>caches.match(r).then(m=>m||caches.match('/'))))});
"""
ASSET_V = hashlib.md5((CSS + JS).encode()).hexdigest()[:8]
HEAD_FONTS = '<link rel="preload" as="font" type="font/woff2" href="/assets/fonts/inter-latin-wght-normal.woff2" crossorigin><link rel="preload" as="font" type="font/woff2" href="/assets/fonts/newsreader-latin-wght-normal.woff2" crossorigin>'

def nav_html(section=""):
    links = [("/brief/", "brief", "Daily brief"), ("/security/", "security", "Security"), ("/health/", "health", "Health"), ("/markets/", "markets", "Markets"), ("/robotics/", "robotics", "Robotics"), ("/models/", "models", "Models"), ("/policy/", "policy", "Policy"), ("/business/", "business", "Business"), ("/tools/", "tools", "Dev tools"), ("/trackers/", "trackers", "Trackers")]
    return "".join(f'<a href="{h}"{" class=on aria-current=page" if k == section else ""}>{t}</a>' for h, k, t in links)
def sub_html(section=""):
    links = [("/", "home", "Home"), ("/brief/", "brief", "Brief"), ("/for/", "for", "For you"), ("/trackers/", "trackers", "Trackers"), ("/topics/", "topics", "Topics"), ("/companies/", "companies", "Companies"), ("/glossary/", "glossary", "Glossary"), ("/newsletter/", "newsletter", "Newsletter")] + [(f"/{k}/", k, n) for k, n, _, _ in SECTIONS]
    return "".join(f'<a href="{h}"{" class=on aria-current=page" if k == section else ""}>{t}</a>' for h, k, t in links)

def nl_form(cls="nlf"):
    form = CFG.get("newsletter_form_html", "").strip()
    if form: return form
    return f'<form class="{cls}" action="/newsletter/thanks/" method="get"><input type="email" name="email" placeholder="you@company.com" required aria-label="Email address"><button type="submit">Subscribe free</button></form>'
def newsletter_live(): return bool(CFG.get("newsletter_form_html", "").strip())
def newsletter_box():
    if newsletter_live():
        return (f'<section class="nl" id="subscribe"><div><h2>Get the brief in your inbox</h2>'
                f'<p>One email every morning: the stories that mattered in AI, each with a one-line "why it matters" for your role.</p></div><div>{nl_form()}'
                f'<small>Free, no ads, unsubscribe any time. We never share your address.</small></div></section>')
    return (f'<section class="nl" id="follow"><div><h2>Follow AI Briefing</h2><p>A new brief every morning, plus dedicated coverage of eight beats. Follow the whole site or just the parts you need.</p></div>'
            f'<div class="follow"><a class="btn" href="/feed.xml">{ICON["rss"]} Daily brief RSS</a><a class="btn ghost" href="/for/">Feeds by role</a><a class="btn ghost" href="/topics/">Feeds by topic</a></div></section>')
def lens_prompt():
    opts = "".join(f'<button data-lens="{k}">{esc(n)}<small>{esc(who)}</small></button>' for k, n, who, _ in AUDIENCES)
    return f'<div id="lensWrap" role="dialog" aria-modal="true" aria-label="Choose your lens"><div id="lensBox"><div class="kicker">Make it yours</div><h2>Who are you reading as?</h2><p>Every story gets a one-line "why it matters" written for you. Pick once; change any time from the header.</p><div class="opts">{opts}</div><button class="skip">Just show me everything</button></div></div>'
def menu_html():
    secs = "".join(f'<a class="i" href="/{k}/">{esc(n)}</a>' for k, n, _, _ in SECTIONS)
    lenses = "".join(f'<a class="i" href="/for/{k}/">{esc(n)} <span class="meta">{esc(who)}</span></a>' for k, n, who, _ in AUDIENCES)
    return (f'<div id="menu" role="dialog" aria-modal="true" aria-label="Menu"><div class="wrap"><div class="top">{LOGO}<button class="ibtn close" aria-label="Close menu">{ICON["close"]}</button></div>'
            f'<a class="i" href="{latest_brief_url()}">Today\'s brief</a><a class="i" href="/search/">Search</a><h2 class="h4">Sections</h2>{secs}<h2 class="h4">Read as</h2>{lenses}<h2 class="h4">Reference</h2><a class="i" href="/trackers/">Trackers</a><a class="i" href="/calendar/">Dates to watch</a><a class="i" href="/topics/">Topics</a><a class="i" href="/companies/">Companies</a><a class="i" href="/learn/">Learn</a><a class="i" href="/glossary/">Glossary</a><a class="i" href="/about/">About</a></div></div>')
def sticky_bar():
    if not newsletter_live(): return ""
    return f'<div id="stick"><div class="wrap"><strong>Like this? Get tomorrow\'s brief by email, free.</strong>{nl_form("nlf")}<button class="x" aria-label="Dismiss">×</button></div></div>'
LOGO = '<a class="logo" href="/"><span class="mk" aria-hidden="true">A</span><span class="wm">AI Briefing</span></a>'
def ticker_html(briefs):
    b = briefs[0]
    items = "".join(f'<a href="/brief/{b["date"]}/#{esc(it["id"])}">{esc(strip_md(it["title"]))}</a><span class="dot">•</span>' for it in b["items"][:8])
    return f'<div class="ticker"><div class="wrap"><b>Latest</b>{items}</div></div>'


# ---------- performance: responsive images, LCP priority, inlined CSS ----------
RESP_DIRS = ("stories", "articles", "photos", "learn", "for", "briefs")
RESP_W = (400, 800, 1200)
VARIANTS = {}   # "/img/<dir>/<file>" -> [(url, width), ...] ascending
def _variant_url(src, w):
    d, f = src.split("/")[2], src.split("/")[3]
    return f"/img/r/{d}/{os.path.splitext(f)[0]}-{w}.webp"
def make_variants(articles=()):
    """WebP copies at 400/800/1200 px for every content image, so phones download a fraction of the desktop file.
    Kept between builds (only missing or stale variants are encoded). Also 4:3 and 1:1 crops of article images for structured data."""
    from PIL import Image, ImageOps
    n = 0
    for d in RESP_DIRS:
        src_dir = os.path.join(OUT, "img", d)
        if not os.path.isdir(src_dir): continue
        os.makedirs(os.path.join(OUT, "img", "r", d), exist_ok=True)
        for f in os.listdir(src_dir):
            if not f.lower().endswith((".webp", ".jpg", ".jpeg", ".png")): continue
            src = f"/img/{d}/{f}"; sp = os.path.join(src_dir, f); smt = os.path.getmtime(sp)
            im = None; out = []
            for w in RESP_W:
                vu = _variant_url(src, w); vp = os.path.join(OUT, vu.lstrip("/"))
                if not os.path.exists(vp) or os.path.getmtime(vp) < smt:
                    if im is None: im = ImageOps.exif_transpose(Image.open(sp)).convert("RGB")
                    if w > im.width: continue
                    h = round(im.height * w / im.width)
                    im.resize((w, h), Image.LANCZOS).save(vp, "WEBP", quality=72 if d == "photos" else 78, method=6); n += 1
                out.append((vu, w))
            VARIANTS[src] = out
    os.makedirs(os.path.join(OUT, "img", "ld"), exist_ok=True)
    for a in articles:
        sp = os.path.join(OUT, a["img"].lstrip("/"))
        if not os.path.exists(sp): continue
        smt = os.path.getmtime(sp); im = None
        for ratio, size in (("4x3", (1200, 900)), ("1x1", (1200, 1200))):
            vp = os.path.join(OUT, ld_crop(a, ratio).lstrip("/"))
            if not os.path.exists(vp) or os.path.getmtime(vp) < smt:
                if im is None: im = ImageOps.exif_transpose(Image.open(sp)).convert("RGB")
                ImageOps.fit(im, size, Image.LANCZOS, centering=(0.5, 0.5)).save(vp, "WEBP", quality=74, method=6); n += 1
    return n
def ld_crop(a, ratio): return f"/img/ld/{a['slug']}-{ratio}.webp"
HERO_SIZES = "(max-width: 900px) 100vw, 760px"
TILE_SIZES = "(max-width: 640px) 100vw, (max-width: 1100px) 50vw, 400px"
THUMB_SIZES = "(max-width: 640px) 34vw, 180px"
def _srcset(src):
    v = [x for x in VARIANTS.get(src, []) if os.path.exists(os.path.join(OUT, x[0].lstrip("/")))]
    return ", ".join(f"{u} {w}w" for u, w in v)
_IMG = re.compile(r'<img src="(/img/(?:' + "|".join(RESP_DIRS) + r')/[^"]+)"([^>]*)>')
def optimize_html(h):
    """Responsive srcset on content images; the first image in <main> loads eagerly at high priority;
    lazy images decode off the main thread; the stylesheet is inlined (one fewer render-blocking request)."""
    main_at = h.find('<main'); state = {"first": True}
    has_hero = 'fetchpriority="high"' in h[main_at:] if main_at >= 0 else True
    def sub(m):
        src, attrs = m.group(1), m.group(2)
        hero = 'fetchpriority="high"' in attrs
        if not has_hero and state["first"] and m.start() > main_at >= 0:
            attrs = attrs.replace(' loading="lazy"', '') + ' fetchpriority="high"'; hero = True
        if m.start() > main_at >= 0: state["first"] = False
        if 'loading="lazy"' in attrs and "decoding=" not in attrs: attrs += ' decoding="async"'
        ss = _srcset(src)
        thumb = 'class="sec2"' in h[max(0, m.start() - 160):m.start()]
        if ss: attrs = f' srcset="{ss}" sizes="{HERO_SIZES if hero else (THUMB_SIZES if thumb else TILE_SIZES)}"' + attrs
        return f'<img src="{src}"{attrs}>'
    h = _IMG.sub(sub, h)
    h = fix_heading_order(h)
    def pre(m):
        ss = _srcset(m.group(1))
        return (f'<link rel="preload" as="image" href="{m.group(1)}" imagesrcset="{ss}" imagesizes="{HERO_SIZES}" fetchpriority="high">' if ss else m.group(0))
    h = re.sub(r'<link rel="preload" as="image" href="([^"]+)" fetchpriority="high">', pre, h)
    h = h.replace(f'<link rel="stylesheet" href="/assets/site.css?v={ASSET_V}">', f"<style>{CSS_MIN}</style>")
    return h
def fix_heading_order(h):
    """Index pages go straight from the <h1> to card <h3>s; give screen readers the missing <h2> level (visually hidden)."""
    e = h.find("</h1>")
    if e < 0: return h
    h3 = h.find("<h3", e)
    if h3 < 0 or 0 <= h.find("<h2", e) < h3: return h
    at = h.rfind('<div class="grid', e, h3)
    if at < 0: at = h.rfind("<a ", e, h3)
    if at < 0: return h
    return h[:at] + '<h2 class="vh">In this section</h2>' + h[at:]
def minify_css(c):
    c = re.sub(r"/\*.*?\*/", "", c, flags=re.S)
    c = re.sub(r"\s+", " ", c)
    c = re.sub(r"\s*([{}:;,>])\s*", r"\1", c)
    return c.replace(";}", "}").strip()
CSS_MIN = minify_css(CSS)

def layout(*, title, desc, path, body, section="", jsonld=None, og_type="website", og_image=None, published=None, modified=None, noindex=False, latest=None, ticker="", preload=None):
    url = ROOT + path; og_image = og_image or (ROOT + "/og.jpg"); desc = clip(desc, 158)
    preload_tag = f'<link rel="preload" as="image" href="{preload}" fetchpriority="high">' if preload else ""
    ld = [{"@context": "https://schema.org", "@type": "NewsMediaOrganization", "name": BRAND, "url": ROOT + "/", "logo": {"@type": "ImageObject", "url": ROOT + "/icon-512.png", "width": 512, "height": 512},
           "publishingPrinciples": ROOT + "/about/", "correctionsPolicy": ROOT + "/about/#corrections"},
          {"@context": "https://schema.org", "@type": "WebSite", "name": BRAND, "url": ROOT + "/", "potentialAction": {"@type": "SearchAction", "target": ROOT + "/search/?q={search_term_string}", "query-input": "required name=search_term_string"}}]
    if jsonld: ld += jsonld if isinstance(jsonld, list) else [jsonld]
    ldtags = "".join(f'<script type="application/ld+json">{jd(x)}</script>' for x in ld)
    meta_dates = (f'<meta property="article:published_time" content="{published}">' if published else "") + (f'<meta property="article:modified_time" content="{modified}">' if modified else "")
    section_feed = next((f'<link rel="alternate" type="application/rss+xml" title="{BRAND}: {x[1]}" href="{ROOT}/{x[0]}/feed.xml">' for x in SECTIONS if x[0] == section), "")
    robots = '<meta name="robots" content="noindex">' if noindex else '<meta name="robots" content="index,follow,max-image-preview:large,max-snippet:-1,max-video-preview:-1">'
    og_w, og_h = ("1200", "675") if og_image.endswith(".webp") else ("1200", "630")
    foot_secs = "".join(f'<a href="/{k}/">{esc(n)}</a>' for k, n, _, _ in SECTIONS)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<meta name="author" content="{BRAND}"><meta name="referrer" content="strict-origin-when-cross-origin"><meta name="format-detection" content="telephone=no"><meta name="application-name" content="{BRAND}"><meta name="mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-title" content="{BRAND}"><meta name="apple-mobile-web-app-status-bar-style" content="default">
<link rel="canonical" href="{url}">
{robots}
<meta name="color-scheme" content="light dark"><meta name="theme-color" content="#fbfaf8" media="(prefers-color-scheme: light)"><meta name="theme-color" content="#0f1012" media="(prefers-color-scheme: dark)">
<script>try{{var t=localStorage.getItem('theme');if(t)document.documentElement.setAttribute('data-theme',t)}}catch(e){{}}</script>
<meta property="og:type" content="{og_type}"><meta property="og:site_name" content="{BRAND}"><meta property="og:locale" content="en_US"><meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}"><meta property="og:url" content="{url}"><meta property="og:image" content="{og_image}"><meta property="og:image:width" content="{og_w}"><meta property="og:image:height" content="{og_h}">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{esc(title)}"><meta name="twitter:description" content="{esc(desc)}"><meta name="twitter:image" content="{og_image}">
{meta_dates}
<link rel="alternate" type="application/rss+xml" title="{BRAND} daily" href="{ROOT}/feed.xml">
<link rel="alternate" type="application/feed+json" title="{BRAND} JSON feed" href="{ROOT}/feed.json">
{section_feed}
<link rel="icon" href="/favicon.svg" type="image/svg+xml"><link rel="apple-touch-icon" href="/icon-192.png"><link rel="manifest" href="/manifest.webmanifest">
{HEAD_FONTS}
<link rel="stylesheet" href="/assets/site.css?v={ASSET_V}">
{preload_tag}
{ldtags}
</head>
<body{(' data-latest="' + latest + '"') if latest else ''}>
<a class="skipnav" href="#main">Skip to content</a>
<div id="prog" aria-hidden="true"></div>
<header class="mast"><div class="wrap bar">{LOGO}<nav class="main" aria-label="Sections">{nav_html(section)}</nav><div class="tools"><a class="ibtn" href="/search/" aria-label="Search">{ICON["search"]}</a><button class="ibtn" id="themeBtn" type="button" aria-label="Switch light or dark theme">{ICON["theme"]}</button><a class="btn sm" href="{latest_brief_url()}">Today&#39;s brief</a><button class="ibtn" id="menuBtn" type="button" aria-label="Open menu" aria-expanded="false" aria-controls="menu">{ICON["menu"]}</button></div></div></header>
<main id="main" tabindex="-1"><div class="wrap">
{body}
</div></main>
<footer class="foot"><div class="wrap">
<div class="cols"><div class="about">{LOGO}<p>{esc(TAGLINE)} Every story links to its original source; summaries are written in our own words.</p></div>
<div><h2 class="h4">Sections</h2>{foot_secs}</div>
<div><h2 class="h4">Reference</h2><a href="/brief/">Brief archive</a><a href="/week/">Weekly roundups</a><a href="/trackers/">Trackers</a><a href="/calendar/">Dates to watch</a><a href="/companies/">Companies</a><a href="/topics/">Topics</a><a href="/learn/">Explainers</a><a href="/glossary/">Glossary</a></div>
<div><h2 class="h4">Follow</h2><a href="/feed.xml">RSS feed</a><a href="/feed.json">JSON feed</a><a href="/for/">Feeds by role</a>{'<a href="/newsletter/">Newsletter</a>' if newsletter_live() else ''}<a href="/search/">Search</a></div></div>
<div class="legal"><span>&copy; {datetime.date.today().year} {BRAND}. Independent; not affiliated with the companies we cover. Illustrations are made in-house; photos are credited to their owners.</span><span><a href="/about/">About</a><a href="/about/#corrections">Corrections</a><a href="/privacy/">Privacy</a></span></div>
</div></footer>
{sticky_bar()}
{menu_html()}
<script src="/assets/site.js?v={ASSET_V}" defer></script>
{CFG.get("analytics_html", "")}
</body>
</html>"""

# ---------- components ----------
def breadcrumbs(items):
    el = [{"@type": "ListItem", "position": 1, "name": "Home", "item": ROOT + "/"}]
    for i, (n, p) in enumerate(items, start=2): el.append({"@type": "ListItem", "position": i, "name": n, "item": ROOT + p})
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": el}
SPEAKABLE = {"@type": "SpeakableSpecification", "cssSelector": ["[data-speak]"]}
def enrich_ld(ld, tags=None, audiences=None):
    """Richer structured data: free-access flag, language, speakable sections, vendor entities and audiences."""
    ld["isAccessibleForFree"] = True; ld["inLanguage"] = "en"; ld["speakable"] = SPEAKABLE
    vendors = [t for t in (tags or []) if t in art.VENDOR_TAGS]
    if vendors: ld["about"] = [{"@type": "Organization", "name": v, "sameAs": ROOT + f"/companies/{slugify(v)}/"} for v in vendors]
    if audiences: ld["audience"] = [{"@type": "Audience", "audienceType": AUD[a][1]} for a in audiences if a in AUD]
    return ld
def faq_html(faqs):
    if not faqs: return ""
    return '<section class="faq"><h2>Common questions</h2>' + "".join(f'<details><summary>{esc(q)}</summary><p>{md_inline(a)}</p></details>' for q, a in faqs) + "</section>"
def faq_ld(faqs):
    return {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": strip_md(a)}} for q, a in faqs]}
def beat_name(it):
    b = item_beat(it)
    return SEC[b][1] if b in SEC else next((t for t in it.get("tags", []) if t not in VENDOR_TAGS), "News")
def story_tile(it, date, href=None):
    href = href or it.get("article_url") or f"/brief/{date}/#{it['id']}"
    return (f'<a class="story tile" href="{href}"><img src="{it["img"]}" alt="" width="1200" height="675" loading="lazy">'
            f'<div class="b"><div class="kicker">{esc(beat_name(it))}</div><h3>{md_inline(it["title"])}</h3><p>{esc(clip(it["title_long"], 170))}</p><div class="m"><span>{short_date(date)}</span></div></div></a>')
def item_html(it, date, aud_filter=None, with_date=False):
    why = it.get("why", {})
    keys = [aud_filter] if aud_filter and aud_filter in why else [k for k in why if k in AUD]
    whys = "".join(f'<div data-aud="{k}"><span class="chip">{esc(AUD[k][1])}</span><span>{md_inline(why[k])}</span></div>' for k in keys)
    srcl = " · ".join(f'<a href="{esc(s["url"])}" rel="noopener">{esc(s["name"])}</a>' for s in it["sources"] if s.get("url"))
    dl = f'{short_date(date)}<span class="sep">·</span>' if with_date else ""
    tags = "".join(f'<a class="pill" href="/topics/{slugify(t)}/">{esc(t)}</a>' for t in it.get("tags", []))
    url = f"{ROOT}/brief/{date}/#{it['id']}"
    dev = '<span class="dev">Developing</span>' if it.get("developing") else ""
    stand = f'<p class="standfirst" data-speak>{md_inline(it["title_long"])}</p>' if it.get("title_long") and it["title_long"] != it["title"] else ""
    return (f'<article class="item" id="{esc(it["id"])}"><a href="{it.get("article_url") or ("/brief/" + date + "/#" + it["id"])}" tabindex="-1" aria-hidden="true"><img src="{it["img"]}" alt="" width="1200" height="675" loading="lazy"></a><div>'
            f'<div class="kicker" style="margin-bottom:8px">{dl}{esc(beat_name(it))}</div><h3 data-speak>{dev}{md_inline(it["title"])}</h3>{stand}<p class="sum" data-speak>{md_inline(it["summary"])}</p><div class="why">{whys}</div>'
            f'<div class="src">Source: {srcl}</div>{next_actions(it)}<div style="margin-top:14px;display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap;align-items:center"><div>{tags}</div><div class="share"><button type="button" data-share="{url}" data-title="{esc(strip_md(it["title"]))}">Share</button></div></div></div></article>')
def next_actions(it, explainers=None):
    out = []
    if it.get("article_url"): out.append(f'<a href="{it["article_url"]}"><b>Full story</b> →</a>')
    vend = [t for t in it.get("tags", []) if t in art.VENDOR_TAGS]
    if vend: out.append(f'<a href="/topics/{slugify(vend[0])}/"><b>Story so far:</b> {esc(vend[0])}</a>')
    elif it.get("tags"): out.append(f'<a href="/topics/{slugify(it["tags"][0])}/"><b>Thread:</b> {esc(it["tags"][0])}</a>')
    ex = next((EXPLAINER_FOR_TAG[t] for t in it.get("tags", []) if t in EXPLAINER_FOR_TAG), None)
    if ex and ex in EXPLAINER_TITLES: out.append(f'<a href="/learn/{ex}/"><b>Read next:</b> {esc(EXPLAINER_TITLES[ex])}</a>')
    return f'<div class="next">{"".join(out)}</div>' if out else ""
EXPLAINER_TITLES = {}
def lens_select():
    opts = '<option value="">Everyone</option>' + "".join(f'<option value="{k}">{esc(n)}</option>' for k, n, _, _ in AUDIENCES)
    return f'<label class="meta">Read as&nbsp;<select class="lens" aria-label="Choose your reading lens">{opts}</select></label>'

# ---------- pages ----------
TAG_TO_SECTION = {"security": "security", "health": "health", "markets": "markets", "funding": "markets", "IPO": "markets", "M&A": "markets",
                  "robotics": "robotics", "models": "models", "research": "models", "policy": "policy", "regulation": "policy", "geopolitics": "policy",
                  "business": "business", "adoption": "business", "tools": "tools", "pricing": "tools", "agents": "tools", "infrastructure": "business"}
def item_beat(it):
    """First tag that maps to a section decides the beat; vendor tags are skipped."""
    for t in it.get("tags", []):
        if t in TAG_TO_SECTION: return TAG_TO_SECTION[t]
    return ""
def brief_contents(b):
    """'In this brief' jump list: every item with its beat, so a reader can go straight to the stories for their job."""
    if len(b.get("items", [])) < 4: return ""
    rows = []
    for i, it in enumerate(b["items"], 1):
        beat = item_beat(it)
        chip = f'<a class="pill" href="/{beat}/">{esc(SEC[beat][1])}</a>' if beat in SEC else ""
        short = strip_md(it["title"])
        if len(short) > 110: short = short[:107].rsplit(" ", 1)[0] + "…"
        dev = ' <span class="dev">Developing</span>' if it.get("developing") else ""
        rows.append(f'<li><a href="#{esc(it["id"])}">{esc(short)}</a>{dev}{chip}</li>')
    beats = sorted({item_beat(it) for it in b["items"] if item_beat(it) in SEC}, key=lambda k: [s[0] for s in SECTIONS].index(k))
    counts = " · ".join(f'<a href="/{k}/">{esc(SEC[k][1])}</a> {sum(1 for it in b["items"] if item_beat(it) == k)}' for k in beats)
    return (f'<nav class="toc" aria-label="In this brief"><div class="kicker">In this brief</div>'
            f'<p class="meta" style="margin:0 0 8px">{counts}</p><ol>{"".join(rows)}</ol></nav>')
def brief_page(b, prev_b=None, next_b=None):
    date = b["date"]; title = b.get("headline") or f"AI news for {short_date(date)}"; path = f"/brief/{date}/"
    items = "".join(item_html(it, date) for it in b["items"])
    one = f'<div class="one" style="margin:18px 0 26px"><div class="kicker">The one thing to know</div><p data-speak>{md_inline(b["one_thing"])}</p></div>' if b.get("one_thing") else ""
    navl = (f'<a href="/brief/{prev_b["date"]}/">&larr; {short_date(prev_b["date"])}</a>' if prev_b else "") + (f' &nbsp;·&nbsp; <a href="/brief/{next_b["date"]}/">{short_date(next_b["date"])} &rarr;</a>' if next_b else "")
    one += brief_contents(b)
    og = f"{ROOT}/img/briefs/{date}.jpg"
    body = (f'<div class="hero"><div class="kicker">Daily brief</div><h1 data-speak>{esc(title)}</h1>'
            f'<div class="dateline">{fmt_date(date)} · {len(b["items"])} stories · {read_time(b["words"])} min read</div>'
            f'<p class="lede" style="margin-top:10px" data-speak>{md_inline(b.get("intro", ""))}</p>'
            f'<div class="toolbar">{lens_select()}<button class="btn ghost" id="listenBtn" type="button">{ICON["play"]} Listen</button><a class="btn ghost" href="{path}email/" title="A self-contained version of this brief for pasting into email">Email version</a><div class="share"><button type="button" data-share="{ROOT}{path}" data-title="{esc(title)}">Share</button></div></div></div>'
            f'{one}<section><h2 class="vh">Stories in this brief</h2>{items}</section><div class="trust">{len(b["items"])} stories · {len({s["url"] for it in b["items"] for s in it["sources"]})} sources linked · summaries written in our own words and checked against the linked reporting · <a href="/about/#corrections">corrections policy</a></div><p class="meta" style="margin-top:18px">{navl}</p>{newsletter_box()}')
    desc = (b.get("intro", "")[:155]) or f"The {len(b['items'])} AI stories that mattered on {short_date(date)}."
    ld = {"@context": "https://schema.org", "@type": "NewsArticle", "headline": title, "datePublished": date + "T11:00:00Z", "dateModified": (b.get("updated", date)) + "T11:00:00Z",
          "author": {"@type": "Organization", "name": BRAND, "url": ROOT + "/about/"}, "publisher": {"@type": "Organization", "name": BRAND, "logo": {"@type": "ImageObject", "url": ROOT + "/icon-512.png", "width": 512, "height": 512}},
          "mainEntityOfPage": ROOT + path, "image": [og], "description": desc, "wordCount": b["words"],
          "citation": [s["url"] for it in b["items"] for s in it["sources"] if s.get("url")]}
    return layout(title=f"{title} | AI Briefing", desc=desc, path=path, body=body, section="brief", jsonld=[ld, breadcrumbs([("Brief", "/brief/"), (short_date(date), path)])], og_type="article", og_image=og, published=date, modified=b.get("updated", date))

def brief_email_page(b):
    """Email-optimised edition: one self-contained, table-based HTML document with inline CSS, no site chrome,
    no scripts, absolute links. Meant to be pasted into any newsletter tool; noindex, canonical to the web brief."""
    date = b["date"]; title = b.get("headline") or f"AI news for {short_date(date)}"; path = f"/brief/{date}/email/"; web = f"{ROOT}/brief/{date}/"
    def p(txt, size=16, color="#141311", extra=""):
        return f'<p style="margin:0 0 12px;font-size:{size}px;line-height:1.5;color:{color};{extra}">{txt}</p>'
    rows = []
    for n, it in enumerate(b["items"], 1):
        link = (ROOT + it["article_url"]) if it.get("article_url") else f"{web}#{it['id']}"
        whys = "".join(f'<tr><td style="padding:4px 0;font-size:14px;line-height:1.45;color:#4a463f"><b style="color:#1f4bff">{esc(AUD[k][1])}:</b> {esc(strip_md(v))}</td></tr>' for k, v in it.get("why", {}).items() if k in AUD)
        srcs = " · ".join(f'<a href="{esc(x["url"])}" style="color:#857f74">{esc(x["name"])}</a>' for x in it["sources"] if x.get("url"))
        rows.append(f'<tr><td style="padding:18px 0;border-top:1px solid #e2dcd1">'
                    f'<p style="margin:0 0 8px;font-size:12px;letter-spacing:.08em;text-transform:uppercase;color:#857f74">{n} of {len(b["items"])}{" · developing" if it.get("developing") else ""}</p>'
                    f'<h2 style="margin:0 0 8px;font-size:20px;line-height:1.3;color:#141311"><a href="{esc(link)}" style="color:#141311;text-decoration:none">{esc(strip_md(it["title"]))}</a></h2>'
                    f'{p(esc(strip_md(it["summary"])), 15, "#4a463f")}<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">{whys}</table>'
                    f'<p style="margin:10px 0 0;font-size:13px;color:#857f74">Source: {srcs} · <a href="{esc(link)}" style="color:#1f4bff">Full story</a></p></td></tr>')
    one = f'<tr><td style="padding:14px 16px;background:#e8edff;border-radius:10px"><p style="margin:0 0 4px;font-size:12px;letter-spacing:.08em;text-transform:uppercase;color:#1f4bff">The one thing to know</p>{p(esc(strip_md(b["one_thing"])), 16, "#141311", "margin:0")}</td></tr>' if b.get("one_thing") else ""
    pre = esc(strip_md(b.get("intro", "")))[:180]
    html_ = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,follow"><link rel="canonical" href="{web}">
<title>{esc(title)} — {BRAND} email edition, {short_date(date)}</title></head>
<body style="margin:0;padding:0;background:#f1ede6;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif">
<div style="display:none;max-height:0;overflow:hidden">{pre}</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="background:#f1ede6"><tr><td align="center" style="padding:24px 12px">
<table role="presentation" width="600" cellpadding="0" cellspacing="0" border="0" style="max-width:600px;width:100%;background:#faf8f4;border-radius:14px;padding:28px 24px">
<tr><td><p style="margin:0 0 6px;font-size:13px;letter-spacing:.1em;text-transform:uppercase;color:#1f4bff"><a href="{ROOT}/" style="color:#1f4bff;text-decoration:none">{BRAND}</a> · Daily brief</p>
<h1 style="margin:0 0 6px;font-size:26px;line-height:1.2;color:#141311">{esc(title)}</h1>
<p style="margin:0 0 16px;font-size:13px;color:#857f74">{fmt_date(date)} · {len(b["items"])} stories · {read_time(b["words"])} min read · <a href="{web}" style="color:#1f4bff">Read on the web</a></p>
{p(esc(strip_md(b.get("intro", ""))), 16, "#4a463f")}</td></tr>
{one}
{"".join(rows)}
<tr><td style="padding-top:18px;border-top:1px solid #e2dcd1"><p style="margin:0;font-size:12px;line-height:1.5;color:#857f74">{BRAND} · summaries written in our own words and checked against the linked reporting · <a href="{ROOT}/newsletter/" style="color:#857f74">Subscribe</a> · <a href="{ROOT}/brief/" style="color:#857f74">Archive</a> · corrections: corrections@aibriefing.io</p></td></tr>
</table></td></tr></table></body></html>"""
    return html_

def week_key(date):
    y, w, _ = datetime.date.fromisoformat(date).isocalendar(); return f"{y}-W{w:02d}"
def week_pages(briefs, articles):
    weeks = {}
    for b in briefs: weeks.setdefault(week_key(b["date"]), {"briefs": [], "articles": []})["briefs"].append(b)
    for a in articles:
        k = week_key(a["published"])
        if k in weeks: weeks[k]["articles"].append(a)
    pages = {}; index_rows = ""
    for wk in sorted(weeks, reverse=True):
        w = weeks[wk]; days = sorted(w["briefs"], key=lambda b: b["date"]); first, last = days[0]["date"], days[-1]["date"]
        mon = datetime.date.fromisoformat(first) - datetime.timedelta(days=datetime.date.fromisoformat(first).weekday()); sun = mon + datetime.timedelta(days=6)
        span = f"{mon.strftime('%b %-d')} – {sun.strftime('%b %-d, %Y')}"
        nitems = sum(len(b["items"]) for b in days); path = f"/week/{wk}/"
        dayblocks = ""
        for b in reversed(days):
            tiles = "".join(story_tile(it, b["date"], href=it.get("article_url") or f"/brief/{b['date']}/#{it['id']}") for it in b["items"])
            dayblocks += (f'<div class="band"><div class="hd"><h2>{fmt_date(b["date"])}</h2><a href="/brief/{b["date"]}/">Full brief →</a></div>'
                          f'<p class="lede" style="margin:0 0 10px"><a href="/brief/{b["date"]}/" style="color:inherit">{esc(b.get("headline", ""))}</a></p><div class="grid g3">{tiles}</div></div>')
        secs = ""
        for k, name, blurb, _ in SECTIONS:
            arts = [a for a in w["articles"] if a["section"] == k]
            if arts: secs += f'<h3 style="margin:14px 0 6px"><a href="/{k}/">{esc(name)}</a></h3><div class="grid g3">{"".join(article_card(a) for a in arts)}</div>'
        artband = f'<div class="band"><div class="hd"><h2>Dedicated coverage this week</h2><span class="meta">{len(w["articles"])} articles</span></div>{secs}</div>' if w["articles"] else ""
        rel = [r for r in TRACKERS.get("models", {}).get("rows", []) if first <= str(r.get("released", "")) <= last]
        relband = (f'<div class="band"><div class="hd"><h2>Model releases this week</h2><a href="/trackers/models/">Release tracker →</a></div><div class="tl">' + "".join(f'<div class="ev"><div class="d">{esc(r["released"])} · {esc(r["vendor"])}</div><strong>{esc(r["model"])}</strong>{(" — " + esc(r["note"])) if r.get("note") else ""}</div>' for r in rel) + '</div></div>') if rel else ""
        heads = "".join(f'<li><a href="/brief/{b["date"]}/"><strong>{short_date(b["date"])}:</strong> {esc(b.get("headline", ""))}</a></li>' for b in reversed(days))
        body = (f'<div class="hero"><div class="kicker">Weekly roundup · {esc(wk)}</div><h1>The week in AI, {esc(span)}</h1>'
                f'<p class="lede">{len(days)} daily briefs, {nitems} stories and {len(w["articles"])} dedicated articles, with every source linked. Start with the day you missed.</p><ul style="margin:10px 0 0 18px">{heads}</ul></div>'
                f'{artband}{relband}{dayblocks}{newsletter_box()}')
        ld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": f"The week in AI, {span}", "url": ROOT + path, "description": f"Every AI story we covered in the week of {span}, grouped by day and section.",
              "hasPart": [{"@type": "NewsArticle", "headline": b.get("headline", ""), "url": f"{ROOT}/brief/{b['date']}/", "datePublished": b["date"]} for b in days], "isPartOf": {"@type": "WebSite", "url": ROOT + "/", "name": BRAND}}
        pages[path] = layout(title=f"The week in AI, {span} — weekly roundup | AI Briefing", desc=f"Weekly AI news roundup for {span}: {nitems} stories from {len(days)} daily briefs plus {len(w['articles'])} dedicated articles, every source linked.", path=path, body=body, section="brief", jsonld=[ld, breadcrumbs([("Brief", "/brief/"), ("Weeks", "/week/"), (wk, path)])], og_image=f"{ROOT}/img/briefs/{last}.jpg", published=first, modified=last)
        index_rows += f'<a class="card tile" href="{path}"><div class="kicker">{esc(wk)}</div><h3>{esc(span)}</h3><p class="meta">{len(days)} briefs · {nitems} stories · {len(w["articles"])} articles</p><p>{esc(days[-1].get("headline", ""))}</p></a>'
    pages["/week/"] = layout(title="Weekly AI news roundups | AI Briefing", desc="One page per week: every daily brief, story and dedicated article, grouped by day and section.", path="/week/", body=f'<div class="hero"><div class="kicker">Archive</div><h1>The week in AI</h1><p class="lede">Missed a few days? Each roundup collects the week&#39;s briefs, stories and dedicated articles on one page; the <a href="/brief/">brief archive</a> also has one page per month.</p></div><div class="grid g2">{index_rows}</div>{newsletter_box()}', section="brief", jsonld=breadcrumbs([("Brief", "/brief/"), ("Weeks", "/week/")]))
    return pages

def month_key(date): return date[:7]
def month_pages(briefs, articles):
    """Monthly archive at /brief/YYYY-MM/: every brief headline, dedicated articles by section, model releases and the month's dates."""
    months = {}
    for b in briefs: months.setdefault(month_key(b["date"]), {"briefs": [], "articles": []})["briefs"].append(b)
    for a in articles:
        k = month_key(a["published"])
        if k in months: months[k]["articles"].append(a)
    pages = {}
    for mk in sorted(months, reverse=True):
        m = months[mk]; days = sorted(m["briefs"], key=lambda b: b["date"]); first, last = days[0]["date"], days[-1]["date"]
        label = datetime.date.fromisoformat(first).strftime("%B %Y"); path = f"/brief/{mk}/"
        nitems = sum(len(b["items"]) for b in days)
        heads = "".join(f'<li><a href="/brief/{b["date"]}/"><strong>{short_date(b["date"])}:</strong> {esc(b.get("headline", ""))}</a></li>' for b in reversed(days))
        counts = " · ".join(f'<a href="/{k}/">{esc(name)} {len([a for a in m["articles"] if a["section"] == k])}</a>' for k, name, _, _ in SECTIONS if any(a["section"] == k for a in m["articles"]))
        secs = ""
        for k, name, blurb, _ in SECTIONS:
            arts = sorted([a for a in m["articles"] if a["section"] == k], key=lambda a: a["published"], reverse=True)
            if arts:
                lis = "".join(f'<li><a href="{a["url"]}">{esc(a["title"])}</a> <span class="meta">{short_date(a["published"])}</span></li>' for a in arts)
                secs += f'<h3 style="margin:14px 0 6px"><a href="/{k}/">{esc(name)}</a> <span class="meta">({len(arts)})</span></h3><ul style="margin:0 0 0 18px">{lis}</ul>'
        artband = f'<div class="band"><div class="hd"><h2>Dedicated coverage in {esc(label)}</h2><span class="meta">{len(m["articles"])} articles · {counts}</span></div>{secs}</div>' if m["articles"] else ""
        rel = [r for r in TRACKERS.get("models", {}).get("rows", []) if str(r.get("released", "")).startswith(mk)]
        relband = (f'<div class="band"><div class="hd"><h2>Model releases in {esc(label)}</h2><a href="/trackers/models/">Release tracker →</a></div><div class="tl">' + "".join(f'<div class="ev"><div class="d">{esc(r["released"])} · {esc(r["vendor"])}</div><strong>{esc(r["model"])}</strong> <span class="pill">{esc(r["kind"])}</span></div>' for r in rel) + '</div></div>') if rel else ""
        weeks = sorted({week_key(b["date"]) for b in days}, reverse=True)
        wk = " · ".join(f'<a href="/week/{w}/">{esc(w)}</a>' for w in weeks)
        body = (f'<div class="hero"><div class="kicker">Monthly archive</div><h1>AI news in {esc(label)}</h1>'
                f'<p class="lede">{len(days)} daily briefs, {nitems} stories and {len(m["articles"])} dedicated articles, every source linked. Weekly roundups: {wk}.</p><ul style="margin:10px 0 0 18px">{heads}</ul></div>'
                f'{artband}{relband}{newsletter_box()}')
        ld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": f"AI news in {label}", "url": ROOT + path, "description": f"Every AI story we covered in {label}: {nitems} stories from {len(days)} daily briefs and {len(m['articles'])} dedicated articles.",
              "hasPart": [{"@type": "NewsArticle", "headline": b.get("headline", ""), "url": f"{ROOT}/brief/{b['date']}/", "datePublished": b["date"]} for b in days], "isPartOf": {"@type": "WebSite", "url": ROOT + "/", "name": BRAND}}
        pages[path] = layout(title=f"AI news in {label} — monthly archive | AI Briefing", desc=f"Monthly AI news archive for {label}: {nitems} stories from {len(days)} daily briefs plus {len(m['articles'])} dedicated articles by section, with model releases.", path=path, body=body, section="brief", jsonld=[ld, breadcrumbs([("Brief", "/brief/"), (label, path)])], og_image=f"{ROOT}/img/briefs/{last}.jpg", published=first, modified=last)
    return pages

def latest_alias(b, email=False):
    """Stable /brief/latest/ (and /brief/latest/email/) alias: .htaccess 302-redirects to today's dated URL; this page is the static fallback
    (meta refresh + canonical to the dated page, noindex) so bookmarks, newsletter tools and agents can fetch 'today' without knowing the date."""
    target = f"/brief/{b['date']}/" + ("email/" if email else "")
    title = (b.get("headline") or short_date(b["date"])) + (" (email version)" if email else "")
    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{esc(title)} — AI Briefing</title><meta name="robots" content="noindex,follow">'
            f'<link rel="canonical" href="{ROOT}{target}"><meta http-equiv="refresh" content="0; url={target}"><meta name="viewport" content="width=device-width,initial-scale=1"></head>'
            f'<body style="font-family:system-ui,sans-serif;padding:24px"><p>Today\'s brief is <a href="{target}">{esc(title)}</a> ({fmt_date(b["date"])}). Redirecting…</p></body></html>')

def brief_index(briefs):
    rows = "".join(f'<a class="story tile" href="/brief/{b["date"]}/"><img src="/img/briefs/{b["date"]}.jpg" alt="" width="1200" height="630" loading="lazy"><div class="b"><h3>{esc(b.get("headline") or short_date(b["date"]))}</h3><p>{esc(strip_md(b.get("intro", ""))[:140])}…</p><div class="m">{fmt_date(b["date"])} · {len(b["items"])} stories</div></div></a>' for b in briefs)
    months = sorted({month_key(b["date"]) for b in briefs}, reverse=True)
    mlinks = " · ".join(f'<a href="/brief/{mk}/">{datetime.date.fromisoformat(mk + "-01").strftime("%B %Y")}</a>' for mk in months)
    body = f'<div class="hero"><div class="kicker">Archive</div><h1>Every daily brief</h1><p class="lede">One page per day, <a href="/week/">one page per week</a>, or one page per month: {mlinks}. Bookmark <a href="/brief/latest/">/brief/latest/</a> (or <a href="/brief/latest/email/">/brief/latest/email/</a>) for whichever edition is current. Each story is summarised in our own words with a why-it-matters line for your role, and links to the original reporting.</p></div><h2 class="vh">All daily briefs</h2><div class="grid g3">{rows}</div>{newsletter_box()}'
    return layout(title="Daily AI brief archive — AI Briefing", desc="Every daily AI news brief, one page per day, with role-specific why-it-matters lines and links to original sources.", path="/brief/", body=body, section="brief", jsonld=breadcrumbs([("Brief", "/brief/")]))

def hub_page(key, briefs, explainers):
    k, name, who, blurb = AUD[key]
    path = f"/for/{key}/"
    recent = [(b["date"], it) for b in briefs[:10] for it in b["items"] if key in it.get("why", {})][:18]
    items = "".join(item_html(it, d, aud_filter=key, with_date=True) for d, it in recent)
    ex = [e for e in explainers if key in e.get("audiences", [])][:6]
    exh = "".join(f'<a class="story tile" href="/learn/{e["slug"]}/"><img src="{e["img"]}" alt="" width="1200" height="675" loading="lazy"><div class="b"><h3>{esc(e["title"])}</h3><p>{esc(e["summary"][:120])}…</p></div></a>' for e in ex)
    others = " ".join(f'<a class="pill" href="/for/{a[0]}/">{esc(a[1])}</a>' for a in AUDIENCES if a[0] != key)
    arts = [a for a in ARTICLES if key in (a.get("why") or {})][:6]
    arth = "".join(f'<div class="story tile" style="display:block"><a href="{a["url"]}" style="text-decoration:none"><img src="{a["img"]}" alt="" width="1200" height="675" loading="lazy"><div class="b"><div class="kicker">{esc(SEC[a["section"]][1])} · {short_date(a["published"])}</div><h3>{esc(a["title"][:140])}{"…" if len(a["title"]) > 140 else ""}</h3></div></a><p class="aud-why" style="margin:0 1rem 1rem;font-size:.95em"><strong>For {esc(who.lower())}:</strong> {esc(a["why"][key])}</p></div>' for a in arts)
    artband = f'<div class="band"><div class="hd"><h2>Full stories, with the line for {esc(who.lower())}</h2><a href="/brief/">All briefs →</a></div><div class="grid g3">{arth}</div></div>' if arts else ""
    body = (f'<div class="lead"><div><div class="kicker">AI briefing for</div><h1>{esc(name)}</h1><p class="lede">{esc(blurb)} Updated every morning. <a href="{path}feed.xml" rel="alternate" type="application/rss+xml">Follow this lens by RSS →</a></p><div>{others}</div></div><img src="/img/for/{key}.webp" alt="" width="1200" height="675"></div>'
            f'<div class="band"><div class="hd"><h2>This week, for {esc(who.lower())}</h2><a href="/brief/">All briefs →</a></div><section>{items or "<p>First edition publishes tomorrow morning.</p>"}</section></div>'
            f'{artband}'
            f'<div class="band"><div class="hd"><h2>Start here</h2><a href="/learn/">All explainers →</a></div><div class="grid g3">{exh}</div></div>{newsletter_box()}')
    path = f"/for/{key}/"
    ld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": f"AI news for {name}", "url": ROOT + path, "description": blurb, "isPartOf": {"@type": "WebSite", "url": ROOT + "/", "name": BRAND}}
    if arts: ld["hasPart"] = [{"@type": "NewsArticle", "headline": a["title"], "url": ROOT + a["url"], "datePublished": a["published"]} for a in arts]
    return layout(title=f"AI news for {name} — daily, in plain language | AI Briefing", desc=f"Daily AI news for {who.lower()}: {blurb} Updated every morning with sources.", path=path, body=body, section="for", jsonld=[ld, breadcrumbs([("For you", "/for/"), (name, path)])], og_image=f"{ROOT}/img/for/{key}.webp")

def audience_feed(key, briefs, articles):
    """RSS feed for one audience lens: dedicated articles and brief items whose why-it-matters block addresses that audience, newest first (20 entries), each led by that audience's line."""
    k, name, who, blurb = AUD[key]
    entries = [(a["published"], "a", a) for a in articles if key in (a.get("why") or {})]
    entries += [(b["date"], "i", it) for b in briefs for it in b["items"] if key in it.get("why", {})]
    entries.sort(key=lambda e: (e[0], e[1]), reverse=True)
    xml = ""
    for d, kind, x in entries[:20]:
        pub = datetime.datetime.fromisoformat(d + "T12:00:00+00:00").strftime("%a, %d %b %Y %H:%M:%S +0000")
        why = x["why"][key]
        if kind == "a":
            link = ROOT + x["url"]; title = x["title"]; desc = why
            content = f'<p><strong>For {esc(who.lower())}:</strong> {esc(why)}</p><p><em>{esc(x["dek"])}</em></p>{md_block(x["body"])}<p><a href="{link}">Read on aibriefing.io</a></p>'
        else:
            link = f'{ROOT}/brief/{d}/#{x["id"]}'; title = strip_md(x["title"]); desc = why
            srcl = " · ".join(f'<a href="{esc(s["url"])}">{esc(s["name"])}</a>' for s in x["sources"] if s.get("url"))
            content = f'<p><strong>For {esc(who.lower())}:</strong> {esc(why)}</p><p>{md_inline(x["summary"])}</p><p><small>Source: {srcl}</small></p><p><a href="{link}">Read in the brief for {short_date(d)}</a></p>'
        xml += f'<item><title>{esc(title)}</title><link>{link}</link><guid isPermaLink="true">{link}</guid><pubDate>{pub}</pubDate><description>{esc(desc)}</description><content:encoded><![CDATA[{content}]]></content:encoded></item>'
    path = f"/for/{key}/"
    return f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/" xmlns:atom="http://www.w3.org/2005/Atom"><channel><title>{BRAND} · for {esc(who.lower())}</title><link>{ROOT}{path}</link><description>{esc(blurb)} Every story with the line written for {esc(who.lower())}.</description><language>en</language><atom:link href="{ROOT}{path}feed.xml" rel="self" type="application/rss+xml"/>{xml}</channel></rss>'

def for_index():
    tiles = "".join(f'<a class="story tile" href="/for/{k}/"><img src="/img/for/{k}.webp" alt="" width="1200" height="675" loading="lazy"><div class="b"><div class="kicker">{esc(who)}</div><h3>{esc(name)}</h3><p>{esc(blurb)}</p></div></a>' for k, name, who, blurb in AUDIENCES)
    body = f'<div class="hero"><div class="kicker">Pick your lens</div><h1>The same news, explained for your job</h1><p class="lede">Every story in the daily brief carries a one-line "why it matters" written for each of these readers. Choose yours; the site remembers.</p></div><div class="grid g3">{tiles}</div>{newsletter_box()}'
    return layout(title="AI news explained for your role | AI Briefing", desc="Choose your lens: daily AI news explained for executives, finance professionals, security teams, ML engineers, developers and beginners.", path="/for/", body=body, section="for", jsonld=breadcrumbs([("For you", "/for/")]))

def conf_badge(c): return '<span class="conf-primary">● primary source</span>' if c == "primary" else '<span class="conf-secondary">● secondary, pending re-check</span>'

def pricing_chart(rows):
    rows = [r for r in rows if r.get("output") and "/" not in r["model"]][:14]
    rows = sorted(rows, key=lambda r: -r["output"])
    W, rh, lw = 900, 26, 250; H = 40 + rh * len(rows) + 30; mx = max(r["output"] for r in rows)
    svg = [f'<svg class="chart" viewBox="0 0 {W} {H}" role="img" aria-label="Output price per million tokens by model">']
    svg.append(f'<text x="{lw}" y="18" font-size="12" fill="#857f74">Price per 1M tokens · dark bar = output, light bar = input</text>')
    for i, r in enumerate(rows):
        y = 34 + i * rh; wo = (W - lw - 110) * r["output"] / mx; wi = (W - lw - 110) * r["input"] / mx
        svg.append(f'<text x="{lw - 10}" y="{y + 14}" text-anchor="end" font-size="12" fill="currentColor">{esc(r["model"][:30])}</text>')
        svg.append(f'<rect x="{lw}" y="{y + 2}" width="{wo:.1f}" height="10" rx="3" fill="#1f4bff" opacity=".9"/><rect x="{lw}" y="{y + 13}" width="{wi:.1f}" height="6" rx="3" fill="#1f4bff" opacity=".35"/>')
        svg.append(f'<text x="{lw + wo + 6:.1f}" y="{y + 12}" font-size="11" fill="#857f74">{money(r["output"])} / {money(r["input"])}</text>')
    svg.append("</svg>"); return "".join(svg)

def price_calendar(t, today=None):
    """Upcoming scheduled price changes and recent observed ones, rendered from the tracker's `changes` list (no data duplication)."""
    ch = t.get("changes") or []
    if not ch: return ""
    today = today or TODAY
    up = sorted([c for c in ch if c.get("kind") == "scheduled" and c.get("date", "") >= today], key=lambda c: c["date"])[:8]
    cutoff = (datetime.date.fromisoformat(today) - datetime.timedelta(days=45)).isoformat()
    seen = sorted([c for c in ch if c.get("kind") == "observed" and c.get("date", "") >= cutoff], key=lambda c: c["date"], reverse=True)[:6]
    def row(c):
        d = datetime.date.fromisoformat(c["date"]); days = (d - datetime.date.fromisoformat(today)).days
        when = "today" if days == 0 else (f"in {days} day{'s' if days != 1 else ''}" if days > 0 else f"{-days} day{'s' if days != -1 else ''} ago")
        return (f'<tr><td><strong>{esc(short_date(c["date"]))}</strong><br><span class="meta">{esc(when)}</span></td>'
                f'<td><strong>{esc(c["model"])}</strong><br><span class="meta">{esc(c["vendor"])}{(" · " + esc(c["note"])) if c.get("note") else ""}</span></td>'
                f'<td class="num">{esc(c.get("from", "—"))}</td><td class="num">{esc(c.get("to", "—"))}</td>'
                f'<td class="meta"><a href="{esc(c["source"])}" rel="noopener">source</a></td></tr>')
    def table(cap, items):
        if not items: return ""
        return (f'<div class="tscroll"><table><caption class="meta" style="text-align:left;padding:4px 0">{esc(cap)}</caption><thead><tr><th>Date</th><th>Model</th><th>From</th><th>To</th><th><span class="vh">Change</span></th></tr></thead>'
                f'<tbody>{"".join(row(c) for c in items)}</tbody></table></div>')
    return ('<h2 id="calendar">Price calendar</h2><p class="meta">Published end dates for launch pricing and promotions, plus price changes we have observed on vendor pages. Build the scheduled ones into any cost forecast.</p>'
            + table("Scheduled changes (per vendor pages)", up) + table("Observed in the last 45 days", seen))

def tracker_pricing(t):
    rows = "".join(f'<tr id="{slugify(r["vendor"] + " " + r["model"])}"><td><strong>{esc(r["model"])}</strong><br><span class="meta">{esc(r["vendor"])}{(" · " + esc(r["note"])) if r.get("note") else ""}</span></td><td class="num">{money(r["input"])}</td><td class="num">{money(r["output"])}</td><td class="num">{money(r.get("cached"))}</td><td class="num">{esc(r.get("context", "—"))}</td><td class="meta"><a href="{esc(r["source"])}" rel="noopener">{esc(r.get("verified", ""))}</a><br>{conf_badge(r.get("confidence", "secondary"))}</td></tr>' for r in t["rows"])
    table = f'<div class="tscroll"><table><thead><tr><th>Model</th><th>Input / 1M</th><th>Output / 1M</th><th>Cached input</th><th>Context</th><th>Verified</th></tr></thead><tbody>{rows}</tbody></table></div>'
    top = max(t["rows"], key=lambda r: r["output"]); cheapest = min((r for r in t["rows"] if r["output"] >= 10), key=lambda r: r["output"], default=top)
    stats = (f'<div class="grid g3" style="margin:6px 0 10px"><div class="card"><div class="statbig">{money(top["output"])}</div><p>Highest output price per 1M ({esc(top["model"])})</p></div>'
             f'<div class="card"><div class="statbig">{money(cheapest["output"])}</div><p>Cheapest frontier-class output ({esc(cheapest["model"])})</p></div>'
             f'<div class="card"><div class="statbig">{len(t["rows"])}</div><p>Models tracked · {sum(1 for r in t["rows"] if r.get("confidence") == "primary")} read from vendor pages</p></div></div>')
    body = (f'<div class="hero"><div class="kicker">Tracker</div><h1>{esc(t["title"])}</h1><p class="lede">{esc(t["intro"])}</p><p class="meta">Last checked {esc(t["updated"])}. USD per million tokens, standard tier, as published by each vendor. <a href="/trackers/api-pricing.json">Download JSON</a>.</p></div>'
            f'{stats}{pricing_chart(t["rows"])}{table}{price_calendar(t)}<h2>How to read this</h2>{md_block(t.get("notes", ""))}{faq_html(t.get("faqs", []))}{newsletter_box()}')
    path = "/trackers/api-pricing/"
    ld = [{"@context": "https://schema.org", "@type": "Dataset", "name": t["title"], "description": t["intro"], "url": ROOT + path, "dateModified": t["updated"], "creator": {"@type": "Organization", "name": BRAND}, "license": "https://creativecommons.org/licenses/by/4.0/", "isAccessibleForFree": True, "distribution": [{"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": ROOT + "/trackers/api-pricing.json"}], "variableMeasured": ["input price per million tokens", "output price per million tokens", "cached input price", "context window"]}, breadcrumbs([("Trackers", "/trackers/"), (t["title"], path)])]
    if t.get("faqs"): ld.append(faq_ld(t["faqs"]))
    return layout(title=f'{t["title"]} ({datetime.date.fromisoformat(t["updated"]).strftime("%B %Y")}) | AI Briefing', desc=t["intro"][:155], path=path, body=body, section="trackers", jsonld=ld, modified=t["updated"])

def tracker_models(t):
    tl = "".join(f'<div class="ev" id="{slugify(r["vendor"] + " " + r["model"])}"><div class="d">{esc(r["released"])} · {esc(r["vendor"])}</div><strong>{esc(r["model"])}</strong> <span class="pill">{esc(r["kind"])}</span><div class="meta">{md_inline(r.get("note", ""))} <a href="{esc(r["source"])}" rel="noopener">source</a></div></div>' for r in t["rows"])
    body = f'<div class="hero"><div class="kicker">Tracker</div><h1>{esc(t["title"])}</h1><p class="lede">{esc(t["intro"])}</p><p class="meta">Last updated {esc(t["updated"])}. Newest first; each entry links to the vendor page. <a href="/trackers/models.json">Download JSON</a>.</p></div><div class="tl">{tl}</div>{md_block(t.get("notes", ""))}{faq_html(t.get("faqs", []))}{newsletter_box()}'
    path = "/trackers/models/"
    ld = [{"@context": "https://schema.org", "@type": "Dataset", "name": t["title"], "description": t["intro"], "url": ROOT + path, "dateModified": t["updated"], "creator": {"@type": "Organization", "name": BRAND}, "isAccessibleForFree": True, "distribution": [{"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": ROOT + "/trackers/models.json"}]}, breadcrumbs([("Trackers", "/trackers/"), (t["title"], path)])]
    if t.get("faqs"): ld.append(faq_ld(t["faqs"]))
    return layout(title=f'{t["title"]} ({datetime.date.fromisoformat(t["updated"]).strftime("%B %Y")}) | AI Briefing', desc=t["intro"][:155], path=path, body=body, section="trackers", jsonld=ld, modified=t["updated"])

def big_money(m):
    """Render a USD-millions figure as $12M / $1.4B; None → em dash."""
    if m is None: return "—"
    return ("$%gB" % round(m / 1000, 2)) if m >= 1000 else ("$%gM" % m)
def tracker_funding(t):
    """Funding rounds tracker: a table of every priced round we reported, with stat cards, Dataset structured data and per-row anchors."""
    def row(r):
        beat = r.get("beat", ""); chip = f'<a class="chip" href="/{beat}/">{esc(SEC[beat][1])}</a>' if beat in SEC else ""
        src = r.get("source", ""); srcl = f'<a href="{esc(src)}" rel="noopener">source</a>' if src else ""
        return (f'<tr id="{slugify(r["date"] + " " + r["company"])}"><td><strong>{esc(short_date(r["date"]))}</strong></td>'
                f'<td><a href="{esc(r["url"])}"><strong>{esc(r["company"])}</strong></a><br><span class="meta">{esc(r.get("round", ""))}{(" · led by " + esc(r["lead"])) if r.get("lead") and not r["lead"].startswith("n/a") else ""}</span></td>'
                f'<td class="num">{big_money(r.get("amount_m"))}</td><td class="num">{big_money(r.get("valuation_m"))}</td>'
                f'<td class="meta">{chip} {esc(r.get("note", ""))} {srcl}</td></tr>')
    rows = "".join(row(r) for r in t["rows"])
    table = f'<div class="tscroll"><table><thead><tr><th>Date</th><th>Company</th><th>Raised</th><th>Valuation</th><th>Beat · note</th></tr></thead><tbody>{rows}</tbody></table></div>'
    total = sum(r["amount_m"] for r in t["rows"] if r.get("amount_m")); top = max((r for r in t["rows"] if r.get("valuation_m")), key=lambda r: r["valuation_m"], default=None)
    stats = (f'<div class="grid g3" style="margin:6px 0 10px"><div class="card"><div class="statbig">{big_money(total)}</div><p>Disclosed capital raised across tracked rounds</p></div>'
             + (f'<div class="card"><div class="statbig">{big_money(top["valuation_m"])}</div><p>Highest valuation ({esc(top["company"])})</p></div>' if top else "")
             + f'<div class="card"><div class="statbig">{len(t["rows"])}</div><p>Rounds tracked · {sum(1 for r in t["rows"] if r.get("amount_m") is None)} with undisclosed size</p></div></div>')
    body = (f'<div class="hero"><div class="kicker">Tracker</div><h1>{esc(t["title"])}</h1><p class="lede">{esc(t["intro"])}</p><p class="meta">Last updated {esc(t["updated"])}. Newest first; each row links to our story. <a href="/trackers/funding.json">Download JSON</a>.</p></div>'
            f'{stats}{table}<h2>How to read this</h2>{md_block(t.get("notes", ""))}{faq_html(t.get("faqs", []))}{newsletter_box()}')
    path = "/trackers/funding/"
    ld = [{"@context": "https://schema.org", "@type": "Dataset", "name": t["title"], "description": t["intro"], "url": ROOT + path, "dateModified": t["updated"], "creator": {"@type": "Organization", "name": BRAND}, "license": "https://creativecommons.org/licenses/by/4.0/", "isAccessibleForFree": True, "distribution": [{"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": ROOT + "/trackers/funding.json"}], "variableMeasured": ["amount raised (USD millions)", "post-money valuation (USD millions)", "round", "lead investor"]}, breadcrumbs([("Trackers", "/trackers/"), (t["title"], path)])]
    if t.get("faqs"): ld.append(faq_ld(t["faqs"]))
    return layout(title=f'{t["title"]} ({datetime.date.fromisoformat(t["updated"]).strftime("%B %Y")}) | AI Briefing', desc=t["intro"][:155], path=path, body=body, section="trackers", jsonld=ld, modified=t["updated"])

def upcoming_events(today=None, limit=None, days=None):
    """Merge editorial dated events (data/calendar.json) with scheduled price changes from the pricing tracker, future-dated, soonest first."""
    today = today or TODAY
    ev = [dict(e) for e in CALENDAR.get("events", []) if e.get("date", "") >= today]
    pt = TRACKERS.get("api-pricing") or {}
    for c in pt.get("changes") or []:
        if c.get("kind") == "scheduled" and c.get("date", "") >= today:
            ev.append({"date": c["date"], "title": f'{c["vendor"]} {c["model"]}: {c.get("from", "")} → {c.get("to", "")}'.strip(), "beat": "tools", "url": "/trackers/api-pricing/#calendar", "source": "Vendor pricing page"})
    if days: ev = [e for e in ev if e["date"] <= (datetime.date.fromisoformat(today) + datetime.timedelta(days=days)).isoformat()]
    ev.sort(key=lambda e: (e["date"], e["title"]))
    return ev[:limit] if limit else ev
def _when(iso, today=None):
    d = (datetime.date.fromisoformat(iso) - datetime.date.fromisoformat(today or TODAY)).days
    return "today" if d == 0 else ("tomorrow" if d == 1 else f"in {d} days")
def dates_band(limit=6):
    """Home 'Dates to watch' module: the next few dated events, each linking to the story or vendor page."""
    ev = upcoming_events(limit=limit)
    if len(ev) < 2: return ""
    html_ = "".join(f'<a href="{esc(e["url"])}"><span class="k">{esc(short_date(e["date"]))} · {esc(_when(e["date"]))}</span>{esc(e["title"])}</a>' for e in ev)
    return f'<div class="band" id="dates"><div class="hd"><h2>Dates to watch</h2><a href="/calendar/">Full calendar →</a> <a href="/calendar/dates.ics" rel="alternate" type="text/calendar" title="Subscribe in your calendar app">.ics</a></div><div class="hl">{html_}</div></div>'
def calendar_page():
    ev = upcoming_events()
    months, cur = [], None
    for e in ev:
        m = datetime.date.fromisoformat(e["date"]).strftime("%B %Y")
        if m != cur: months.append((m, [])); cur = m
        months[-1][1].append(e)
    def row(e):
        beat = e.get("beat", ""); chip = f'<a class="chip" href="/{beat}/">{esc(SEC[beat][1])}</a>' if beat in SEC else ""
        return (f'<tr><td><strong>{esc(short_date(e["date"]))}</strong><br><span class="meta">{esc(_when(e["date"]))}</span></td>'
                f'<td><a href="{esc(e["url"])}">{esc(e["title"])}</a><br><span class="meta">{chip} {esc(e.get("source", ""))}</span></td></tr>')
    tables = "".join(f'<h2>{esc(m)}</h2><div class="tscroll"><table><thead><tr><th>Date</th><th>What</th></tr></thead><tbody>{"".join(row(e) for e in es)}</tbody></table></div>' for m, es in months)
    ld = {"@context": "https://schema.org", "@type": "ItemList", "name": CALENDAR.get("title", "Dates to watch"), "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": e["title"], "url": e["url"] if e["url"].startswith("http") else ROOT + e["url"]} for i, e in enumerate(ev)]}
    body = (f'<div class="hero"><div class="kicker">Reference</div><h1>{esc(CALENDAR.get("title", "Dates to watch"))}</h1><p class="lede">{esc(CALENDAR.get("intro", ""))}</p></div>'
            f'{tables or "<p class=meta>No upcoming dated events.</p>"}<p class="meta">Scheduled price changes come from the <a href="/trackers/api-pricing/#calendar">pricing tracker</a>; editorial dates are added when we report them and are removed once they pass. <a href="/calendar/dates.ics" rel="alternate" type="text/calendar">Subscribe to this calendar (.ics)</a> in Google Calendar, Outlook or Apple Calendar; it refreshes with every edition.</p>{newsletter_box()}')
    return layout(title="AI dates to watch: hearings, deadlines, price changes | AI Briefing", desc="Upcoming dated AI events with a published date: congressional hearings, regulatory deadlines, product shutdowns, launch windows and scheduled API price changes, each linked to the story.", path="/calendar/", body=body, section="trackers", jsonld=[breadcrumbs([("Trackers", "/trackers/"), ("Dates to watch", "/calendar/")]), ld])

def calendar_ics():
    """iCalendar feed of upcoming dated events (/calendar/dates.ics): one all-day VEVENT per event, so readers can subscribe in Google Calendar, Outlook or Apple Calendar."""
    def ical_esc(t): return str(t).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")
    def fold(line):
        out, b = [], line.encode("utf-8")
        while len(b) > 73:
            cut = 73
            while cut > 0 and (b[cut] & 0xC0) == 0x80: cut -= 1
            out.append(b[:cut].decode("utf-8")); b = b" " + b[cut:]
        out.append(b.decode("utf-8")); return "\r\n".join(out)
    stamp = TODAY.replace("-", "") + "T000000Z"
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//AI Briefing//Dates to watch//EN", "CALSCALE:GREGORIAN", "METHOD:PUBLISH", "X-WR-CALNAME:AI Briefing: dates to watch", "X-WR-CALDESC:Upcoming dated AI events: hearings\\, deadlines\\, shutdowns\\, launch windows and scheduled API price changes\\, each linked to the story.", "X-PUBLISHED-TTL:PT12H", "REFRESH-INTERVAL;VALUE=DURATION:PT12H"]
    for e in upcoming_events():
        d = datetime.date.fromisoformat(e["date"]); url = e["url"] if e["url"].startswith("http") else ROOT + e["url"]
        uid = re.sub(r"[^a-z0-9]+", "-", (e["date"] + "-" + e["title"]).lower()).strip("-")[:120] + "@aibriefing.io"
        beat = e.get("beat", ""); cat = SEC[beat][1] if beat in SEC else "AI"
        desc = f'{e["title"]}\n\nSource: {e.get("source", "")}\n{url}'
        for l in ["BEGIN:VEVENT", f"UID:{uid}", f"DTSTAMP:{stamp}", f"DTSTART;VALUE=DATE:{d.strftime('%Y%m%d')}", f"DTEND;VALUE=DATE:{(d + datetime.timedelta(days=1)).strftime('%Y%m%d')}", f"SUMMARY:{ical_esc(e['title'])}", f"DESCRIPTION:{ical_esc(desc)}", f"URL:{url}", f"CATEGORIES:{ical_esc(cat)}", "TRANSP:TRANSPARENT", "END:VEVENT"]:
            lines.append(fold(l))
    lines.append("END:VCALENDAR")
    return "\r\n".join(fold(l) for l in lines) + "\r\n"

def tracker_litigation(t):
    """Litigation and enforcement tracker: lawsuits, settlements, regulatory orders and investigations we have reported, with stat cards, Dataset structured data and per-row anchors."""
    KIND_CLS = {"Lawsuit": "pill", "Settlement": "pill", "Regulatory order": "pill", "Investigation": "pill", "Fine": "pill"}
    def row(r):
        beat = r.get("beat", ""); chip = f'<a class="chip" href="/{beat}/">{esc(SEC[beat][1])}</a>' if beat in SEC else ""
        src = r.get("source", ""); srcl = f'<a href="{esc(src)}" rel="noopener">source</a>' if src else ""
        return (f'<tr id="{slugify(r["date"] + " " + r["kind"] + " " + r["targets"][:40])}"><td><strong>{esc(short_date(r["date"]))}</strong><br><span class="{KIND_CLS.get(r["kind"], "pill")}">{esc(r["kind"])}</span></td>'
                f'<td><a href="{esc(r["url"])}"><strong>{esc(r["actor"])}</strong> v. {esc(r["targets"])}</a><br><span class="meta">{esc(r.get("jurisdiction", ""))}</span></td>'
                f'<td>{esc(r.get("theory", ""))}</td>'
                f'<td class="num">{big_money(r.get("amount_m"))}</td>'
                f'<td class="meta">{esc(r.get("status", ""))}<br>{chip} {srcl}</td></tr>')
    rows = "".join(row(r) for r in t["rows"])
    table = f'<div class="tscroll"><table><thead><tr><th>Date · kind</th><th>Parties</th><th>Claim or order</th><th>Amount</th><th>Status</th></tr></thead><tbody>{rows}</tbody></table></div>'
    total = sum(r["amount_m"] for r in t["rows"] if r.get("amount_m")); open_ = sum(1 for r in t["rows"] if r.get("kind") in ("Lawsuit", "Investigation"))
    kinds = {}
    for r in t["rows"]: kinds[r["kind"]] = kinds.get(r["kind"], 0) + 1
    stats = (f'<div class="grid g3" style="margin:6px 0 10px"><div class="card"><div class="statbig">{big_money(total)}</div><p>Penalties and settlements agreed across tracked actions</p></div>'
             f'<div class="card"><div class="statbig">{open_}</div><p>Open lawsuits and investigations</p></div>'
             f'<div class="card"><div class="statbig">{len(t["rows"])}</div><p>Actions tracked · {", ".join(f"{v} {k.lower()}{"s" if v != 1 else ""}" for k, v in sorted(kinds.items()))}</p></div></div>')
    body = (f'<div class="hero"><div class="kicker">Tracker</div><h1>{esc(t["title"])}</h1><p class="lede">{esc(t["intro"])}</p><p class="meta">Last updated {esc(t["updated"])}. Newest first; each row links to our story. <a href="/trackers/litigation.json">Download JSON</a>.</p></div>'
            f'{stats}{table}<h2>How to read this</h2>{md_block(t.get("notes", ""))}{faq_html(t.get("faqs", []))}{newsletter_box()}')
    path = "/trackers/litigation/"
    ld = [{"@context": "https://schema.org", "@type": "Dataset", "name": t["title"], "description": t["intro"], "url": ROOT + path, "dateModified": t["updated"], "creator": {"@type": "Organization", "name": BRAND}, "license": "https://creativecommons.org/licenses/by/4.0/", "isAccessibleForFree": True, "distribution": [{"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": ROOT + "/trackers/litigation.json"}], "variableMeasured": ["kind of action", "jurisdiction", "legal theory or order", "penalty or settlement (USD millions)", "status"]}, breadcrumbs([("Trackers", "/trackers/"), (t["title"], path)])]
    if t.get("faqs"): ld.append(faq_ld(t["faqs"]))
    return layout(title=f'{t["title"]} ({datetime.date.fromisoformat(t["updated"]).strftime("%B %Y")}) | AI Briefing', desc=t["intro"][:155], path=path, body=body, section="trackers", jsonld=ld, modified=t["updated"])

def trackers_index():
    tiles = "".join(f'<a class="card tile" href="/trackers/{k}/"><h3>{esc(t["title"])}</h3><p>{esc(t["intro"])}</p><p class="meta" style="margin-top:8px">Updated {esc(t["updated"])}</p></a>' for k, t in sorted(TRACKERS.items()))
    tiles += f'<a class="card tile" href="/calendar/"><h3>{esc(CALENDAR.get("title", "Dates to watch"))}</h3><p>{esc(CALENDAR.get("intro", ""))}</p><p class="meta" style="margin-top:8px">{len(upcoming_events())} upcoming dates</p></a>'
    body = f'<div class="hero"><div class="kicker">Reference</div><h1>Trackers: the numbers that keep changing</h1><p class="lede">Living tables and charts, checked against vendor pages every night. Bookmark these instead of re-googling.</p></div><div class="grid g2">{tiles}</div>{newsletter_box()}'
    return layout(title="AI trackers: API pricing, model releases | AI Briefing", desc="Living reference tables for AI: API prices per million tokens and model releases, re-checked against vendor pages nightly.", path="/trackers/", body=body, section="trackers", jsonld=breadcrumbs([("Trackers", "/trackers/")]))

def topic_feed(t, items, articles):
    """RSS feed for one topic thread: dedicated articles and brief items carrying the tag, newest first (20 entries)."""
    entries = [(a["published"], "a", a) for a in articles if t in a.get("tags", [])] + [(d, "i", it) for d, it in items]
    entries.sort(key=lambda e: (e[0], e[1]), reverse=True)
    xml = ""
    for d, kind, x in entries[:20]:
        pub = datetime.datetime.fromisoformat(d + "T12:00:00+00:00").strftime("%a, %d %b %Y %H:%M:%S +0000")
        if kind == "a":
            link = ROOT + x["url"]; title = x["title"]; desc = x["dek"]
            content = f'<p><em>{esc(x["dek"])}</em></p>{md_block(x["body"])}<p><a href="{link}">Read on aibriefing.io</a></p>'
        else:
            link = f'{ROOT}/brief/{d}/#{x["id"]}'; title = strip_md(x["title"]); desc = strip_md(x["summary"])
            srcl = " · ".join(f'<a href="{esc(s["url"])}">{esc(s["name"])}</a>' for s in x["sources"] if s.get("url"))
            content = f'<p>{md_inline(x["summary"])}</p><p><small>Source: {srcl}</small></p><p><a href="{link}">Read in the brief for {short_date(d)}</a></p>'
        xml += f'<item><title>{esc(title)}</title><link>{link}</link><guid isPermaLink="true">{link}</guid><pubDate>{pub}</pubDate><description>{esc(desc)}</description><content:encoded><![CDATA[{content}]]></content:encoded></item>'
    path = f"/topics/{slugify(t)}/"
    return f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/" xmlns:atom="http://www.w3.org/2005/Atom"><channel><title>{BRAND} · {esc(t)}</title><link>{ROOT}{path}</link><description>Every story {BRAND} publishes on {esc(t)}, as a feed</description><language>en</language><atom:link href="{ROOT}{path}feed.xml" rel="self" type="application/rss+xml"/>{xml}</channel></rss>'

def topic_pages(briefs, articles=None):
    articles = articles or []
    by = defaultdict(list)
    for b in briefs:
        for it in b["items"]:
            for t in it.get("tags", []): by[t].append((b["date"], it))
    out = {}
    tiles = "".join(f'<a class="card tile" href="/topics/{slugify(t)}/"><h3>{esc(t)}</h3><p>{len(v)} stor{"y" if len(v) == 1 else "ies"} · latest {short_date(v[0][0])}</p></a>' for t, v in sorted(by.items(), key=lambda kv: (-len(kv[1]), kv[0])))
    out["/topics/"] = layout(title="AI topics: story threads by company and theme | AI Briefing", desc="Follow the story so far on every AI company and theme: funding, models, security, pricing, regulation and more, as a timeline.", path="/topics/", body=f'<div class="hero"><div class="kicker">Threads</div><h1>The story so far, by topic</h1><p class="lede">Every story we publish is tagged. Pick a thread to read it as a timeline.</p></div><div class="grid g3">{tiles}</div>{newsletter_box()}', section="topics", jsonld=breadcrumbs([("Topics", "/topics/")]))
    for t, v in by.items():
        path = f"/topics/{slugify(t)}/"
        tl = "".join(f'<div class="ev"><div class="d">{short_date(d)}</div><a href="/brief/{d}/#{it["id"]}"><strong>{md_inline(it["title"])}</strong></a><div class="meta">{md_inline(it["summary"][:220])}…</div></div>' for d, it in v)
        cards = "".join(story_tile(it, d) for d, it in v[:6])
        write(f"topics/{slugify(t)}/feed.xml", topic_feed(t, v, articles))
        body = f'<div class="hero"><div class="kicker">Topic</div><h1>{esc(t)}: the story so far</h1><p class="lede">{len(v)} stor{"y" if len(v) == 1 else "ies"}, newest first, each linking to the original reporting. <a href="{path}feed.xml" rel="alternate" type="application/rss+xml">Follow this thread by RSS →</a></p></div><div class="grid g3">{cards}</div><h2>Timeline</h2><div class="tl">{tl}</div>{newsletter_box()}'
        ld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": f"{t}: AI news timeline", "url": ROOT + path}
        out[path] = layout(title=f"{t} — AI news timeline and story thread | AI Briefing", desc=f"Everything we have covered on {t}, as a timeline with sources. Updated daily.", path=path, body=body, section="topics", jsonld=[ld, breadcrumbs([("Topics", "/topics/"), (t, path)])])
    return out

def company_pages(briefs, articles):
    """Companies index built from the vendor tag vocabulary: one page per vendor with its dedicated articles, brief items and tracker rows."""
    out = {}; vendors = []
    for v in sorted(art.VENDOR_TAGS):
        items = [(b["date"], it) for b in briefs for it in b["items"] if v in it.get("tags", [])]
        arts = [a for a in articles if v in a["tags"]]
        prices = [r for r in TRACKERS.get("api-pricing", {}).get("rows", []) if r["vendor"] == v]
        models = [r for r in TRACKERS.get("models", {}).get("rows", []) if r["vendor"] == v]
        if not items and not arts and not prices and not models: continue
        vendors.append((v, items, arts, prices, models))
    tiles = "".join(f'<a class="card tile" href="/companies/{slugify(v)}/"><h3>{esc(v)}</h3><p>{len(arts)} article{"" if len(arts) == 1 else "s"} · {len(items)} brief item{"" if len(items) == 1 else "s"}{(" · " + str(len(prices)) + " priced models") if prices else ""}</p></a>' for v, items, arts, prices, models in sorted(vendors, key=lambda x: -(len(x[1]) + len(x[2]))))
    out["/companies/"] = layout(title="AI companies: coverage, prices and releases by vendor | AI Briefing", desc="Everything we have published on each major AI company: dedicated articles, daily brief items, current API prices and model releases, on one page per vendor.", path="/companies/", body=f'<div class="hero"><div class="kicker">Companies</div><h1>One page per company</h1><p class="lede">Articles, brief items, current API prices and model releases for each vendor we cover, assembled automatically from our tags and trackers.</p></div><div class="grid g3">{tiles}</div>{newsletter_box()}', section="companies", jsonld=breadcrumbs([("Companies", "/companies/")]))
    for v, items, arts, prices, models in vendors:
        path = f"/companies/{slugify(v)}/"
        arth = "".join(article_card(a) for a in arts[:9])
        tl = "".join(f'<div class="ev"><div class="d">{short_date(d)}</div><a href="/brief/{d}/#{it["id"]}"><strong>{md_inline(it["title"])}</strong></a><div class="meta">{md_inline(it["summary"][:200])}…</div></div>' for d, it in items[:20])
        ph = ""
        if prices:
            rows = "".join(f'<tr><td>{esc(r["model"])}</td><td class="num">{money(r["input"])}</td><td class="num">{money(r["output"])}</td><td class="num">{money(r["cached"]) if r.get("cached") is not None else "—"}</td><td>{esc(r.get("verified", ""))}</td></tr>' for r in prices)
            ph = f'<div class="band"><div class="hd"><h2>Current API prices</h2><a href="/trackers/api-pricing/">Full tracker →</a></div><div class="tscroll"><table><thead><tr><th>Model</th><th>Input / 1M</th><th>Output / 1M</th><th>Cached</th><th>Checked</th></tr></thead><tbody>{rows}</tbody></table></div></div>'
        mh = ""
        if models:
            mh = '<div class="band"><div class="hd"><h2>Releases</h2><a href="/trackers/models/">Release tracker →</a></div><div class="tl">' + "".join(f'<div class="ev"><div class="d">{esc(r["released"])}</div><strong>{esc(r["model"])}</strong><div class="meta">{md_inline(r.get("note", ""))}</div></div>' for r in models) + "</div></div>"
        body = (f'<div class="hero"><div class="kicker">Company</div><h1>{esc(v)}: our coverage</h1><p class="lede">{len(arts)} dedicated article{"" if len(arts) == 1 else "s"} and {len(items)} brief item{"" if len(items) == 1 else "s"}, newest first, plus what we track about {esc(v)}. Also see the <a href="/topics/{slugify(v)}/">{esc(v)} topic thread</a>.</p></div>'
                + (f'<div class="band"><div class="hd"><h2>Articles</h2></div><div class="grid g3">{arth}</div></div>' if arth else "")
                + (f'<div class="band"><div class="hd"><h2>In the daily brief</h2><a href="/brief/">All briefs →</a></div><div class="tl">{tl}</div></div>' if tl else "") + ph + mh + newsletter_box())
        ld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": f"{v}: AI Briefing coverage", "url": ROOT + path, "about": {"@type": "Organization", "name": v}}
        out[path] = layout(title=f"{v} AI news, prices and model releases | AI Briefing", desc=f"All AI Briefing coverage of {v}: dedicated articles, daily brief items, current API prices and model releases, updated nightly.", path=path, body=body, section="companies", jsonld=[ld, breadcrumbs([("Companies", "/companies/"), (v, path)])])
    return out

def related_news(e, articles, limit=4):
    """'Related news' module on an explainer: recent dedicated articles sharing at least one topic tag with the
    explainer, newest first, so a reader who arrives at a concept page from search can reach the current reporting.
    Vendor-only overlap does not qualify, so a Google explainer does not pull in every Google story."""
    mine = set(e.get("tags", []))
    topics = mine - VENDOR_TAGS
    if not topics: return "", None
    hits = []
    for a in articles:
        shared = mine & set(a["tags"])
        if shared and (shared - VENDOR_TAGS): hits.append((len(shared), a))
    if not hits: return "", None
    hits.sort(key=lambda t: (t[1]["published"], t[0]), reverse=True)
    picks = [a for _, a in hits[:limit]]
    items = "".join(f'<li><span class="d">{short_date(a["published"])}</span> <a href="{a["url"]}">{esc(a["title"][:120])}{"…" if len(a["title"]) > 120 else ""}</a> <span class="kd">{esc(SEC[a["section"]][1])}</span></li>' for a in picks)
    html_ = f'<div class="srcbox kterms" style="max-width:760px"><h2 class="h4">Related news</h2><ul>{items}</ul><a href="/brief/">Today\'s brief →</a></div>'
    ld = {"@context": "https://schema.org", "@type": "ItemList", "name": f"Related news: {e['title'][:80]}", "itemListOrder": "https://schema.org/ItemListOrderDescending", "numberOfItems": len(picks),
          "itemListElement": [{"@type": "ListItem", "position": n, "url": ROOT + a["url"], "name": a["title"]} for n, a in enumerate(picks, 1)]}
    return html_, ld

def explainer_page(e, explainers):
    path = f"/learn/{e['slug']}/"
    aud = " ".join(f'<a class="pill" href="/for/{k}/">{esc(AUD[k][1])}</a>' for k in e.get("audiences", []) if k in AUD)
    related = [x for x in explainers if x["slug"] != e["slug"] and set(x.get("audiences", [])) & set(e.get("audiences", []))][:3]
    rel = "".join(f'<a class="story tile" href="/learn/{x["slug"]}/"><img src="{x["img"]}" alt="" width="1200" height="675" loading="lazy"><div class="b"><h3>{esc(x["title"])}</h3><p>{esc(x["summary"][:120])}…</p></div></a>' for x in related)
    relh = f'<div class="band"><div class="hd"><h2>Related</h2></div><div class="grid g3">{rel}</div></div>' if rel else ""
    newsh, newsld = related_news(e, ARTICLES)
    body = (f'<div class="hero"><div class="kicker">Explainer · {esc(e.get("level", "all levels"))} · {read_time(e["words"])} min read</div><h1 data-speak>{esc(e["title"])}</h1><p class="lede" data-speak>{esc(e["summary"])}</p><p class="meta">Updated {esc(e.get("updated", ""))} · For: {aud}</p></div>'
            f'<img class="cover" src="{e["img"]}" alt="" width="1200" height="675"><div class="article">{autolink_glossary(md_block(e["body"]))}</div>{newsh}{faq_html(e.get("faqs", []))}{relh}{newsletter_box()}')
    ld = [enrich_ld({"@context": "https://schema.org", "@type": "Article", "headline": e["title"], "description": e["summary"], "datePublished": e.get("published", e.get("updated")), "dateModified": e.get("updated"), "author": {"@type": "Organization", "name": BRAND}, "publisher": {"@type": "Organization", "name": BRAND, "logo": {"@type": "ImageObject", "url": ROOT + "/icon-512.png", "width": 512, "height": 512}}, "mainEntityOfPage": ROOT + path, "image": ROOT + e["img"], "wordCount": e["words"]}, tags=e.get("tags"), audiences=e.get("audiences")), breadcrumbs([("Learn", "/learn/"), (e["title"], path)])]
    if newsld: ld.append(newsld)
    if e.get("faqs"): ld.append(faq_ld(e["faqs"]))
    return layout(title=f'{short_hed(e["title"], 62)} | AI Briefing', desc=e["summary"], path=path, body=body, section="learn", jsonld=ld, og_type="article", og_image=ROOT + e["img"], published=e.get("published"), modified=e.get("updated"), preload=e.get("img"))

def learn_index(explainers):
    by = defaultdict(list)
    for e in explainers:
        for k in e.get("audiences", []): by[k].append(e)
    secs = ""
    for k, name, who, _ in AUDIENCES:
        if not by[k]: continue
        secs += f'<div class="band"><div class="hd"><h2>For {esc(name.lower())}</h2><a href="/for/{k}/">{esc(name)} brief →</a></div><div class="grid g3">' + "".join(f'<a class="story tile" href="/learn/{e["slug"]}/"><img src="{e["img"]}" alt="" width="1200" height="675" loading="lazy"><div class="b"><h3>{esc(e["title"])}</h3><p>{esc(e["summary"][:130])}…</p></div></a>' for e in by[k]) + "</div></div>"
    body = f'<div class="hero"><div class="kicker">Learn</div><h1>Explainers that stay current</h1><p class="lede">Short, plain-English guides to the ideas behind the news. Each is revisited when the facts change.</p></div>{secs}{newsletter_box()}'
    return layout(title="Learn AI: plain-English explainers for every role | AI Briefing", desc="Short explainers on agents, pricing, context windows, RAG, prompt injection, benchmarks and more, written for executives, developers, security and beginners.", path="/learn/", body=body, section="learn", jsonld=breadcrumbs([("Learn", "/learn/")]))

def glossary_pages():
    terms = sorted(GLOSSARY, key=lambda t: t["term"].lower()); out = {}
    letters = defaultdict(list)
    for t in terms: letters[t["term"][0].upper()].append(t)
    idx = "".join(f'<h2 id="{L}">{L}</h2><div class="list">' + "".join(f'<a href="/glossary/{slugify(t["term"])}/"><strong>{esc(t["term"])}</strong><small>{esc(t["short"])}</small></a>' for t in ts) + "</div>" for L, ts in sorted(letters.items()))
    body = f'<div class="hero"><div class="kicker">Glossary</div><h1>AI terms, defined in one breath</h1><p class="lede">{len(terms)} terms. Each definition is short enough to read in a meeting and precise enough to use in one.</p></div>{idx}{newsletter_box()}'
    ld = {"@context": "https://schema.org", "@type": "DefinedTermSet", "name": "AI Briefing glossary", "url": ROOT + "/glossary/", "hasDefinedTerm": [{"@type": "DefinedTerm", "name": t["term"], "description": t["short"], "url": ROOT + f"/glossary/{slugify(t['term'])}/"} for t in terms]}
    out["/glossary/"] = layout(title="AI glossary: plain-English definitions | AI Briefing", desc=f"{len(terms)} AI terms defined in plain English: tokens, context window, RAG, agents, prompt injection, fine-tuning and more.", path="/glossary/", body=body, section="glossary", jsonld=[ld, breadcrumbs([("Glossary", "/glossary/")])])
    mentions = term_mentions()
    for t in terms:
        path = f"/glossary/{slugify(t['term'])}/"
        rel = [x for x in terms if x["term"] != t["term"] and any(w in x["term"].lower() or w in x["short"].lower() for w in t.get("related", []))][:5]
        relh = "".join(f'<a class="pill" href="/glossary/{slugify(x["term"])}/">{esc(x["term"])}</a>' for x in rel)
        news = mentions.get(slugify(t["term"]), [])[:5]
        newsh = ""
        if news:
            items = "".join(f'<li><span class="d">{short_date(a["published"])}</span> <a href="{a["url"]}">{esc(a["title"][:120])}{"…" if len(a["title"]) > 120 else ""}</a> <span class="kd">{esc(SEC[a["section"]][1])}</span></li>' for a in news)
            newsh = f'<div class="srcbox sofar" style="max-width:760px"><h2 class="h4">In the news</h2><ol>{items}</ol></div>'
        body = (f'<div class="hero"><div class="kicker">Glossary</div><h1>{esc(t["term"])}</h1><p class="lede">{esc(t["short"])}</p></div><div class="article">{md_block(t.get("long", ""))}</div>'
                f'{newsh}{("<h2>Related terms</h2><p>" + relh + "</p>") if relh else ""}<p><a href="/glossary/">&larr; All terms</a></p>{newsletter_box()}')
        ld = {"@context": "https://schema.org", "@type": "DefinedTerm", "name": t["term"], "description": t["short"], "url": ROOT + path, "inDefinedTermSet": ROOT + "/glossary/"}
        if news: ld["subjectOf"] = [{"@type": "NewsArticle", "headline": a["title"], "url": ROOT + a["url"], "datePublished": a["published"]} for a in news]
        out[path] = layout(title=f'What is {t["term"]}? Plain-English definition | AI Briefing' if len(t["term"]) < 22 else f'What is {t["term"]}? | AI Briefing', desc=t["short"][:155], path=path, body=body, section="glossary", jsonld=[ld, breadcrumbs([("Glossary", "/glossary/"), (t["term"], path)])])
    return out

_MENTIONS = None
def term_mentions():
    """Map glossary slug -> dedicated articles (newest first) whose body mentions the term, matched with the same
    patterns as auto-linking so a glossary page and the 'Key terms' module agree. Headings, links and code are excluded."""
    global _MENTIONS
    if _MENTIONS is not None: return _MENTIONS
    _MENTIONS = defaultdict(list)
    for a in ARTICLES:
        text = re.sub(r"<(h[1-4]|a|code)[^>]*>.*?</\1>", " ", md_block(a["body"]), flags=re.S)
        text = re.sub(r"<[^>]+>", " ", text)
        seen = set()
        for rx, slug, _ in _glossary_patterns():
            if slug in seen: continue
            m = rx.search(text)
            if not m or m.group(0) in VENDOR_TAGS: continue
            seen.add(slug); _MENTIONS[slug].append(a)
    return _MENTIONS

# ---------- glossary auto-linking (explainers and articles) ----------
_GL_PATTERNS = None
def _glossary_patterns():
    global _GL_PATTERNS
    if _GL_PATTERNS is not None: return _GL_PATTERNS
    pats = []
    for t in GLOSSARY:
        slug = slugify(t["term"]); names = []
        base = re.sub(r"\s*\(.*?\)\s*$", "", t["term"]).strip()
        if base: names.append(base)
        m = re.search(r"\(([^)]+)\)", t["term"])
        if m: names.append(m.group(1).strip())
        for n in names:
            if len(n) < 3 or n.lower() in ("api", "training", "compute", "prompt", "attention", "weights", "parameters", "latency"): continue
            caps = n.isupper() or len(n) <= 4
            flags = 0 if caps else re.IGNORECASE
            pats.append((re.compile(r"(?<![\w-])" + re.escape(n) + r"(?:s|es)?(?![\w-])", flags), slug, len(n)))
    pats.sort(key=lambda p: -p[2])
    _GL_PATTERNS = pats
    return pats
def autolink_glossary(html_, exclude_slug=None, limit=12):
    """Link the first mention of each glossary term inside paragraph/list text, never inside headings, links or code."""
    pats = _glossary_patterns(); done = set(); count = 0
    parts = re.split(r"(<[^>]+>)", html_); depth_skip = 0; out = []
    for p in parts:
        if p.startswith("<"):
            tag = p[1:].split()[0].strip("/>").lower()
            if tag in ("a", "h1", "h2", "h3", "h4", "code", "strong"):
                depth_skip += -1 if p.startswith("</") else 1
            out.append(p); continue
        if depth_skip > 0 or count >= limit or not p.strip(): out.append(p); continue
        for rx, slug, _ in pats:
            if slug in done or slug == exclude_slug: continue
            m = rx.search(p)
            if not m or m.group(0) in VENDOR_TAGS: continue
            p = p[:m.start()] + f'<a class="gl" href="/glossary/{slug}/" title="Glossary">' + m.group(0) + "</a>" + p[m.end():]
            done.add(slug); count += 1
            if count >= limit: break
        out.append(p)
    return "".join(out)

def photo_caption(ph):
    """Caption and licence credit for a sourced photo (Wikimedia Commons / public domain); the drawn illustration otherwise."""
    if not ph: return f"Illustration: {BRAND}"
    lic = esc(ph["license"]); lic_html = f'<a href="{esc(ph["license_url"])}" rel="license noopener">{lic}</a>' if ph.get("license_url") else lic
    mod = " (cropped)" if ph.get("cropped", True) else ""
    return (f'{esc(ph.get("caption", ""))} <span class="credit">Photo: {esc(ph["artist"])} / <a href="{esc(ph["source_url"])}" rel="noopener">{esc(ph.get("source", "Wikimedia Commons"))}</a>, {lic_html}{mod}</span>')
def article_card(a, big=False):
    dev = '<span class="dev">Developing</span>' if a.get("developing") else ""
    return (f'<a class="story tile" href="{a["url"]}"><img src="{a["img"]}" alt="" width="1200" height="675" loading="lazy"><div class="b"><div class="kicker">{dev}{esc(SEC[a["section"]][1])}</div><h3>{esc(a["title"])}</h3><p>{esc(a["dek"])}</p><div class="m"><span>{short_date(a["published"])}</span><span>·</span><span>{read_time(a["words"])} min read</span></div></div></a>')

def story_so_far(a, articles, limit=4):
    """'Story so far' module: earlier articles that share at least two tags (one of them a vendor or a topic),
    newest first, so a reader landing from search can follow the thread without hunting through section hubs."""
    mine = set(a["tags"])
    if len(mine) < 2: return ""
    prev = []
    for x in articles:
        if x["slug"] == a["slug"] or x["published"] > a["published"]: continue
        shared = mine & set(x["tags"])
        if len(shared) >= 2 and (shared - VENDOR_TAGS):
            prev.append((len(shared), x))
    if not prev: return ""
    prev.sort(key=lambda t: (t[1]["published"], t[0]), reverse=True)
    items = "".join(f'<li><span class="d">{short_date(x["published"])}</span> <a href="{x["url"]}">{esc(x["title"][:120])}{"…" if len(x["title"]) > 120 else ""}</a></li>' for _, x in prev[:limit])
    return f'<div class="srcbox sofar" style="max-width:760px"><h2 class="h4">The story so far</h2><ol>{items}</ol></div>'

def key_terms(body_html, limit=5):
    """'Key terms in this story' module: glossary terms the article body mentions (matched with the same patterns as
    auto-linking, headings and links excluded), rendered with their one-line definitions. Returns (html, ld_mentions)."""
    text = re.sub(r"<(h[1-4]|a|code)[^>]*>.*?</\1>", " ", body_html, flags=re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    found = []; seen = set()
    for rx, slug, _ in _glossary_patterns():
        if slug in seen: continue
        m = rx.search(text)
        if not m or m.group(0) in VENDOR_TAGS: continue
        seen.add(slug); found.append(slug)
        if len(found) >= limit: break
    if not found: return "", []
    by_slug = {slugify(t["term"]): t for t in GLOSSARY}
    terms = [by_slug[s] for s in found if s in by_slug]
    items = "".join(f'<li><a href="/glossary/{slugify(t["term"])}/">{esc(t["term"])}</a> <span class="kd">{esc(t["short"])}</span></li>' for t in terms)
    ld = [{"@type": "DefinedTerm", "name": t["term"], "description": t["short"], "url": ROOT + f"/glossary/{slugify(t['term'])}/", "inDefinedTermSet": ROOT + "/glossary/"} for t in terms]
    return f'<div class="srcbox kterms" style="max-width:760px"><h2 class="h4">Key terms in this story</h2><ul>{items}</ul><a href="/glossary/">All {len(GLOSSARY)} terms →</a></div>', ld

def article_nav(a, articles):
    """Previous/next navigation inside the article's section (older story on the left, newer on the right), so a
    reader who arrives from search can page through a beat's coverage chronologically without returning to the hub."""
    sec = [x for x in articles if x["section"] == a["section"]]  # newest first
    try: i = next(j for j, x in enumerate(sec) if x["slug"] == a["slug"])
    except StopIteration: return ""
    older = sec[i + 1] if i + 1 < len(sec) else None; newer = sec[i - 1] if i > 0 else None
    if not older and not newer: return ""
    def card(x, k, cls):
        if not x: return '<span></span>'
        return f'<a class="{cls}" href="{x["url"]}" rel="{"prev" if cls == "prev" else "next"}"><span class="k">{k} · {short_date(x["published"])}</span><span class="t">{esc(x["title"][:110])}{"…" if len(x["title"]) > 110 else ""}</span></a>'
    return f'<nav class="pn" aria-label="More {esc(SEC[a["section"]][1].lower())} coverage">{card(older, "← Earlier in " + SEC[a["section"]][1], "prev")}{card(newer, "Later in " + SEC[a["section"]][1] + " →", "next")}</nav>'

def article_page(a, articles, explainers):
    sec = SEC[a["section"]]; path = a["url"]
    why = a.get("why", {})
    whys = "".join(f'<div data-aud="{k}"><span class="chip">{esc(AUD[k][1])}</span><span>{md_inline(why[k])}</span></div>' for k in why if k in AUD)
    srcs = "".join(f'<a href="{esc(s["url"])}" rel="noopener">{esc(s["name"])} ↗</a>' for s in a["sources"] if s.get("url"))
    related = [x for x in articles if x["slug"] != a["slug"] and x["section"] == a["section"]][:3]
    if len(related) < 3: related += [x for x in articles if x["slug"] != a["slug"] and x not in related and set(x["tags"]) & set(a["tags"])][:3 - len(related)]
    rel = "".join(article_card(x) for x in related)
    tags = "".join(f'<a class="pill" href="/topics/{slugify(t)}/">{esc(t)}</a>' for t in a["tags"])
    nx = next_actions({"tags": a["tags"]})
    sofar = story_so_far(a, articles)
    raw_html = md_block(a["body"]); body_html = autolink_glossary(raw_html)
    kth, ktld = key_terms(raw_html)
    dev = '<span class="dev">Developing</span>' if a.get("developing") else ""
    upd = f' · Updated {short_date(a["updated"])}' if a["updated"] != a["published"] else ""
    body = (f'<div class="art-head"><div class="kicker"><a href="/{a["section"]}/">{esc(sec[1])}</a></div><h1 data-speak>{dev}{esc(a["title"])}</h1><p class="lede" data-speak>{esc(a["dek"])}</p></div>'
            f'<div class="byline"><div class="who">By <b>{BRAND}</b> <span>· {fmt_date(a["published"])}{upd} · {read_time(a["words"])} min read</span></div>'
            f'<div class="toolbar">{lens_select()}<button class="btn ghost" id="listenBtn" type="button">{ICON["play"]} Listen</button><div class="share"><button type="button" data-share="{ROOT}{path}" data-title="{esc(a["title"])}">Share</button></div></div></div>'
            f'<figure class="cover"><img src="{a["img"]}" alt="{esc(a["photo"]["alt"]) if a.get("photo") else ""}" width="1200" height="675" fetchpriority="high"><figcaption>{photo_caption(a.get("photo"))}</figcaption></figure>'
            f'<div class="art-body"><div>'
            + (f'<div class="whybox"><div class="kicker">Why it matters</div><div class="why">{whys}</div>' + (f'<button type="button" class="more">Show all {len(why)} roles</button>' if len(why) > 2 else "") + '</div>' if whys else "")
            + f'<div class="article" data-speak>{body_html}</div>'
            f'<div style="max-width:700px;margin-top:22px">{tags}</div>{nx}'
            f'<div class="trust" style="max-width:700px">Written in our own words from the linked sources. Last checked {short_date(a["updated"])}. Spotted an error? <a href="/about/#corrections">How we handle corrections</a>.</div></div>'
            f'<aside><div class="srcbox"><h2 class="h4">Sources</h2>{srcs}</div>{sofar}{kth}</aside></div>'
            f'{article_nav(a, articles)}'
            + (f'<div class="band"><div class="hd"><h2>More in {esc(sec[1])}</h2><a href="/{a["section"]}/">All {esc(sec[1].lower())} →</a></div><div class="grid g3">{rel}</div></div>' if rel else "") + newsletter_box())
    ld = [enrich_ld({"@context": "https://schema.org", "@type": "NewsArticle", "headline": a["title"], "alternativeHeadline": a["title_long"], "description": a["dek"], "datePublished": a["published"] + "T11:00:00Z", "dateModified": a["updated"] + "T11:00:00Z", "articleSection": sec[1],
                      "author": {"@type": "Organization", "name": BRAND, "url": ROOT + "/about/"}, "publisher": {"@type": "NewsMediaOrganization", "name": BRAND, "logo": {"@type": "ImageObject", "url": ROOT + "/icon-512.png"}},
                      "mainEntityOfPage": ROOT + path, "image": [ROOT + a["img"], ROOT + ld_crop(a, "4x3"), ROOT + ld_crop(a, "1x1")], "thumbnailUrl": ROOT + ld_crop(a, "1x1"), "wordCount": a["words"], "citation": [s["url"] for s in a["sources"] if s.get("url")], "keywords": ", ".join(a["tags"]), **({"mentions": ktld} if ktld else {})}, tags=a["tags"], audiences=list(why.keys())),
          breadcrumbs([(sec[1], f"/{a['section']}/"), (a["title"], path)])]
    return layout(title=f'{a["title"]} | AI Briefing', desc=a["dek"], path=path, body=body, section=a["section"], jsonld=ld, og_type="article", og_image=ROOT + a["og"], published=a["published"], modified=a["updated"], preload=a["img"])

def key_numbers(key, articles):
    """Section 'Key numbers' module: tracker-derived figures for models/tools, article stats elsewhere."""
    cards = []
    if key in ("models", "tools") and "api-pricing" in TRACKERS:
        rows = TRACKERS["api-pricing"]["rows"]
        top = max(rows, key=lambda r: r["output"]); cheap = min((r for r in rows if r["output"] >= 10), key=lambda r: r["output"], default=top)
        budget = min((r for r in rows if r.get("output")), key=lambda r: r["output"])
        cards.append((money(cheap["output"]), f'cheapest frontier-class output per 1M ({cheap["model"]})', "/trackers/api-pricing/"))
        cards.append((money(budget["output"]), f'cheapest output per 1M tracked ({budget["model"]})', "/trackers/api-pricing/"))
        if "models" in TRACKERS and TRACKERS["models"]["rows"]:
            m = TRACKERS["models"]["rows"][0]; cards.append((m["released"][:10], f'latest release: {m["vendor"]} {m["model"]}', "/trackers/models/"))
        if key == "tools":
            nxt = sorted([c for c in TRACKERS["api-pricing"].get("changes", []) if c.get("kind") == "scheduled" and c.get("date", "") >= TODAY], key=lambda c: c["date"])
            if nxt: cards.append((short_date(nxt[0]["date"]), f'next scheduled price change: {nxt[0]["model"]} {nxt[0].get("from", "")} → {nxt[0].get("to", "")}', "/trackers/api-pricing/#calendar"))
    if key in ("markets", "business") and TRACKERS.get("funding", {}).get("rows"):
        fr = TRACKERS["funding"]["rows"]; latest = fr[0]
        cards.append((big_money(latest.get("valuation_m") or latest.get("amount_m")), f'latest round: {latest["company"]}, {latest.get("round", "")} ({latest["date"]})', "/trackers/funding/"))
        top = max((r for r in fr if r.get("valuation_m")), key=lambda r: r["valuation_m"], default=None)
        if top and top is not latest: cards.append((big_money(top["valuation_m"]), f'highest tracked valuation: {top["company"]} ({top["date"]})', "/trackers/funding/"))
    if key == "policy" and TRACKERS.get("litigation", {}).get("rows"):
        lr = TRACKERS["litigation"]["rows"]; latest = lr[0]
        cards.append((short_date(latest["date"]), f'latest action: {latest["kind"].lower()}, {latest["actor"]} v. {latest["targets"]}', "/trackers/litigation/"))
        total = sum(r["amount_m"] for r in lr if r.get("amount_m"))
        if total: cards.append((big_money(total), "penalties and settlements agreed in tracked AI enforcement actions", "/trackers/litigation/"))
    for a in [x for x in articles if x["section"] == key and x.get("stat")][:4 - len(cards)]:
        cards.append((a["stat"], a["title"], a["url"]))
    if not cards: return ""
    html_ = "".join(f'<a href="{esc(h)}"><div class="statbig">{esc(v)}</div><p>{esc(clip(t, 110))}</p></a>' for v, t, h in cards[:4])
    return f'<div class="band"><div class="hd"><h2>Key numbers</h2><a href="/trackers/">All trackers →</a></div><div class="nums">{html_}</div></div>'

def section_page(key, articles, briefs, explainers):
    k, name, blurb, pal = SEC[key]
    arts = [a for a in articles if a["section"] == key]
    items = [(b["date"], it) for b in briefs[:7] for it in b["items"] if key in it.get("sections", []) or any(t == key for t in it.get("tags", []))][:8]
    lead = arts[0] if arts else None
    front = ""
    if lead:
        side = "".join(f'<a class="sec2" href="{x["url"]}"><img src="{x["img"]}" alt="" width="1200" height="675" loading="lazy"><div><h3>{esc(x["title"])}</h3><p>{short_date(x["published"])} · {read_time(x["words"])} min</p></div></a>' for x in arts[1:4])
        front = (f'<div class="front"><a class="hero-s" href="{lead["url"]}"><img src="{lead["img"]}" alt="" width="1200" height="675" fetchpriority="high"><div class="kicker">{short_date(lead["published"])} · {read_time(lead["words"])} min read</div><h2 style="font-size:clamp(28px,3.2vw,40px);margin:.25em 0 .35em">{esc(lead["title"])}</h2><p>{esc(lead["dek"])}</p></a><div class="side"><div class="lbl">Latest</div>{side}</div></div>')
    more = "".join(article_card(a) for a in arts[4:16])
    briefl = "".join(f'<a href="/brief/{d}/#{it["id"]}"><span class="k">{short_date(d)}</span>{md_inline(it["title"])}</a>' for d, it in items)
    shh, shld = start_here(key, explainers)
    shs = set(START_HERE.get(key, ([], []))[0])
    ex = [e for e in explainers if e["slug"] not in shs and any(t in e.get("tags", []) or t in e.get("audiences", []) for t in [key])][:3] or [e for e in explainers if e["slug"] not in shs][:3]
    exh = "".join(f'<a class="story tile" href="/learn/{e["slug"]}/"><img src="{e["img"]}" alt="" width="1200" height="675" loading="lazy"><div class="b"><h3>{esc(e["title"])}</h3><p>{esc(e["summary"][:120])}…</p></div></a>' for e in ex)
    body = (f'<div class="hero" style="padding-bottom:18px;margin-bottom:24px;border-bottom:1px solid var(--line);max-width:none"><div class="kicker">Section</div><h1 style="margin:.1em 0 .2em">AI {esc(name.lower())}</h1><p class="lede" style="margin:0">{esc(blurb)} <a href="/{key}/feed.xml">RSS feed</a></p></div>{front}'
            + (f'<div class="band"><div class="hd"><h2>More {esc(name.lower())}</h2></div><div class="grid g3">{more}</div></div>' if more else "")
            + key_numbers(key, articles) + shh
            + (f'<div class="band"><div class="hd"><h2>From the daily brief</h2><a href="/brief/">All briefs →</a></div><div class="hl">{briefl}</div></div>' if briefl else "")
            + f'<div class="band"><div class="hd"><h2>More explainers</h2><a href="/learn/">All →</a></div><div class="grid g3">{exh}</div></div>{newsletter_box()}')
    path = f"/{key}/"
    ld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": f"AI {name} news", "url": ROOT + path, "description": blurb}
    return layout(title=f"AI {name.lower()} news, daily | AI Briefing", desc=f"Dedicated daily coverage of AI in {name.lower()}: {blurb}", path=path, body=body, section=key, jsonld=[ld, breadcrumbs([(name, path)])] + ([shld] if shld else []), og_image=(ROOT + lead["img"]) if lead else None, preload=lead["img"] if lead else None)

def section_feed(key, articles):
    name = SEC[key][1]; items = ""
    for a in [x for x in articles if x["section"] == key][:20]:
        pub = datetime.datetime.fromisoformat(a["published"] + "T12:00:00+00:00").strftime("%a, %d %b %Y %H:%M:%S +0000")
        content = f'<p><img src="{ROOT}{a["img"]}" alt="" width="600"></p><p><em>{esc(a["dek"])}</em></p>{md_block(a["body"])}<p><a href="{ROOT}{a["url"]}">Read on aibriefing.io</a></p>'
        items += f'<item><title>{esc(a["title"])}</title><link>{ROOT}{a["url"]}</link><guid isPermaLink="true">{ROOT}{a["url"]}</guid><pubDate>{pub}</pubDate><description>{esc(a["dek"])}</description><content:encoded><![CDATA[{content}]]></content:encoded></item>'
    return f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/" xmlns:atom="http://www.w3.org/2005/Atom"><channel><title>{BRAND} · {esc(name)}</title><link>{ROOT}/{key}/</link><description>AI {esc(name.lower())} coverage from {BRAND}</description><language>en</language><atom:link href="{ROOT}/{key}/feed.xml" rel="self" type="application/rss+xml"/>{items}</channel></rss>'

def developing_band(briefs, articles, days=7, limit=6):
    """Home 'Developing stories' rail: stories flagged developing in the last `days`, newest first, linking to the dedicated article where one exists."""
    cutoff = (datetime.date.fromisoformat(briefs[0]["date"]) - datetime.timedelta(days=days)).isoformat()
    rows, seen = [], set()
    for a in articles:
        if a.get("developing") and a["published"] >= cutoff and a["slug"] not in seen:
            seen.add(a["slug"]); rows.append((a["published"], a["updated"], SEC[a["section"]][1], a["title"], a["url"]))
    for b in briefs:
        if b["date"] < cutoff: break
        for it in b["items"]:
            if not it.get("developing") or (it.get("article") and it["article"] in seen): continue
            seen.add(it.get("article") or it["id"])
            rows.append((b["date"], b["date"], next((t for t in it["tags"] if t not in VENDOR_TAGS), "news"), strip_md(it["title"]), f'/brief/{b["date"]}/#{it["id"]}'))
    rows.sort(key=lambda r: (r[1], r[0]), reverse=True)
    if not rows: return ""
    html_ = "".join(f'<a href="{esc(h)}"><span class="k">{short_date(u)} · {esc(sec)}</span><span><span class="dev">Developing</span>{esc(t)}</span></a>' for p, u, sec, t, h in rows[:limit])
    return f'<div class="band" id="developing"><div class="hd"><h2>Developing stories</h2><a href="/week/{week_key(briefs[0]["date"])}/">This week&#39;s roundup →</a></div><div class="hl">{html_}</div></div>'

def by_the_numbers(b, limit=4):
    """Home 'By the numbers' module: the key figure from each of today's brief items that carries a numeric stat, linking to the item or its dedicated article."""
    cards = []
    for it in b["items"]:
        s = it.get("stat")
        if not s or not re.search(r"\d", s): continue
        label = strip_md(it["title"])
        cards.append((s, label, it.get("article_url") or f"/brief/{b['date']}/#{it['id']}"))
        if len(cards) == limit: break
    if len(cards) < 2: return ""
    html_ = "".join(f'<a href="{esc(h)}"><div class="statbig">{esc(v)}</div><p>{esc(t)}</p></a>' for v, t, h in cards)
    return f'<div class="band"><div class="hd"><h2>By the numbers</h2><a href="/brief/{b["date"]}/">Today\'s brief →</a></div><div class="nums">{html_}</div></div>'

def home(briefs, explainers, articles):
    b = briefs[0]; lead = b["items"][0]; burl = f"/brief/{b['date']}/"
    def ihref(it): return it.get("article_url") or f"{burl}#{it['id']}"
    tops = "".join(f'<li><a href="{ihref(it)}"><span class="k">{esc(beat_name(it))}</span><span class="t">{md_inline(it["title"])}</span></a></li>' for it in b["items"][1:7])
    rest = len(b["items"]) - 7
    lens_btns = '<button type="button" data-setlens="" aria-pressed="true">Everyone</button>' + "".join(f'<button type="button" data-setlens="{k}" aria-pressed="false">{esc(name)}</button>' for k, name, who, _ in AUDIENCES)
    lens_lists = ""
    for k, name, who, _ in AUDIENCES:
        rows = "".join([f'<div data-aud="{k}"><span class="chip">{esc(beat_name(it))}</span><span><a href="{ihref(it)}" style="color:inherit;font-weight:600">{md_inline(it["title"])}</a> — {md_inline(it["why"][k])}</span></div>' for it in b["items"] if k in it.get("why", {})][:6])
        lens_lists += f'<div class="lensout" data-forlens="{k}" style="display:none"><div class="why">{rows}</div><p class="meta" style="margin-top:10px"><a href="/for/{k}/">Everything for {esc(who.lower())} →</a></p></div>'
    secband = ""
    for k, name, blurb, _ in SECTIONS:
        arts = [a for a in articles if a["section"] == k][:3]
        if not arts: continue
        first = arts[0]
        secband += (f'<div class="col"><h3><a href="/{k}/">{esc(name)}</a></h3><a class="t" href="{first["url"]}"><img src="{first["img"]}" alt="" width="1200" height="675" loading="lazy">{esc(first["title"])}<small>{esc(clip(first["dek"], 120))}</small></a>'
                    + "".join(f'<a class="t" href="{a["url"]}">{esc(a["title"])}<small>{short_date(a["published"])}</small></a>' for a in arts[1:]) + '</div>')
    roles = "".join(f'<a href="/for/{k}/"><b>{esc(name)}</b><span>{esc(who)}</span></a>' for k, name, who, blurb in AUDIENCES)
    pt = TRACKERS.get("api-pricing"); mt = TRACKERS.get("models", {})
    tr = (f'<div class="grid g2"><a class="card tile" href="/trackers/api-pricing/"><div class="kicker">Pricing tracker</div><h3>{esc(pt["title"]) if pt else ""}</h3>{pricing_chart(pt["rows"]) if pt else ""}<p class="meta">Checked {esc(pt["updated"]) if pt else ""} · {len(pt["rows"]) if pt else 0} models</p></a>'
          f'<a class="card tile" href="/trackers/models/"><div class="kicker">Release tracker</div><h3>{esc(mt.get("title", ""))}</h3><div class="tl">' + "".join(f'<div class="ev"><div class="d">{esc(r["released"])} · {esc(r["vendor"])}</div><strong>{esc(r["model"])}</strong></div>' for r in mt.get("rows", [])[:5]) + '</div></a></div>')
    ex = "".join(f'<a class="story tile" href="/learn/{e["slug"]}/"><img src="{e["img"]}" alt="" width="1200" height="675" loading="lazy"><div class="b"><div class="kicker">Explainer</div><h3>{esc(e["title"])}</h3><p>{esc(e["summary"])}</p></div></a>' for e in explainers[:3])
    older = "".join(story_tile(it, ob["date"]) for ob in briefs[1:3] for it in ob["items"][:3])
    one = f'<div class="one"><div class="kicker">The one thing to know today</div><p>{md_inline(b["one_thing"])}</p></div>' if b.get("one_thing") else ""
    older_band = f'<div class="band"><div class="hd"><h2>Earlier this week</h2><a href="/week/{week_key(b["date"])}/">This week&#39;s roundup →</a></div><div class="grid g3">{older}</div></div>' if older else ""
    lead_meta = (", ".join(s["name"] for s in lead["sources"][:2]))
    body = (f'<div class="dayline"><span class="d">{fmt_date(b["date"])}<span class="badge"></span></span><span class="m">Today&#39;s brief: {len(b["items"])} stories, {read_time(b["words"])} min read · <a href="{burl}">Read it all →</a></span></div>'
            f'<div class="front"><a class="hero-s" href="{ihref(lead)}"><img src="{lead["img"]}" alt="" width="1200" height="675" fetchpriority="high"><div class="kicker">{esc(beat_name(lead))}</div><h1>{md_inline(lead["title"])}</h1><p>{md_inline(lead["title_long"])}</p><div class="m">Source: {esc(lead_meta)}</div></a>'
            f'<div class="side"><div class="lbl">Top stories</div><ol class="topl">{tops}</ol><a class="btn" href="{burl}" style="align-self:flex-start">Read the full brief{(" (+" + str(rest) + " more)") if rest > 0 else ""}</a></div></div>'
            f'{one}{by_the_numbers(b)}'
            f'<div class="band"><div class="hd"><h2>Why it matters to you</h2><a href="/for/">About role lenses →</a></div><div class="lensbar" role="group" aria-label="Read as"><span class="l">Read as</span>{lens_btns}</div>{lens_lists}</div>'
            f'{developing_band(briefs, articles)}'
            f'<div class="band"><div class="hd"><h2>Sections</h2><a href="/search/">Search the site →</a></div><div class="secband">{secband}</div></div>'
            f'{dates_band()}'
            f'<div class="band"><div class="hd"><h2>Trackers</h2><a href="/trackers/">All trackers →</a></div>{tr}</div>{older_band}'
            f'<div class="band"><div class="hd"><h2>Written for your job</h2><a href="/for/">All roles →</a></div><div class="roles">{roles}</div></div>'
            f'<div class="band"><div class="hd"><h2>Learn</h2><a href="/learn/">All explainers →</a></div><div class="grid g3">{ex}</div></div>{newsletter_box()}')
    desc = "Daily AI news in five minutes, explained for your job, plus dedicated coverage of AI in security, health, markets, robotics, models, policy, business and developer tools."
    ld = {"@context": "https://schema.org", "@type": "ItemList", "name": f"Today's AI brief: {b.get('headline', '')}", "itemListElement": [{"@type": "ListItem", "position": n, "url": ROOT + ihref(it), "name": strip_md(it["title"])} for n, it in enumerate(b["items"], 1)]}
    return layout(title="AI Briefing: daily AI news, explained for your job", desc=desc, path="/", body=body, section="home", latest=b["date"], og_image=f"{ROOT}/og.jpg", preload=lead["img"], jsonld=ld)

def newsletter_page():
    if newsletter_live():
        body = (f'<div class="hero"><div class="kicker">Newsletter</div><h1>The AI Briefing, every morning</h1><p class="lede">The stories that mattered in AI yesterday, each in two sentences, each with a why-it-matters line for your role. Five minutes. Free.</p></div>'
                f'{newsletter_box()}<h2>What you get</h2><ul><li>One email per day.</li><li>Every item links to the original reporting or announcement.</li><li>Role lenses: executives, finance, security, ML, developers, beginners.</li><li>No ads, no sponsored placements, unsubscribe in one click.</li></ul>')
        return layout(title="Subscribe to the daily AI Briefing newsletter (free)", desc="A free daily email with the AI stories that mattered, each with a one-line why-it-matters for your role. No ads.", path="/newsletter/", body=body, section="newsletter", jsonld=breadcrumbs([("Newsletter", "/newsletter/")]))
    body = (f'<div class="hero"><div class="kicker">Newsletter</div><h1>The email edition is not open yet</h1><p class="lede">Until it is, the same brief is published here every morning and in our feeds. Every feed carries the full text of each story, its why-it-matters lines and its sources.</p></div>'
            f'<div class="follow" style="display:flex;flex-wrap:wrap;gap:8px;margin:10px 0 30px"><a class="btn" href="/feed.xml">{ICON["rss"]} Daily brief RSS</a><a class="btn ghost" href="/feed.json">JSON feed</a><a class="btn ghost" href="/for/">Feeds by role</a><a class="btn ghost" href="/topics/">Feeds by topic</a></div>'
            f'<p class="meta">Bookmark <a href="/brief/latest/">aibriefing.io/brief/latest/</a> to open whichever edition is current.</p>')
    return layout(title="Newsletter | AI Briefing", desc="The AI Briefing email edition is not open yet. Follow the daily brief by RSS or JSON feed meanwhile.", path="/newsletter/", body=body, section="newsletter", jsonld=breadcrumbs([("Newsletter", "/newsletter/")]))
def thanks_page():
    msg = ("Check your inbox to confirm your subscription." if newsletter_live() else
           "The email edition is not open yet, so no address was stored. Follow the brief <a href=\"/feed.xml\">by RSS</a> meanwhile.")
    return layout(title="Newsletter | AI Briefing", desc="Newsletter status.", path="/newsletter/thanks/", body=f'<div class="hero"><h1>Thanks</h1><p class="lede">{msg} <a href="{latest_brief_url()}">Today\'s brief is here</a>.</p></div>', noindex=True)
def search_page():
    return layout(title="Search | AI Briefing", desc="Search every brief, explainer and glossary term.", path="/search/", body='<div class="hero"><h1>Search</h1></div><input id="q" type="search" placeholder="Search stories, explainers, terms…" aria-label="Search"><div id="res" class="list" style="margin-top:14px"></div>', noindex=True)
def static_page(path, title, desc, h1, md):
    return layout(title=f"{title} | AI Briefing", desc=desc, path=path, body=f'<div class="hero"><h1>{esc(h1)}</h1></div><div class="article">{md_block(md)}</div>', jsonld=breadcrumbs([(h1, path)]))

ABOUT = """
AI Briefing is a daily publication that explains what happened in artificial intelligence and, more importantly, what it means for the person reading.

## How it works

Every morning an editorial pipeline reads the day's announcements, filings, papers and reporting, selects the handful of items that actually change something, and writes a short summary in our own words. Each item then gets a one-line "why it matters" for six kinds of readers: executives, finance professionals, security teams, ML engineers, developers and beginners. Every item links to its original source so you can go deeper.

The pipeline is operated with AI assistance and checked against primary sources (vendor pricing pages, SEC filings, official announcements). Our trackers show, row by row, which source was used and when it was last checked.

## Photos and graphics

Where a story has a fitting real-world subject (a building, a product, a place), we use a licensed photo from Wikimedia Commons or a US government source, and credit the photographer and licence under it. We only use photos licensed for reuse (public domain, CC0, CC BY or CC BY-SA), we crop them to fit and say so, and we do not use photos in which a person can be identified. Every other graphic on this site is drawn in-house when the page is built: an abstract design coded by section, plus the story's key figure where it has one.

## What we don't do

- We do not republish other outlets' articles. Summaries are short and original, and we always link out.
- We do not run sponsored placements or affiliate links in the brief.
- We do not collect personal data. See the [privacy policy](/privacy/).

## Corrections

When we get something wrong, we fix it and note the correction, with its date, on the affected page.
"""
PRIVACY = """
AI Briefing (aibriefing.io) collects as little as possible.

- **Analytics.** We count page views with Cloudflare Web Analytics, which sets no cookies and does not fingerprint visitors. No personal profile is built and no data is sold.
- **Newsletter.** The email edition is not open yet, and the site does not store email addresses.
- **Preferences.** Your chosen reading lens, theme and dismissed prompts are stored in your own browser (localStorage), never sent to us.
- **Cookies.** The site sets no tracking cookies.
- **Third parties.** Fonts are served from this site. The only third-party script is Cloudflare's analytics beacon. Links to external sites are governed by those sites' policies.

"""

def feed(briefs):
    items = ""
    for b in briefs[:20]:
        url = f"{ROOT}/brief/{b['date']}/"; content = f'<p><img src="{ROOT}/img/briefs/{b["date"]}.jpg" alt="" width="600"></p>'
        if b.get("one_thing"): content += f"<p><strong>The one thing to know:</strong> {md_inline(b['one_thing'])}</p>"
        for it in b["items"]:
            whys = "".join(f"<li><strong>{esc(AUD[k][1])}:</strong> {md_inline(v)}</li>" for k, v in it.get("why", {}).items() if k in AUD)
            srcl = " · ".join(f'<a href="{esc(s["url"])}">{esc(s["name"])}</a>' for s in it["sources"] if s.get("url"))
            content += f'<h3><a href="{url}#{it["id"]}">{md_inline(it["title"])}</a></h3><p><strong>{md_inline(it["title_long"])}</strong></p><p>{md_inline(it["summary"])}</p><ul>{whys}</ul><p><small>Source: {srcl}</small></p>'
        content += f'<p><a href="{url}">Read on aibriefing.io</a> · <a href="{ROOT}/for/">Pick your role</a></p>'
        pub = datetime.datetime.fromisoformat(b["date"] + "T11:00:00+00:00").strftime("%a, %d %b %Y %H:%M:%S +0000")
        items += (f'<item><title>{esc(b.get("headline") or "AI Briefing for " + short_date(b["date"]))}</title><link>{url}</link><guid isPermaLink="true">{url}</guid><pubDate>{pub}</pubDate>'
                  f'<description>{esc(b.get("intro", ""))}</description><enclosure url="{ROOT}/img/briefs/{b["date"]}.jpg" type="image/jpeg" length="0"/><content:encoded><![CDATA[{content}]]></content:encoded></item>')
    return f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/" xmlns:atom="http://www.w3.org/2005/Atom"><channel><title>{BRAND}</title><link>{ROOT}/</link><description>{esc(TAGLINE)}</description><language>en</language><image><url>{ROOT}/og.jpg</url><title>{BRAND}</title><link>{ROOT}/</link></image><atom:link href="{ROOT}/feed.xml" rel="self" type="application/rss+xml"/>{items}</channel></rss>'

def json_feed(briefs, articles, limit=40):
    """JSON Feed 1.1 (/feed.json): briefs and dedicated articles interleaved, newest first, for readers and aggregators that prefer JSON."""
    entries = []
    for b in briefs:
        url = f"{ROOT}/brief/{b['date']}/"
        text = "\n\n".join(f"{strip_md(it['title'])}\n{strip_md(it['title_long'])}\n{strip_md(it['summary'])}" for it in b["items"])
        entries.append({"id": url, "url": url, "title": b.get("headline") or "AI Briefing for " + short_date(b["date"]), "summary": strip_md(b.get("intro", "")),
                        "content_text": text, "image": f"{ROOT}/img/briefs/{b['date']}.jpg", "date_published": b["date"] + "T11:00:00Z",
                        "tags": sorted({t for it in b["items"] for t in it.get("tags", [])}), "_aibriefing": {"kind": "brief", "items": len(b["items"])}})
    for a in articles:
        entries.append({"id": ROOT + a["url"], "url": ROOT + a["url"], "title": a["title"], "summary": a["dek"], "content_html": md_block(a["body"]),
                        "image": ROOT + a["img"], "date_published": a["published"] + "T12:00:00Z", "date_modified": a["updated"] + "T12:00:00Z",
                        "tags": a.get("tags", []), "_aibriefing": {"kind": "article", "section": a["section"], "sources": a.get("sources", [])}})
    entries.sort(key=lambda e: e["date_published"], reverse=True)
    return jd({"version": "https://jsonfeed.org/version/1.1", "title": BRAND, "home_page_url": ROOT + "/", "feed_url": ROOT + "/feed.json", "description": TAGLINE,
               "icon": ROOT + "/icon-512.png", "favicon": ROOT + "/icon-192.png", "language": "en", "authors": [{"name": BRAND, "url": ROOT + "/"}], "items": entries[:limit]})

HTACCESS = r"""RewriteEngine On
RewriteCond %{HTTPS} off
RewriteRule ^ https://aibriefing.io%{REQUEST_URI} [R=301,L]
RewriteCond %{HTTP_HOST} !^aibriefing[.]io$ [NC]
RewriteRule ^ https://aibriefing.io%{REQUEST_URI} [R=301,L]
RedirectMatch 404 ^/_src(/|$)
RedirectMatch 404 ^/[.]git
RedirectMatch 404 ^/README[.]md$
ErrorDocument 404 /404.html
AddDefaultCharset UTF-8
AddType image/webp .webp
AddType image/avif .avif
AddType font/woff2 .woff2
AddType application/manifest+json .webmanifest
AddType text/calendar .ics
<IfModule mod_headers.c>
Header set X-Content-Type-Options "nosniff"
Header set Referrer-Policy "strict-origin-when-cross-origin"
Header set X-Frame-Options "SAMEORIGIN"
Header always set Strict-Transport-Security "max-age=31536000; includeSubDomains"
Header set Permissions-Policy "camera=(), microphone=(), geolocation=(), interest-cohort=()"
Header set Cross-Origin-Opener-Policy "same-origin"
<FilesMatch "\.(html)$">
Header set Cache-Control "public, max-age=300, stale-while-revalidate=3600"
</FilesMatch>
<FilesMatch "\.(xml|txt|json|webmanifest|ics)$">
Header set Cache-Control "public, max-age=900, stale-while-revalidate=86400"
</FilesMatch>
<FilesMatch "\.(css|js|woff2)$">
Header set Cache-Control "public, max-age=31536000, immutable"
</FilesMatch>
<FilesMatch "\.(png|jpg|jpeg|webp|avif|svg|ico)$">
Header set Cache-Control "public, max-age=2592000, stale-while-revalidate=604800"
</FilesMatch>
<FilesMatch "sw\.js$">
Header set Cache-Control "no-cache"
</FilesMatch>
</IfModule>
<IfModule mod_deflate.c>
AddOutputFilterByType DEFLATE text/html text/css application/javascript text/javascript application/json application/feed+json application/rss+xml image/svg+xml application/xml text/xml text/calendar application/manifest+json
</IfModule>
"""
FAVICON = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="#0e0f12"/><text x="32" y="45" text-anchor="middle" font-family="Georgia,\'Times New Roman\',serif" font-weight="700" font-size="40" fill="#fafafc">A</text><rect x="20" y="51" width="24" height="3.5" rx="1.75" fill="#5a78ff"/></svg>'
MANIFEST = {"name": "AI Briefing", "short_name": "AI Briefing", "start_url": "/", "display": "standalone", "background_color": "#fbfaf8", "theme_color": "#0e0f12", "description": TAGLINE, "icons": [{"src": "/icon-192.png", "sizes": "192x192", "type": "image/png"}, {"src": "/icon-512.png", "sizes": "512x512", "type": "image/png"}]}

def og_image():
    art.site_og(os.path.join(OUT, "og.png"), TAGLINE)
    from PIL import Image
    im = Image.open(os.path.join(OUT, "og.png")).convert("RGB"); im.save(os.path.join(OUT, "og.jpg"), quality=86, optimize=True, progressive=True)
    im.quantize(colors=256, method=Image.Quantize.FASTOCTREE).save(os.path.join(OUT, "og.png"), optimize=True)
    for sz in (192, 512): art.app_icon(os.path.join(OUT, f"icon-{sz}.png"), sz)

def generate_images(briefs, explainers):
    """Draw any missing graphics. Covers are section-coded abstract art (no headline text); social cards (OG) carry the headline.
    Existing files are kept, so a nightly build only draws today's new images. Delete a file to redraw it."""
    for d in ("img/stories", "img/briefs", "img/learn", "img/for", "img/articles", "img/og"): ensure_dir(d)
    n = 0
    for b in briefs:
        p = os.path.join(OUT, "img", "briefs", f"{b['date']}.jpg")
        if not os.path.exists(p): art.brief_og(p, b.get("headline") or f"AI Briefing for {short_date(b['date'])}", fmt_date(b["date"]), len(b["items"])); n += 1
        for it in b["items"]:
            p = os.path.join(OUT, it["img"].lstrip("/"))
            if not os.path.exists(p): art.story_card(p, it["title_long"], it.get("tags", []), section=item_beat(it) or None, stat=it.get("stat")); n += 1
    for a in ARTICLES:
        p = os.path.join(OUT, a["art"].lstrip("/"))
        if not os.path.exists(p): art.story_card(p, a["title_long"], a["tags"], section=a["section"], stat=a.get("stat")); n += 1
        p = os.path.join(OUT, a["og"].lstrip("/"))
        if not os.path.exists(p): art.og_card(p, a["title"], SEC[a["section"]][1], short_date(a["published"]), section=a["section"]); n += 1
    for e in explainers:
        p = os.path.join(OUT, e["img"].lstrip("/"))
        if not os.path.exists(p): art.explainer_cover(p, e["title"], e.get("level", "all levels")); n += 1
    for k, name, who, _ in AUDIENCES:
        p = os.path.join(OUT, "img", "for", f"{k}.webp")
        if not os.path.exists(p): art.hub_cover(p, name, who, k); n += 1
    return n

ARTICLES = []
def news_sitemap(briefs, articles, days=2):
    """Google News sitemap: briefs and articles published in the last `days` days (News accepts up to 1,000 URLs, 48 hours)."""
    cutoff = (datetime.date.fromisoformat(TODAY) - datetime.timedelta(days=days)).isoformat()
    items = [(f"/brief/{b['date']}/", b["date"], b["headline"], ", ".join(sorted({t for it in b["items"] for t in it.get("tags", [])})[:10])) for b in briefs if b["date"] >= cutoff]
    items += [(a["url"], a["published"], a["title"], ", ".join(a["tags"])) for a in articles if a["published"] >= cutoff]
    entries = "".join(
        f"<url><loc>{ROOT}{esc(p)}</loc><news:news><news:publication><news:name>{esc(BRAND)}</news:name><news:language>en</news:language></news:publication>"
        f"<news:publication_date>{d}T11:00:00+00:00</news:publication_date><news:title>{esc(t)}</news:title><news:keywords>{esc(k)}</news:keywords></news:news></url>"
        for p, d, t, k in items)
    return f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:news="http://www.google.com/schemas/sitemap-news/0.9">{entries}</urlset>'

def search_reference_entries(briefs, articles):
    """Reference entries for /search.json beyond stories: tracker rows (linked to their row anchors), company and topic pages, and dated events,
    so a search for a model name returns its price and release entry, and a search for a vendor or theme returns its hub."""
    out = []
    for r in TRACKERS.get("api-pricing", {}).get("rows", []):
        out.append({"t": f'{r["model"]} ({r["vendor"]}) API price', "s": f'{money(r["input"])} input / {money(r["output"])} output / {money(r.get("cached"))} cached per 1M tokens · context {r.get("context") or "—"} · verified {r.get("verified", "")}', "u": f'/trackers/api-pricing/#{slugify(r["vendor"] + " " + r["model"])}', "k": "Pricing tracker"})
    for r in TRACKERS.get("models", {}).get("rows", []):
        out.append({"t": f'{r["model"]} ({r["vendor"]}) release', "s": f'{r["released"]} · {r["kind"]} · {strip_md(r.get("note", ""))[:160]}', "u": f'/trackers/models/#{slugify(r["vendor"] + " " + r["model"])}', "k": "Model tracker"})
    for r in TRACKERS.get("funding", {}).get("rows", []):
        out.append({"t": f'{r["company"]} funding round', "s": f'{r["date"]} · raised {big_money(r.get("amount_m"))} · valuation {big_money(r.get("valuation_m"))} · {r.get("round", "")} · {strip_md(r.get("note", ""))[:140]}', "u": f'/trackers/funding/#{slugify(r["date"] + " " + r["company"])}', "k": "Funding tracker"})
    for r in TRACKERS.get("litigation", {}).get("rows", []):
        out.append({"t": f'{r["actor"]} v. {r["targets"]}', "s": f'{r["date"]} · {r["kind"]} · {r.get("jurisdiction", "")} · {strip_md(r.get("theory", ""))[:140]} · {r.get("status", "")}', "u": f'/trackers/litigation/#{slugify(r["date"] + " " + r["kind"] + " " + r["targets"][:40])}', "k": "Litigation tracker"})
    tagc = Counter(t for b in briefs for it in b["items"] for t in it.get("tags", []))
    for v in sorted(art.VENDOR_TAGS):
        n = tagc.get(v, 0) + sum(1 for a in articles if v in a["tags"])
        if n: out.append({"t": f"{v}: company page", "s": f"Articles, brief items, API prices and model releases for {v} on one page ({n} stories).", "u": f"/companies/{slugify(v)}/", "k": "Company"})
    for t, n in tagc.items():
        if t not in art.VENDOR_TAGS: out.append({"t": f"{t}: topic thread", "s": f"Every story tagged {t}, as a timeline, with its own RSS feed ({n} brief items).", "u": f"/topics/{slugify(t)}/", "k": "Topic"})
    for e in upcoming_events():
        out.append({"t": e["title"], "s": f'{e["date"]} · {e.get("source", "")}', "u": e.get("url") or "/calendar/", "k": "Date to watch"})
    return out

def main():
    global ARTICLES
    briefs = load_briefs(); explainers = load_explainers(); assert briefs
    LATEST["date"] = briefs[0]["date"]
    ARTICLES = articles = load_articles()
    EXPLAINER_TITLES.update({e["slug"]: e["title"] for e in explainers})
    amap = {a["slug"]: a for a in articles}
    for b in briefs:
        for it in b["items"]:
            if it.get("article") in amap:
                it["article_url"] = amap[it["article"]]["url"]
                if amap[it["article"]].get("photo"): it["img"] = amap[it["article"]]["img"]; it["photo"] = amap[it["article"]]["photo"]
    for name in os.listdir(OUT):
        if name in ("_src", ".git", "README.md", ".gitignore", "img"): continue
        p = os.path.join(OUT, name); shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
    nimg = generate_images(briefs, explainers)
    nvar = make_variants(ARTICLES)
    print(f"responsive variants: {nvar} new")
    topics = topic_pages(briefs, articles)
    pages = {"/": home(briefs, explainers, articles), "/brief/": brief_index(briefs)}
    for k, name, blurb, _ in SECTIONS:
        pages[f"/{k}/"] = section_page(k, articles, briefs, explainers); write(f"{k}/feed.xml", section_feed(k, articles))
    for a in articles: pages[a["url"]] = article_page(a, articles, explainers)
    for i, b in enumerate(briefs):
        pages[f"/brief/{b['date']}/"] = brief_page(b, prev_b=briefs[i + 1] if i + 1 < len(briefs) else None, next_b=briefs[i - 1] if i > 0 else None)
        write(f"brief/{b['date']}/email/index.html", brief_email_page(b))
    write("brief/latest/index.html", latest_alias(briefs[0])); write("brief/latest/email/index.html", latest_alias(briefs[0], email=True))
    pages.update(week_pages(briefs, articles))
    pages.update(month_pages(briefs, articles))
    pages["/for/"] = for_index()
    for k in AUD: pages[f"/for/{k}/"] = hub_page(k, briefs, explainers); write(f"for/{k}/feed.xml", audience_feed(k, briefs, articles))
    pages["/trackers/"] = trackers_index()
    pages["/calendar/"] = calendar_page(); write("calendar/dates.ics", calendar_ics())
    if "api-pricing" in TRACKERS: pages["/trackers/api-pricing/"] = tracker_pricing(TRACKERS["api-pricing"])
    if "models" in TRACKERS: pages["/trackers/models/"] = tracker_models(TRACKERS["models"])
    if "funding" in TRACKERS: pages["/trackers/funding/"] = tracker_funding(TRACKERS["funding"])
    if "litigation" in TRACKERS: pages["/trackers/litigation/"] = tracker_litigation(TRACKERS["litigation"])
    for k, t in TRACKERS.items(): write(f"trackers/{k}.json", json.dumps({"source": ROOT + f"/trackers/{k}/", "license": "CC BY 4.0", **t}, ensure_ascii=False, indent=1))
    pages.update(topics)
    pages.update(company_pages(briefs, articles))
    pages["/learn/"] = learn_index(explainers)
    for e in explainers: pages[f"/learn/{e['slug']}/"] = explainer_page(e, explainers)
    pages.update(glossary_pages())
    pages["/newsletter/"] = newsletter_page(); pages["/newsletter/thanks/"] = thanks_page(); pages["/search/"] = search_page()
    pages["/about/"] = static_page("/about/", "About", "What AI Briefing is, how the daily brief is produced and checked, and what we don't do.", "About AI Briefing", ABOUT)
    pages["/privacy/"] = static_page("/privacy/", "Privacy", "AI Briefing's privacy policy: cookie-free analytics, no tracking cookies, no data sales.", "Privacy policy", PRIVACY)
    for path, h in pages.items():
        assert "{{" not in h, path; write(path.lstrip("/") + "index.html", h)
    write("404.html", layout(title="Page not found | AI Briefing", desc="That page does not exist.", path="/404.html", body='<div class="hero"><h1>Not found</h1><p class="lede">That page moved or never existed. Try <a href="/brief/">the daily brief</a>, <a href="/search/">search</a>, or <a href="/">the home page</a>.</p></div>', noindex=True))
    ensure_dir("assets/fonts")
    for fn in os.listdir(os.path.join(HERE, "fonts")): shutil.copyfile(os.path.join(HERE, "fonts", fn), os.path.join(OUT, "assets", "fonts", fn))
    write("assets/site.css", CSS); write("assets/site.js", JS); write("sw.js", SW); write("manifest.webmanifest", jd(MANIFEST))
    write("feed.xml", feed(briefs))
    write("feed.json", json_feed(briefs, articles))
    idx = [{"t": strip_md(it["title"]), "s": strip_md(it["title_long"]) + " " + strip_md(it["summary"]), "u": it.get("article_url") or f"/brief/{b['date']}/#{it['id']}", "k": short_date(b["date"])} for b in briefs for it in b["items"]]
    idx += [{"t": a["title"], "s": a["dek"], "u": a["url"], "k": SEC[a["section"]][1] + " · " + short_date(a["published"])} for a in articles]
    idx += [{"t": e["title"], "s": e["summary"], "u": f"/learn/{e['slug']}/", "k": "Explainer"} for e in explainers]
    idx += [{"t": t["term"], "s": t["short"], "u": f"/glossary/{slugify(t['term'])}/", "k": "Glossary"} for t in GLOSSARY]
    idx += search_reference_entries(briefs, articles)
    write("search.json", jd(idx))
    noindex = {"/newsletter/thanks/", "/search/"}
    def lastmod(path):
        m = re.match(r"/brief/(\d{4}-\d{2}-\d{2})/", path)
        if m: return m.group(1)
        if path.startswith("/trackers/") and len(path) > 10: return TRACKERS.get(path.strip("/").split("/")[1], {}).get("updated", TODAY)
        a = next((a for a in ARTICLES if a["url"] == path), None)
        if a: return a["updated"]
        return TODAY
    def prio(path):
        if path == "/": return "1.0"
        if any(path == f"/{k}/" for k in SEC): return "0.9"
        if any(path.startswith(f"/{k}/") and len(path) > len(k) + 2 for k in SEC): return "0.8"
        if path.startswith("/trackers/") or path.startswith("/for/"): return "0.9"
        if path.startswith("/brief/") and len(path) > 7: return "0.8"
        if path.startswith("/week/") and len(path) > 6: return "0.7"
        if path.startswith("/learn/") or path.startswith("/topics/") or path.startswith("/companies/"): return "0.7"
        if path.startswith("/glossary/") and len(path) > 10: return "0.4"
        return "0.6"
    def img_for(path):
        m = re.match(r"/brief/(\d{4}-\d{2}-\d{2})/", path)
        if m: return f'<image:image><image:loc>{ROOT}/img/briefs/{m.group(1)}.jpg</image:loc></image:image>'
        a = next((a for a in ARTICLES if a["url"] == path), None)
        return f'<image:image><image:loc>{ROOT}{a["img"]}</image:loc></image:image>' if a else ""
    urls = "".join(f"<url><loc>{ROOT}{p}</loc><lastmod>{lastmod(p)}</lastmod><priority>{prio(p)}</priority>{img_for(p)}</url>" for p in pages if p not in noindex)
    write("sitemap.xml", f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">{urls}</urlset>')
    write("news-sitemap.xml", news_sitemap(briefs, articles))
    write("robots.txt", f"User-agent: *\nAllow: /\nDisallow: /search/\nSitemap: {ROOT}/sitemap.xml\nSitemap: {ROOT}/news-sitemap.xml\n")
    write(".htaccess", HTACCESS.replace("ErrorDocument 404", f"RedirectMatch 302 ^/brief/latest/?$ /brief/{briefs[0]['date']}/\nRedirectMatch 302 ^/brief/latest/email/?$ /brief/{briefs[0]['date']}/email/\nErrorDocument 404", 1)); write("favicon.svg", FAVICON)
    if CFG.get("indexnow_key"): write(CFG["indexnow_key"] + ".txt", CFG["indexnow_key"])
    og_image()
    print(f"built {len(pages)} pages, {nimg} new images → {OUT}")

if __name__ == "__main__":
    main()
