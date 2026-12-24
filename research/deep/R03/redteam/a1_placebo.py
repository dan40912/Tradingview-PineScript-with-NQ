"""攻擊 1：是不是一般的短線反轉。假月底（把「月底」平移 k 個交易日）、只看股票、迴歸。"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rt3 import *
import statsmodels.api as sm
out = ["## 重跑", "", "V1a " + "；".join(f"{a} {fm(v1a()[0], s)}" for a, s in (("1999～2023", MAIN), ("前半", H1), ("後半", H2), ("2024～26-11", NEW)))]
b, _ = v1b(); out += ["", "V1b " + "；".join(f"{a} {fm(b, s)}" for a, s in (("1999～2023", MAIN), ("前半", H1), ("後半", H2), ("2024～26-11", NEW)))]
out += ["", "## 假月底：假的月份在「當月第 k 個交易日收盤」結束，規則完全相同（重設、累積約一個月、做最後 5 天）", "", "| 假月底結束在 | 做的日子 | 1999～2023 | 前半 | 後半 |", "|---|---|---:|---:|---:|"]
def shift(k):                                              # k>0：當月第 k 天收盤；k<=0：月底前 |k| 天收盤
    end = (fst == k) if k > 0 else (lst == 1 - k); reset = np.r_[True, end[:-1]]; d = drift(reset); w = np.zeros(n)
    for i in np.where(end)[0]: w[max(0, i - 4):i + 1] = 1
    return np.where(w > 0, -np.sign(d), 0)
A = {}
for k in list(range(-5, 16)):
    s = shift(k); x, g, _ = st(s); A[k] = (x.mean(), cl(x, g)); nm = "**真月底**" if k == 0 else (f"第 {k} 天" if k > 0 else f"月底前 {-k} 天"); dd = "倒數 5～1" if k == 0 else (f"第 {k-4}～{k} 天" if k >= 5 else (f"跨月，到第 {k} 天" if k > 0 else f"倒數 {5-k}～{1-k}"))
    if k in (-5, -3, -1, 0, 1, 2, 3, 5, 7, 10, 12, 15): out.append(f"| {nm} | {dd} | {fm(s)} | {st(s, H1)[0].mean():+.1f} | {st(s, H2)[0].mean():+.1f} |")
o = [v[0] for k, v in A.items() if k >= 5 or k == 0]; out += ["", f"不重疊於真月底的 11 個假月底（第 5～15 天）：平均 {np.mean([A[k][0] for k in range(5, 16)]):+.1f}，範圍 {min(A[k][0] for k in range(5, 16)):+.1f}～{max(A[k][0] for k in range(5, 16)):+.1f}；真月底 {A[0][0]:+.1f}，贏過 {sum(A[0][0] > A[k][0] for k in range(5, 16))}/11"]
# 只用股票、只用債券
out += ["", "## 訊號換成別的，日子一樣是每月最後 5 天", "", "| 訊號（都反著做） | 1999～2023 | 前半 | 後半 |", "|---|---:|---:|---:|"]
cs = np.log1p(rs).cumsum(); cb = np.log1p(RB).cumsum(); base = np.zeros(n, int); b0 = 0
for i in range(n):
    if fst[i] == 1: b0 = i
    base[i] = b0
at = lambda c, i: np.where(i > 0, c[np.maximum(i - 1, 0)], 0)
ms, mb = at(cs, np.arange(n)) - at(cs, base), at(cb, np.arange(n)) - at(cb, base)
def past(L): j = np.arange(n); return np.where(j > L, at(cs, j) - at(cs, np.maximum(j - L, 0)), 0)
E = lst <= 5; T = {"股減債（登記版）": v1a()[0], "只看股票本月漲跌": np.where(E, -np.sign(ms), 0), "債券本月漲跌（跌 → 做空股票）": np.where(E, np.sign(mb), 0), "股票過去 1 天": np.where(E, -np.sign(past(1)), 0), "股票過去 5 天": np.where(E, -np.sign(past(5)), 0), "股票過去 21 天": np.where(E, -np.sign(past(21)), 0)}
for k, s in T.items(): out.append(f"| {k} | {fm(s)} | {st(s, H1)[0].mean():+.1f} | {st(s, H2)[0].mean():+.1f} |")
s0, s1 = T["股減債（登記版）"], T["只看股票本月漲跌"]; q = E & MAIN; same = q & (s0 == s1); dif = q & (s0 == -s1) & (s0 != 0)
out += ["", f"兩種訊號同方向 {same.sum()} 天：{(s0*DAY)[same].mean():+.1f}；方向不同 {dif.sum()} 天，照登記版做：{(s0*DAY)[dif].mean():+.1f}（t {cl((s0*DAY)[dif], mon[dif]):.2f}）"]
# 迴歸（以月叢集）
def reg(sel, X, nm):
    D = pd.DataFrame(X)[sel]; sd = D.std(); m = sm.OLS(DAY[sel], sm.add_constant(D / sd)).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(mon[sel])[0]}); return f"| {nm} | {int(m.nobs)} | " + "、".join(f"{k} {m.params[k]:+.1f}（{m.tvalues[k]:.1f}）" for k in D) + f" | {100*m.rsquared:.2f}% |"
out += ["", "## 迴歸（白天報酬；係數＝該變數每多 1 個標準差，今天白天多幾基點；括號＝以月叢集的 t）", "", "| 日子 | 天數 | 係數 | R² |", "|---|---:|---|---:|"]
X0 = {"股本月": ms, "債本月": mb}; X1 = {**X0, "股過去1天": past(1), "股過去5天": past(5)}; sgn = {"登記版訊號方向": v1a()[0] * 1.0, "股本月": ms, "股過去1天": past(1), "股過去5天": past(5)}
out += [reg(q, X0, "月底 5 天"), reg(q, X1, "月底 5 天"), reg(q, sgn, "月底 5 天"), reg((~E) & (fst > 5) & MAIN, X1, "非月底（第 6 天～倒數第 6 天）")]
r5 = -np.sign(past(5)); I = E * 1.0; al = MAIN & (fst > 5); out += [reg(al, {"月底": I, "股減債": drift(fst == 1), "股減債×月底": drift(fst == 1) * I, "過去1天": past(1), "過去5天": past(5)}, "全部（第 6 天起）")]
save("out_a1.md", out)
