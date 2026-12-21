"""Tell Bing, Yandex, Seznam, Naver and other IndexNow engines which pages changed, so new stories are crawled in minutes.
Usage (after the push is live):  python3 _src/indexnow.py            -> pages whose sitemap lastmod is today (UTC) or yesterday
                                 python3 _src/indexnow.py --all      -> every URL in the sitemap (use once after big changes)
Google does not use IndexNow; it reads sitemap.xml and news-sitemap.xml, which are already in Search Console."""
import json, os, re, sys, datetime, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.dirname(HERE)
key = json.load(open(os.path.join(HERE, "data", "config.json")))["indexnow_key"]
xml = open(os.path.join(OUT, "sitemap.xml"), encoding="utf-8").read()
pairs = re.findall(r"<loc>([^<]+)</loc><lastmod>([^<]+)</lastmod>", xml)
today = datetime.date.today(); recent = {today.isoformat(), (today - datetime.timedelta(days=1)).isoformat()}
urls = [u for u, d in pairs if "--all" in sys.argv or d in recent]
if not urls: print("nothing to submit"); sys.exit(0)
for i in range(0, len(urls), 10000):
    body = json.dumps({"host": "aibriefing.io", "key": key, "keyLocation": f"https://aibriefing.io/{key}.txt", "urlList": urls[i:i + 10000]}).encode()
    req = urllib.request.Request("https://api.indexnow.org/indexnow", data=body, headers={"Content-Type": "application/json; charset=utf-8", "User-Agent": "AIBriefing-IndexNow/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r: print("IndexNow", r.status, len(urls[i:i + 10000]), "URLs")
    except urllib.error.HTTPError as e: print("IndexNow HTTP", e.code, e.read()[:200])
