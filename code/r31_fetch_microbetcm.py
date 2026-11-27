"""Download MicrobeTCM static JSON datasets exposed by the browse UI."""
import json
import pathlib
import requests

BASE = "https://www.microbetcm.com/microbetcm/"
OUT = pathlib.Path(r"D:/project/菌药互作+六味地黄丸/分析结果/任务2_菌药互作模型设计/data/external_db/microbetcm_raw")
OUT.mkdir(parents=True, exist_ok=True)
S = requests.Session()
S.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122 Safari/537.36",
                  "Referer": BASE})

NAMES = [
    "static/searchTable.json",
    "static/AllData.json",
    "static/AllDataForFigure.json",
    "static/Formula.json",
    "static/Herb_search_name.json",
    "static/Herb_Ingridients.json",
    "static/Top5.json",
    "static/Data_from_Forecast.json",
    "static/AcupointForSimilarity.json",
    "static/BROWSE_JSON/Disease.json",
    "static/BROWSE_JSON/Herb.json",
    "static/BROWSE_JSON/Microbe.json",
    "static/BROWSE_JSON/Formula.json",
    "static/BROWSE_JSON/Target.json",
    "static/BROWSE_JSON/Acupoint.json",
    "static/Disease.json",
    "static/Herb.json",
    "static/Microbe.json",
    "static/Target.json",
    "static/Acupoint.json",
    "static/DiseaseCorrelation.json",
    "static/MicrobeCorrelation.json",
    "static/HerbCorrelation.json",
    "static/FormulaCorrelation.json",
]
manifest = []
for name in NAMES:
    url = BASE + name
    try:
        r = S.get(url, timeout=90)
        rec = {"path": name, "status": r.status_code, "bytes": len(r.content),
               "ctype": r.headers.get("content-type", "")}
        if r.status_code == 200 and len(r.content) > 100:
            target = OUT / name.replace("/", "__")
            target.write_bytes(r.content)
            rec["saved"] = target.name
            try:
                data = r.json()
                rec["json_type"] = type(data).__name__
                rec["n"] = len(data) if hasattr(data, "__len__") else None
                if isinstance(data, list) and data:
                    rec["keys"] = list(data[0].keys())[:30] if isinstance(data[0], dict) else []
                    rec["sample"] = str(data[0])[:400]
                elif isinstance(data, dict):
                    rec["keys"] = list(data.keys())[:30]
                    rec["sample"] = str(list(data.items())[:1])[:400]
            except Exception as e:
                rec["json_err"] = str(e)[:100]
        manifest.append(rec)
        print(name, rec["status"], rec["bytes"], rec.get("json_type"), rec.get("n"), rec.get("keys"))
    except Exception as e:
        print(name, "ERR", str(e)[:120])
        manifest.append({"path": name, "error": str(e)[:150]})
(OUT / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
