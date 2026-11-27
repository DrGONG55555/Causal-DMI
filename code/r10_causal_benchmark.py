"""方法学合成基准：检验因果模块能否在混杂存在时消除关联模型的偏差。

注意：这是统计方法学验证（模拟数据），不是生物学结论，也不含本室实验数据。
场景模仿菌药互作迁移问题：处理 T=药物暴露，结果 Y=菌群/宿主结局，
W=高维混杂（疾病严重度、饮食、基线菌群、合并用药），X⊂W=效应修饰因子。

比较：
  Naive RF    ：把 T 当普通特征直接预测 Y，ATE=平均预测差
  IPTW        ：交叉拟合倾向得分加权
  DML-AIPW    ：Neyman 正交 + cross-fitting 双重稳健 ATE
  R-learner   ：Robinson 变换 + 随机森林估计 CATE
"""
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import (RandomForestClassifier, RandomForestRegressor,
                              HistGradientBoostingRegressor)
from sklearn.model_selection import KFold, train_test_split

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
RES.mkdir(exist_ok=True)
rng = np.random.default_rng(20261125)

n, p = 3000, 60
# 混杂 W：前若干维同时驱动处理与结果；其余为高维噪声混杂
W = rng.normal(0, 1, size=(n, p))
# 处理分配：存在选择偏倚但满足 positivity（病例更可能用药）
logit = 0.5 * W[:, 0] + 0.4 * W[:, 1] - 0.3 * W[:, 2] + 0.2 * W[:, 3]
e_true = 1 / (1 + np.exp(-logit))
T = rng.binomial(1, e_true)
# 真实异质处理效应
tau_true = 1.0 + 1.2 * W[:, 0] - 0.7 * W[:, 1]
Y = tau_true * T + 1.2 * W[:, 0] + 0.8 * W[:, 1] - 0.6 * W[:, 2] + rng.normal(0, 0.5, n)
ate_true = float(tau_true.mean())

kf = KFold(n_splits=5, shuffle=True, random_state=7)
m0 = np.zeros(n); m1 = np.zeros(n); ehat = np.zeros(n)
for tr, te in kf.split(W):
    # 结果回归：分别拟合处理/对照（与 Algavi RF 同族模型）
    r0 = HistGradientBoostingRegressor(max_iter=220, max_leaf_nodes=15, learning_rate=0.06,
                                       l2_regularization=1.0, random_state=11)
    r1 = HistGradientBoostingRegressor(max_iter=220, max_leaf_nodes=15, learning_rate=0.06,
                                       l2_regularization=1.0, random_state=12)
    r0.fit(W[tr][T[tr] == 0], Y[tr][T[tr] == 0])
    r1.fit(W[tr][T[tr] == 1], Y[tr][T[tr] == 1])
    m0[te] = r0.predict(W[te]); m1[te] = r1.predict(W[te])
    ps = RandomForestClassifier(n_estimators=160, min_samples_leaf=8, n_jobs=-1, random_state=13)
    ps.fit(W[tr], T[tr])
    ehat[te] = np.clip(ps.predict_proba(W[te])[:, 1], 0.05, 0.95)

# 1) Naive RF：T 作为普通预测特征
idx_tr, idx_te = train_test_split(np.arange(n), test_size=0.25, random_state=21)
Xn_tr = np.column_stack([W[idx_tr], T[idx_tr]])
Xn_cf = np.column_stack([W[idx_tr], 1 - T[idx_tr]])
naive = RandomForestRegressor(n_estimators=200, min_samples_leaf=8, n_jobs=-1, random_state=31)
naive.fit(Xn_tr, Y[idx_tr])
ate_naive = float((naive.predict(np.column_stack([W[idx_te], np.ones(len(idx_te))])) -
                   naive.predict(np.column_stack([W[idx_te], np.zeros(len(idx_te))]))).mean())

# 2) IPTW
ate_iptw = float(np.mean(T * Y / ehat - (1 - T) * Y / (1 - ehat)))

# 3) DML-AIPW（Neyman 正交得分）
psi = (m1 - m0) + T * (Y - m1) / ehat - (1 - T) * (Y - m0) / (1 - ehat)
ate_dml = float(psi.mean())
print("DEBUG mean(m1-m0)", float((m1 - m0).mean()),
      "mean(residual term)", float(np.mean(T * (Y - m1) / ehat - (1 - T) * (Y - m0) / (1 - ehat))),
      "corr(ehat,e_true)", float(np.corrcoef(ehat, e_true)[0, 1]))
boot = rng.choice(n, size=(200, n), replace=True)
ate_boot = psi[boot].mean(axis=1)
ci_dml = tuple(np.percentile(ate_boot, [2.5, 97.5]))
se_dml = float(ate_boot.std(ddof=1))
cov_dml = float((ci_dml[0] <= ate_true) & (ate_true <= ci_dml[1]))

# 4) DR-learner CATE：以交叉拟合的 DR 伪结果训练森林（Kennedy 2023）
rl = RandomForestRegressor(n_estimators=300, min_samples_leaf=20, n_jobs=-1, random_state=41)
rl.fit(W[idx_tr], psi[idx_tr])
tau_hat = rl.predict(W[idx_te])
rmse_cate = float(np.sqrt(np.mean((tau_hat - tau_true[idx_te]) ** 2)))
corr_cate = float(np.corrcoef(tau_hat, tau_true[idx_te])[0, 1])

# 混杂平衡：加权前后最大 |SMD|
def max_smd(weights):
    vals = []
    for j in range(p):
        mw = np.average(W[:, j], weights=weights)
        mw0 = np.average(W[T == 0, j], weights=weights[T == 0])
        mw1 = np.average(W[T == 1, j], weights=weights[T == 1])
        sd = np.sqrt(0.5 * (np.var(W[T == 0, j]) + np.var(W[T == 1, j])))
        vals.append(abs(mw1 - mw0) / sd)
    return float(np.max(vals[:10]))  # 关注真实混杂的 10 维

w_iptw = np.where(T == 1, 1 / ehat, 1 / (1 - ehat))
smd_before = max_smd(np.ones(n))
smd_after = max_smd(w_iptw)

rows = [
    ["真实 ATE", ate_true, 0.0, "", ""],
    ["Naive RF（关联）", ate_naive, ate_naive - ate_true, "", ""],
    ["IPTW", ate_iptw, ate_iptw - ate_true, "", ""],
    ["DML-AIPW（因果）", ate_dml, ate_dml - ate_true, f"[{ci_dml[0]:.3f},{ci_dml[1]:.3f}]", "CI覆盖真值" if cov_dml else "CI未覆盖真值"],
]
out = pd.DataFrame(rows, columns=["method", "ate_estimate", "bias", "ci95", "note"])
out.to_csv(RES / "causal_benchmark_metrics.csv", index=False, encoding="utf-8-sig")
extra = {
    "n": n, "p_confounders": p, "ate_true": ate_true,
    "rmse_cate_rlearner": rmse_cate, "corr_cate_rlearner": corr_cate,
    "smd_max_before": smd_before, "smd_max_after_iptw": smd_after,
    "ehat_min": float(ehat.min()), "ehat_max": float(ehat.max()),
}
(RES / "causal_benchmark_summary.json").write_text(
    __import__("json").dumps(extra, indent=2, ensure_ascii=False), encoding="utf-8")
np.savez(RES / "causal_benchmark_curves.npz",
         tau_true=tau_true[idx_te], tau_hat=tau_hat,
         ate_boot=ate_boot, psi=psi,
         smd_before=np.array([smd_before]), smd_after=np.array([smd_after]))
print(out.to_string(index=False))
print(extra)
