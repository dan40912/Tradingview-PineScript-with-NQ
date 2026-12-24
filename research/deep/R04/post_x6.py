"""事後檢查 X6：是不是「國外 ETF 白天本來就跌＋訊號多半做空」造成的；是不是只是美國訊號的影子。"""
import io, contextlib, os
with contextlib.redirect_stdout(io.StringIO()): exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "daily4.py")).read().split("# X4\n")[0]); src = open(os.path.join(HERE, "daily4.py")).read(); exec(src[src.index("# X5、X6"):src.index("def x5(")]); exec(src[src.index("tn = rd("):src.index("st = {s: sig")])
J = {}; out = ["X6 事後檢查（基點；括號＝Newey-West t、天數）", "| 做法 | 全部 | ～2016 | 2017～ |", "|---|---:|---:|---:|"]
mu = {s: E[s][0].day[(S6[s][0] == 0) & E[s][0].ok].groupby(E[s][0].index[(S6[s][0] == 0) & E[s][0].ok] >= "2017").mean() for s in ETF}
def adj(s): d = E[s][0]; g = S6[s][0]; k = (g != 0) & d.ok; m = pd.Series(np.where(d.index >= "2017", mu[s].get(True, 0), mu[s].get(False, 0)), d.index); return (g * (d.day - m))[k].dropna()
out += ["非月底日子白天平均（～2016／2017～）：" + "、".join(f"{s} {mu[s].get(False, np.nan):+.0f}／{mu[s].get(True, np.nan):+.0f}" for s in ETF), ""]
R = [line("登記版", [x6(s) for s in ETF], 5), line("扣掉各 ETF 同一半平常日的白天平均", [adj(s) for s in ETF], 5), line("扣掉後、不含 NIFTYBEES 與 BOVA11", [adj(s) for s in ETF if s not in ("NIFTYBEES.NS", "BOVA11.SA")], 5)]
for n, l in (("歐洲", ETF[:4]), ("亞洲澳洲", ETF[4:11]), ("加拿大巴西", ETF[11:])): R.append(line(f"扣掉後 {n}", [adj(s) for s in l], 5))
spd = prep("SPY", "SPY")[0] if False else None; sp = rd("SPY_adj"); sp["day"] = (sp.close / sp.open - 1) * 1e4; usr = (us * sp.day)[us != 0]; dts = pool([adj(s) for s in ETF]).index
R += [line("SPY 自己，同一段日期（2008 起）", [usr[usr.index >= "2008"]], 5), line("改用美國訊號做國外 ETF（扣掉後）", [(lambda d, g, m: (g * (d.day - m))[(g != 0) & d.ok].dropna())(E[s][0], us.reindex(E[s][0].index).fillna(0), np.where(E[s][0].index >= "2017", mu[s].get(True, 0), mu[s].get(False, 0))) for s in ETF], 5)]
a = pool([adj(s) for s in ETF]); b = usr.reindex(a.index); c = pd.concat([a, b], axis=1).dropna(); R += ["", f"國外合併和 SPY 同一天策略報酬的相關 {np.corrcoef(c.iloc[:,0], c.iloc[:,1])[0,1]:.2f}（{len(c)} 天）"]
txt = out[:3][:1] + [out[-2], ""] + out[1:3] + R; open(os.path.join(HERE, "out_post_x6.md"), "w").write("\n".join(txt) + "\n"); print("\n".join(txt))
