#!/usr/bin/env python3
"""Post-build checks for the nightly edition: python3 _src/validate.py [YYYY-MM-DD]
Exits non-zero on failure. Checks: no unrendered '{{', JSON-LD parses, XML feeds/sitemaps parse,
JS passes node --check, the day's brief page exists, each dated article has its page."""
import sys, os, re, json, glob, subprocess, datetime
import xml.etree.ElementTree as ET
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
date = sys.argv[1] if len(sys.argv) > 1 else datetime.date.today().isoformat()
bad = []
def fail(m): bad.append(m); print("FAIL", m)
n = 0
for f in glob.glob(ROOT + "/**/index.html", recursive=True):
    if "/_src/" in f: continue
    n += 1; t = open(f, encoding="utf-8").read()
    if "{{" in t: fail(f"unrendered braces in {f}")
    for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', t, re.S):
        try: json.loads(m.group(1))
        except Exception as e: fail(f"bad JSON-LD in {f}: {e}")
for f in glob.glob(ROOT + "/**/*.xml", recursive=True):
    if "/_src/" in f: continue
    try: ET.parse(f)
    except Exception as e: fail(f"bad XML {f}: {e}")
for f in (ROOT + "/assets/site.js", ROOT + "/sw.js"):
    if os.path.exists(f) and subprocess.run(["node", "--check", f]).returncode: fail(f"node --check {f}")
if not os.path.exists(f"{ROOT}/brief/{date}/index.html"): fail(f"missing brief page for {date}")
feed = open(ROOT + "/feed.xml", encoding="utf-8").read()
first = feed.split("<item>")[1] if "<item>" in feed else ""
if f"/brief/{date}/" not in first: print("WARN: the day's brief is not the first feed item")
for f in glob.glob(f"{os.path.dirname(__file__)}/data/articles/{date}-*.json"):
    a = json.load(open(f, encoding="utf-8"))
    if not os.path.exists(f"{ROOT}/{a['section']}/{a['slug']}/index.html"): fail(f"missing page {a['slug']}")
# editorial lint: brief items link to real articles; articles carry hed, 300-700 words, https sources, a next-steps heading
bf = f"{os.path.dirname(__file__)}/data/briefs/{date}.json"
if os.path.exists(bf):
    for it in json.load(open(bf, encoding="utf-8")).get("items", []):
        if not it.get("hed"): fail(f"brief item without hed: {it.get('title','')[:50]}")
        s = it.get("article")
        if s and not glob.glob(f"{os.path.dirname(__file__)}/data/articles/*-{s}.json"): fail(f"brief item links missing article {s}")
        for src in it.get("sources", [it["source"]] if it.get("source") else []):
            if not str(src.get("url", "")).startswith("http"): fail(f"bad source url in brief item {it.get('hed')}")
for f in glob.glob(f"{os.path.dirname(__file__)}/data/articles/{date}-*.json"):
    a = json.load(open(f, encoding="utf-8")); wc = len(a["body"].split())
    if not a.get("hed"): fail(f"article without hed {a['slug']}")
    if not 300 <= wc <= 700: fail(f"article word count {wc}: {a['slug']}")
    if not a.get("sources") or any(not s["url"].startswith("http") for s in a["sources"]): fail(f"article sources {a['slug']}")
    if not any(k in a["body"] for k in ("## What to watch", "## What to do")): fail(f"no 'What to watch/do' heading: {a['slug']}")
print(f"checked {n} pages;", "OK" if not bad else f"{len(bad)} failures")
sys.exit(1 if bad else 0)

# content lint (added 2026-12-27): explainers carry 3 FAQs and audiences; glossary terms are unique and have short + long text
_dir = os.path.dirname(__file__)
for f in glob.glob(f"{_dir}/data/explainers/*.json"):
    e = json.load(open(f, encoding="utf-8"))
    if len(e.get("faqs", [])) < 3: print("WARN: explainer with fewer than 3 FAQs:", os.path.basename(f))
    if not e.get("audiences"): print("WARN: explainer without audiences:", os.path.basename(f))
_terms = [t["term"].lower() for t in json.load(open(f"{_dir}/data/glossary.json", encoding="utf-8"))]
for t in set(x for x in _terms if _terms.count(x) > 1): fail(f"duplicate glossary term: {t}")
if bad: sys.exit(1)
