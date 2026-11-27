"""语义对齐模型 v2：任务从"体外生长抑制"改为"体内丰度变化方向(up/down)"预测。
标签来自 MicrobeTCM 体内方向证据；LWDH 方剂层全部排除训练，
用六味组成药材的药材层证据外推预测 LWDH，作为严格的"留方剂/成分外推"盲测。
关键修正：用 5 折交叉拟合 SVD 隐向量，避免用同一矩阵重构同一标签的目标泄漏；
去除 purity 特征（它直接编码标签确定性）。任务1 数据全程不参与训练。
"""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from sklearn.decomposition import TruncatedSVD
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.model_selection import train_test_split, KFold
from sklearn.metrics import roc_auc_score, average_precision_score, accuracy_score

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "external_db" / "microbetcm_clean"
RES = ROOT / "results"
RES.mkdir(exist_ok=True)

LW_HERBS = ["Shudihuang", "Shanzhuyu", "Shanyao", "Zexie", "Fuling", "Mudanpi"]
LW_DOSE = {"Shudihuang": 8, "Shanzhuyu": 5, "Shanyao": 5, "Zexie": 4, "Fuling": 4, "Mudanpi": 4}

# ---------- 1. 聚合 (drug, microbe) -> 主导方向 ----------
raw = pd.read_csv(CLEAN / "microbetcm_drug_microbe_pairs.csv", dtype=str, keep_default_na=False)
raw["n_validated"] = pd.to_numeric(raw["n_validated"], errors="coerce").fillna(0).astype(int)
d = raw[(raw["n_validated"] > 0) & (raw["abundance_direction"].isin(["up", "down"]))].copy()

def _agg(g):
    return pd.Series({
        "n_up": int(g.loc[g.abundance_direction == "up", "n_validated"].sum()),
        "n_down": int(g.loc[g.abundance_direction == "down", "n_validated"].sum()),
        "drug_name": g["drug_name"].iloc[0], "drug_type": g["drug_type"].iloc[0],
        "microbe_name": g["microbe_name"].iloc[0], "rank": g["taxon_rank"].iloc[0]})

agg = d.groupby(["drug_id", "microbe_id"], sort=False).apply(_agg, include_groups=False).reset_index()
agg = agg[agg.n_up != agg.n_down].copy()
agg["y"] = (agg.n_up > agg.n_down).astype(int)
agg["evidence"] = agg.n_up + agg.n_down
print(f"aggregated pairs: {len(agg)} (up={int(agg.y.sum())}, down={int((1-agg.y).sum())})")

# ---------- 2. 排除 LWDH 方剂层 ----------
is_lw_formula = agg["drug_type"].eq("formula") & agg["drug_name"].str.contains(
    "Liuwei Dihuang|LiuweiDihuang|LW-AFC", case=False, na=False, regex=True)
lw_excluded = agg[is_lw_formula].copy()
train = agg[~is_lw_formula].copy()
print(f"LWDH formula pairs excluded: {len(lw_excluded)}; train pairs: {len(train)}")

# ---------- 3. signed 稀疏矩阵 ----------
drugs = pd.Index(sorted(train.drug_id.unique()), name="drug_id")
microbes = pd.Index(sorted(train.microbe_id.unique()), name="microbe_id")
di = {x: i for i, x in enumerate(drugs)}
mi = {x: i for i, x in enumerate(microbes)}
ri = train.drug_id.map(di).to_numpy()
ci = train.microbe_id.map(mi).to_numpy()
vals = np.where(train.y.to_numpy() == 1, 1, -1) * np.log1p(train.evidence.to_numpy())
X = csr_matrix((vals, (ri, ci)), shape=(len(drugs), len(microbes)))

K = 60
svd_full = TruncatedSVD(n_components=K, random_state=2026)
U_full = svd_full.fit_transform(X)
V_full = svd_full.components_.T
drug_emb_full = pd.DataFrame(U_full, index=drugs, columns=[f"d{k}" for k in range(K)])
mic_emb_full = pd.DataFrame(V_full, index=microbes, columns=[f"m{k}" for k in range(K)])
microbe_meta = dict(zip(train.microbe_id, train["rank"]))
microbe_names = dict(zip(train.microbe_id, train.microbe_name))
print(f"full SVD explained_var={svd_full.explained_variance_ratio_.sum():.3f}")

# ---------- 4. 5 折交叉拟合隐向量（避免重构泄漏） ----------
DE_cf = np.zeros((len(train), K))
ME_cf = np.zeros((len(train), K))
kf = KFold(n_splits=5, shuffle=True, random_state=2026)
for fold, (_, te_idx) in enumerate(kf.split(train)):
    Xf = X.copy()
    Xf[ri[te_idx], ci[te_idx]] = 0.0     # 清除测试 pair 的标签
    svd_f = TruncatedSVD(n_components=K, random_state=2026).fit(Xf)
    Uf = svd_f.transform(Xf)
    Vf = svd_f.components_.T
    DE_cf[te_idx] = Uf[ri[te_idx]]
    ME_cf[te_idx] = Vf[ci[te_idx]]
    print(f"  fold {fold+1} done")
print("cross-fitted embeddings ready")

rank_dummy = pd.get_dummies(train["rank"], prefix="rank").astype(float)
rank_cols = list(rank_dummy.columns)
RANK_INDEX = {c.replace("rank_", ""): i for i, c in enumerate(rank_cols)}
ev_log = np.log1p(train.evidence.to_numpy())[:, None]
inter = DE_cf * ME_cf
cos = (DE_cf * ME_cf).sum(1) / (np.linalg.norm(DE_cf, axis=1) * np.linalg.norm(ME_cf, axis=1) + 1e-9)
feat = np.hstack([DE_cf, ME_cf, inter, cos[:, None], ev_log, rank_dummy.to_numpy()])
y = train.y.to_numpy()
print(f"feature matrix {feat.shape}")

# ---------- 5. 三种场景评估 ----------
def evaluate(mask_tr, mask_te, tag):
    clf = HistGradientBoostingClassifier(max_iter=150, learning_rate=0.06,
                                         max_leaf_nodes=15, l2_regularization=1.0,
                                         random_state=2026)
    clf.fit(feat[mask_tr], y[mask_tr])
    prob = clf.predict_proba(feat[mask_te])[:, 1]
    return {
        "scenario": tag, "n_train": int(mask_tr.sum()), "n_test": int(mask_te.sum()),
        "roc_auc": roc_auc_score(y[mask_te], prob),
        "pr_auc": average_precision_score(y[mask_te], prob),
        "accuracy": accuracy_score(y[mask_te], prob >= 0.5)}

metrics = []
idx = np.arange(len(train))
itr, ite = train_test_split(idx, test_size=0.2, random_state=2026, stratify=y)
metrics.append(evaluate(np.isin(idx, itr), np.isin(idx, ite), "随机划分"))
mg = train.microbe_id.value_counts()
test_microbes = set(mg.index[:max(1, int(len(mg) * 0.10))])
mask_te = train.microbe_id.isin(test_microbes).to_numpy()
metrics.append(evaluate(~mask_te, mask_te, "留一菌种（10%菌）"))
dg = train.drug_id.value_counts()
test_drugs = set(dg.index[:max(1, int(len(dg) * 0.10))])
mask_te2 = train.drug_id.isin(test_drugs).to_numpy()
metrics.append(evaluate(~mask_te2, mask_te2, "留一药物（10%药）"))
met_df = pd.DataFrame(metrics)
met_df.to_csv(RES / "v4_direction_metrics.csv", index=False, encoding="utf-8-sig")
print(met_df.to_string(index=False))

# 用全量数据训练最终模型（供 LWDH 盲测）
clf_final = HistGradientBoostingClassifier(max_iter=150, learning_rate=0.06,
                                           max_leaf_nodes=15, l2_regularization=1.0,
                                           random_state=2026).fit(feat, y)

# ---------- 6. LWDH 六味药材外推盲测 ----------
herb_rows = agg[agg.drug_name.isin(LW_HERBS) & agg.drug_type.eq("herb")]
herb_embs = {}
for h in LW_HERBS:
    sub = herb_rows[herb_rows.drug_name == h]
    ids = [x for x in sub.drug_id.unique() if x in drug_emb_full.index]
    if ids:
        herb_embs[h] = drug_emb_full.loc[ids].mean(axis=0).to_numpy()
w = np.array([LW_DOSE[h] for h in herb_embs], dtype=float)
w /= w.sum()
lw_emb = np.average(np.array([herb_embs[h] for h in herb_embs]), axis=0, weights=w)
print(f"LWDH reconstructed from {len(herb_embs)} herbs: {list(herb_embs)}")

lw_preds = []
for mid, rank in microbe_meta.items():
    mname = microbe_names.get(mid, str(mid))
    ME1 = mic_emb_full.loc[mid].to_numpy()
    inter1 = lw_emb * ME1
    cos1 = float(np.dot(lw_emb, ME1) / (np.linalg.norm(lw_emb) * np.linalg.norm(ME1) + 1e-9))
    rd = np.zeros(len(rank_cols))
    rd[RANK_INDEX.get(str(rank), 1)] = 1.0
    feat1 = np.hstack([lw_emb, ME1, inter1, [cos1], [np.log1p(50)], rd])
    assert feat1.shape[0] == feat.shape[1]
    prob = clf_final.predict_proba(feat1.reshape(1, -1))[:, 1][0]
    lw_preds.append({"microbe_id": mid, "microbe_name": mname, "rank": rank,
                     "p_up": prob, "direction": "up" if prob >= 0.5 else "down"})
lw_df = pd.DataFrame(lw_preds).sort_values("p_up", ascending=False)
lw_df.to_csv(RES / "v4_lwdh_direction_prediction.csv", index=False, encoding="utf-8-sig")
print("LWDH top20 up:")
print(lw_df.head(20).to_string(index=False))
print("LWDH bottom15 down:")
print(lw_df.tail(15).to_string(index=False))

summary = {
    "n_agg_pairs": int(len(agg)), "n_train_pairs": int(len(train)),
    "n_lw_formula_excluded": int(len(lw_excluded)),
    "n_drugs": int(len(drugs)), "n_microbes": int(len(microbes)),
    "svd_k": K, "svd_explained_var": float(svd_full.explained_variance_ratio_.sum()),
    "n_herbs_used": len(herb_embs), "cross_fitting": "5-fold SVD out-of-fold embeddings",
    "note": "LWDH 方剂层全部排除；六味药材外推；任务1 数据未参与训练。"}
(RES / "v4_pipeline_summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False), encoding="utf-8")
print("saved v4 results")
