"""X2 主統計：BTC、ETH 合併。先跑 x2.py BTC ETH 與 x2.py ETH BTC。"""
from crypto import *
Z = [np.load(os.path.join(D.W, "cache", f"x2_{s}.npz")) for s in ("BTC", "ETH")]; out = ["BTC、ETH 合併；點數已縮放成 ADR 255；成本 2.4 點；t 以日期為群", "| 題 | 期間 | 筆數 | 勝率 | 每筆淨點（t） | 方向優勢（t） | 95% 區間 | 假價位平均（5%～95%） | p |", "|---|---|---:|---:|---:|---:|---|---|---:|"]; J = {}; R = {}
for nm, ks in (("六點合併", list(range(6))), ("I2 v1", [0]), ("順勢突破 IB30", [6])):
    x, n, d = [], [], []
    for z in Z:
        r = z["real"][:, ks]; m = r[..., 0] > 0; dd = np.repeat(z["dates"][:, None], len(ks), 1)[m]; x.append(r[..., 2][m]); n.append(r[..., 1][m] - 2.4); d.append(dd)
    x, n, d = map(np.concatenate, (x, n, d)); s = sum(z["tot"][:, ks].sum(1) for z in Z); v = s[:, 2] / s[:, 0]; p = (1 + (v[1:] >= v[0]).sum()) / len(v); h = []
    for lab, k in (("**全部（主）**", np.ones(len(x), bool)), ("2017～2020", d < "2021"), ("2021～2023", d >= "2021")):
        t = D.tday(x[k], d[k]); m = x[k].mean(); h.append(m); out.append(f"| {nm} | {lab} | {k.sum()} | {(n[k] > 0).mean()*100:.0f}% | {n[k].mean():+.1f}（{D.tday(n[k], d[k]):.2f}） | {m:+.1f}（{t:.2f}） | {m-1.96*m/t:+.1f}～{m+1.96*m/t:+.1f} | " + (f"{v[1:].mean():+.1f}（{np.quantile(v[1:],.05):+.1f}～{np.quantile(v[1:],.95):+.1f}） | {p:.3f} |" if lab[0] == "*" else " | |"))
    t = D.tday(x, d); m = x.mean(); same = h[1] * h[2] > 0; J[nm] = "支持" if t >= 3 and p <= .002 and same and n.mean() > 0 else "弱支持" if t >= 2 and p <= .05 and same else "不支持" if m <= 0 or (t < 2 and m + 1.96 * m / t < 5) else "看不出來"; R[nm] = (m, m / t)
out += ["", "判定：" + "、".join(f"{k} {v}" for k, v in J.items())]; np.save(os.path.join(D.W, "cache", "x2_pool.npy"), np.array(list(R.values()))); open(os.path.join(HERE, "out_x2.md"), "w").write("\n".join(out) + "\n"); print("\n".join(out))
