"""Parse MicrobeTCM raw static JSON into clean drug / microbe / association tables.

The site exposes its full browse data as static JSON (no login, no API key):
  https://www.microbetcm.com/microbetcm/static/AllData.json
  https://www.microbetcm.com/microbetcm/static/Data_from_Forecast.json
  https://www.microbetcm.com/microbetcm/static/BROWSE_JSON/Microbe.json etc.
This script only reads those public files; it never reads in-house experiment data.
"""
import json
import re
import pathlib
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "external_db" / "microbetcm_raw"
OUT = ROOT / "data" / "external_db" / "microbetcm_clean"
OUT.mkdir(parents=True, exist_ok=True)
SRC = "https://www.microbetcm.com/microbetcm/"

def load(name):
    return json.loads((RAW / name).read_text(encoding="utf-8"))

def clean(x):
    if x is None:
        return ""
    s = str(x).replace("\xa0", " ").strip()
    return "" if s.lower() in {"na", "nan", "none", "null", "#n/a"} else s

def split_list(s):
    s = clean(s)
    if not s:
        return []
    return [t.strip() for t in re.split(r"[；;]", s) if t.strip()]

MIXED_RE = re.compile(r"^(.*?)\s+up\s*/\s*(.*?)\s+down\s*\(", re.I)

def parse_direction(raw, taxa):
    """Return (direction, up_taxa, down_taxa) for taxa from one row."""
    raw = clean(raw)
    m = MIXED_RE.match(raw)
    if m:
        up = [t.strip() for t in re.split(r"[；;]", m.group(1)) if t.strip()]
        down = [t.strip() for t in re.split(r"[；;]", m.group(2)) if t.strip()]
        return "mixed", up, down
    if raw.lower() == "up":
        return "up", taxa, []
    if raw.lower() == "down":
        return "down", [], taxa
    return "unknown", [], []

# ---------------- entity tables ----------------
formulas = load("static__BROWSE_JSON__Formula.json")
herbs = load("static__BROWSE_JSON__Herb.json")
microbes = load("static__BROWSE_JSON__Microbe.json")

drug_rows = []
for r in formulas:
    drug_rows.append({
        "drug_id": clean(r.get("MicrobeTCM_ID")), "drug_type": "formula",
        "name": clean(r.get("Formula_Pinyin")), "chinese_name": clean(r.get("Formula_Chinese_Name")),
        "synonyms": clean(r.get("Formula_Pinyin")), "external_ids": "",
        "source_url": SRC + "static/BROWSE_JSON/Formula.json",
    })
for r in herbs:
    ext = {k: clean(r.get(k)) for k in ["TCMID_Id", "TCM-ID_Id", "TCMSP_Id", "HERBDB_Id"] if clean(r.get(k))}
    drug_rows.append({
        "drug_id": clean(r.get("MicrobeTCM_ID")), "drug_type": "herb",
        "name": clean(r.get("Pinyin_Name")), "chinese_name": clean(r.get("Chinese_Name")),
        "synonyms": " | ".join([clean(r.get(k)) for k in ["English_Name", "Latin_Name", "Alias"] if clean(r.get(k))]),
        "external_ids": json.dumps(ext, ensure_ascii=False),
        "source_url": SRC + "static/BROWSE_JSON/Herb.json",
    })
drug_df = pd.DataFrame(drug_rows)

microbe_rows = []
for r in microbes:
    microbe_rows.append({
        "microbe_id": clean(r.get("MicrobeTCM_ID")), "name": clean(r.get("English_Name")),
        "rank": clean(r.get("Rank")),
        "ncbi_taxonomy_id": clean(r.get("NCBI_Taxonomy")),
        "lpsn_id": clean(r.get("LPSN_ID")), "in_browse_table": 1,
        "source_url": SRC + "static/BROWSE_JSON/Microbe.json",
    })
microbe_df = pd.DataFrame(microbe_rows)

# ---------------- formula composition / ingredient-herb links ----------------
comp_rows = []
for r in formulas:
    fid = clean(r.get("MicrobeTCM_ID"))
    fs = clean(r.get("Formula_Pinyin"))
    pin = split_list(r.get("Components_of_Formula_Pinyin"))
    chi = split_list(r.get("Components_of_Formula_Chinese"))
    for i, h in enumerate(pin):
        comp_rows.append({"formula_id": fid, "formula_name": fs, "herb_name": h,
                          "chinese_with_dose": chi[i] if i < len(chi) else "",
                          "source_url": SRC + "static/BROWSE_JSON/Formula.json"})
pd.DataFrame(comp_rows).to_csv(OUT / "microbetcm_formula_composition.csv", index=False, encoding="utf-8-sig")

# ---------------- associations ----------------
validated = load("static__AllData.json")
forecast = load("static__Data_from_Forecast.json")

formula_id = {str(r["name"]).lower(): r["drug_id"] for _, r in drug_df[drug_df.drug_type == "formula"].iterrows()}
herb_id = {str(r["name"]).lower(): r["drug_id"] for _, r in drug_df[drug_df.drug_type == "herb"].iterrows()}
microbe_id = {str(r["name"]).lower(): r["microbe_id"] for _, r in microbe_df.iterrows()}
# alternative id lookup by Chinese name / synonym tokens
for _, r in drug_df.iterrows():
    for tok in split_list(r["synonyms"]) + split_list(r["chinese_name"]):
        if tok:
            formula_id.setdefault(tok.lower(), r["drug_id"])
            herb_id.setdefault(tok.lower(), r["drug_id"])

assoc = []
observed_microbes = set()
observed_ingredients = set()
ing_herb = []
for evidence_type, rows in [("validated", validated), ("forecast", forecast)]:
    for r in rows:
        dis = clean(r.get("Disease"))
        sample = clean(r.get("Sample"))
        method = clean(r.get("Method"))
        host = clean(r.get("Source"))
        pmid = clean(r.get("Reference_PMID"))
        year = clean(r.get("Published_Year"))
        ingredient_names = split_list(r.get("Ingredient"))
        herb_names = split_list(r.get("Herb"))
        formula_names = split_list(r.get("Formula"))
        for ing in ingredient_names:
            for h in herb_names:
                ing_herb.append({"ingredient_name": ing, "herb_name": h, "pmid": pmid,
                                 "source_url": SRC + "static/AllData.json"})
        # microbe taxa from all four taxonomy columns; direction applies uniformly
        taxa = []
        for rank, field in [("species", "Microbe"), ("phylum", "Phylum"),
                            ("family", "Family"), ("genus", "Genus")]:
            for t in split_list(r.get(field)):
                taxa.append((t, rank))
        raw_dir = clean(r.get("Correlation_with_microbe"))
        direction, up_taxa, down_taxa = parse_direction(raw_dir, [t for t, _ in taxa])
        if direction == "mixed":
            taxa = [(t, rank) for t, rank in taxa
                    if t in up_taxa or t in down_taxa]
        for t, rank in taxa:
            observed_microbes.add(t.lower())
        drugs = []
        for n in ingredient_names:
            drugs.append(("ingredient", n, "ING:" + re.sub(r"\W+", "_", n).strip("_")))
        for n in herb_names:
            drugs.append(("herb", n, herb_id.get(n.lower(), "")))
        for n in formula_names:
            drugs.append(("formula", n, formula_id.get(n.lower(), "")))
        for dtype, dname, did in drugs:
            if dtype == "ingredient":
                observed_ingredients.add(dname)
            for t, rank in taxa:
                if direction == "mixed":
                    d = "up" if t in up_taxa else "down"
                else:
                    d = direction
                assoc.append({
                    "drug_id": did, "drug_name": dname, "drug_type": dtype,
                    "microbe_id": microbe_id.get(t.lower(), ""), "microbe_name": t,
                    "taxon_rank": rank,
                    "abundance_direction": d,
                    "direction_raw": raw_dir,
                    "evidence_type": evidence_type,
                    "disease": dis, "sample": sample, "method": method, "host": host,
                    "pmid": pmid, "year": year,
                    "source_url": SRC + ("static/AllData.json" if evidence_type == "validated"
                                         else "static/Data_from_Forecast.json"),
                })

assoc_df = pd.DataFrame(assoc)
# stable association id after full deduplication
key_cols = ["drug_id", "drug_name", "drug_type", "microbe_id", "microbe_name",
            "taxon_rank", "abundance_direction", "evidence_type",
            "disease", "sample", "method", "host", "pmid", "year"]
assoc_df = assoc_df.drop_duplicates(subset=key_cols).reset_index(drop=True)
assoc_df.insert(0, "association_id", [f"MTCM_A{i:07d}" for i in range(len(assoc_df))])
assoc_df.to_csv(OUT / "microbetcm_drug_microbe_associations.csv", index=False, encoding="utf-8-sig")

# append observed ingredients and microbes not present in browse entity tables
extra_drugs = pd.DataFrame([{
    "drug_id": "ING:" + re.sub(r"\W+", "_", n).strip("_"), "drug_type": "ingredient",
    "name": n, "chinese_name": "", "synonyms": "", "external_ids": "",
    "source_url": SRC + "static/AllData.json",
} for n in sorted(observed_ingredients) if n])
drug_df = pd.concat([drug_df, extra_drugs], ignore_index=True).drop_duplicates(subset=["drug_id", "name"])
drug_df.to_csv(OUT / "microbetcm_drugs.csv", index=False, encoding="utf-8-sig")

extra_microbes = pd.DataFrame([{
    "microbe_id": "", "name": n, "rank": "", "ncbi_taxonomy_id": "", "lpsn_id": "",
    "in_browse_table": 0, "source_url": SRC + "static/AllData.json",
} for n in sorted(observed_microbes) if n and n not in microbe_id])
microbe_df = pd.concat([microbe_df, extra_microbes], ignore_index=True).drop_duplicates(subset=["name"])
microbe_df.to_csv(OUT / "microbetcm_microbes.csv", index=False, encoding="utf-8-sig")

pd.DataFrame(ing_herb).drop_duplicates().to_csv(OUT / "microbetcm_ingredient_herb.csv", index=False, encoding="utf-8-sig")

# convenient LWDH subset (public literature in MicrobeTCM; not in-house data)
lwdh_ids = set(clean(r.get("MicrobeTCM_ID")) for r in formulas
               if "Liuwei Dihuang" in clean(r.get("Formula_Pinyin"))
               or "六味地黄" in clean(r.get("Formula_Chinese_Name")))
lwdh_names = set(str(r["name"]) for _, r in drug_df.iterrows()
                 if str(r["drug_id"]) in lwdh_ids)
lwdh_sub = assoc_df[(assoc_df.drug_id.isin(lwdh_ids)) |
                    (assoc_df.drug_name.isin(lwdh_names))]
lwdh_sub.to_csv(OUT / "microbetcm_lwdh_associations.csv", index=False, encoding="utf-8-sig")

# compact unique-pair view: one row per drug-microbe-direction with evidence counts
pair_keys = ["drug_id", "drug_name", "drug_type", "microbe_id", "microbe_name",
             "taxon_rank", "abundance_direction"]
assoc_df["_validated"] = (assoc_df["evidence_type"] == "validated").astype(int)
assoc_df["_forecast"] = (assoc_df["evidence_type"] == "forecast").astype(int)
pair = (assoc_df.groupby(pair_keys, sort=False, observed=True)
        .agg(n_rows=("association_id", "size"),
             n_validated=("_validated", "sum"),
             n_forecast=("_forecast", "sum"))
        .reset_index().sort_values(["n_validated", "n_rows"], ascending=False))
pair.to_csv(OUT / "microbetcm_drug_microbe_pairs.csv", index=False, encoding="utf-8-sig")

card = pd.DataFrame([
    ["MicrobeTCM browse static JSON", SRC + "static/AllData.json", "validated drug-microbe evidence rows", len(validated), "证据层，不作监督标签"],
    ["MicrobeTCM forecast static JSON", SRC + "static/Data_from_Forecast.json", "predicted association rows", len(forecast), "预测层，与实验层分开"],
    ["drug entities", "BROWSE_JSON/Formula.json + Herb.json + Ingredient field", "formula/herb/ingredient", len(drug_df), "id 以 MT2/MT3/ING 开头"],
    ["microbe entities", "BROWSE_JSON/Microbe.json + observed taxa", "species/genus/family/phylum", len(microbe_df), "in_browse_table 区分是否有官方 ID"],
    ["drug-microbe associations", "parsed from both association tables", "deduped evidence rows", len(assoc_df), "本室实验数据 0 条"],
    ["unique drug-microbe pairs", "aggregated from deduped rows", "drug-microbe-direction pairs", len(pair), "含 validated/forecast 计数；PMID 见完整表"],
    ["LWDH subset", "public MicrobeTCM literature", "formula/herb-microbe", len(lwdh_sub), "仅公开文献，非本室 16S"],
], columns=["item", "source", "description", "n", "note"])
card.to_csv(OUT / "microbetcm_datasheet.csv", index=False, encoding="utf-8-sig")

print("drugs", len(drug_df), "microbes", len(microbe_df), "associations", len(assoc_df))
print("by evidence_type", assoc_df.evidence_type.value_counts().to_dict())
print("by drug_type", assoc_df.drug_type.value_counts().to_dict())
print("by direction", assoc_df.abundance_direction.value_counts().to_dict())
print("lwdh subset", len(lwdh_sub), "formula ids", sorted(lwdh_ids))
