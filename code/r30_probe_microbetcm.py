"""Probe MicrobeTCM site assets and extract API candidates."""
import pathlib
import re
import requests

BASE = "https://www.microbetcm.com"
ROOT = pathlib.Path(r"D:/project/菌药互作+六味地黄丸/分析结果/任务2_菌药互作模型设计/data/external_db/microbetcm_probe")
ROOT.mkdir(parents=True, exist_ok=True)
S = requests.Session()
S.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122 Safari/537.36"})

pages = [
    BASE + "/microbetcm/",
    BASE + "/microbetcm/browse",
    BASE + "/microbetcm/#/browse",
]
assets = set()
for i, url in enumerate(pages):
    try:
        r = S.get(url, timeout=30)
        print(f"PAGE {url} -> {r.status_code} len={len(r.content)} final={r.url}")
        (ROOT / f"page{i}.html").write_bytes(r.content)
        txt = r.text
        for m in re.findall(r'<script[^>]+src=["\']([^"\']+)', txt):
            assets.add(requests.compat.urljoin(r.url, m))
        for m in re.findall(r'<link[^>]+href=["\']([^"\']+\.css)', txt):
            assets.add(requests.compat.urljoin(r.url, m))
    except Exception as e:
        print("PAGE ERR", url, str(e)[:150])

print("assets", len(assets))
for j, u in enumerate(sorted(assets)):
    try:
        r = S.get(u, timeout=40)
        name = re.sub(r"[^A-Za-z0-9_.-]", "_", u.split("://")[-1])[-140:]
        p = ROOT / f"asset{j}_{name}"
        p.write_bytes(r.content)
        print("ASSET", r.status_code, len(r.content), u, "->", p.name)
    except Exception as e:
        print("ASSET ERR", u, str(e)[:120])

# extract all quoted path-like strings that look like API endpoints
pat = re.compile(r"""["'`](/?(?:api|microbetcm|download|browse|search|list|detail|query|get)[A-Za-z0-9_./\-?=&{}$:,]*)["'`]""", re.I)
for p in sorted(ROOT.glob("asset*.js")):
    s = p.read_text(encoding="utf-8", errors="ignore")
    hits = sorted(set(m.group(1) for m in pat.finditer(s)))
    print("=== JS", p.name, "size", len(s), "hits", len(hits))
    for h in hits[:120]:
        print("   ", h)
