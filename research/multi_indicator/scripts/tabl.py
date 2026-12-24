import pickle
from core import *
F=pickle.load(open("F.pkl","rb"));M=Mkt()
L=[("MACD","MACD5 黃金交叉"),("MACD","MACD5 上穿零軸"),("RSI","RSI14 上穿30"),("RSI","RSI14 上穿50"),("RSI","RSI 底背離"),("KD","KD 低檔交叉"),("均線","EMA20/50 交叉"),("均線","多頭排列回測EMA20"),("Supertrend","Supertrend 翻多"),("布林","布林下軌收回"),("VWAP","收上 VWAP"),("VWAP","守住 VWAP"),("開盤區間","收上 開盤15高"),("開盤區間","收上 開盤30高"),("SNR","收上 前日低"),("SNR","守住 前日高"),("SNR","收上 樞軸S1"),("SNR","守住 整百"),("SMC","SMC 結構突破BOS"),("SMC","SMC 轉向CHoCH"),("SMC","SMC FVG回測"),("SMC","SMC 訂單塊OB回測"),("SMC","SMC 掃5分擺動低收回"),("ICT","ICT 2022模型 掃低→轉向→FVG"),("ICT","ICT 銀彈 時段內FVG"),("ICT","ICT OTE回檔62-79%"),("ICT","ICT Judas 開盤假跌破"),("ICT","ICT SMT背離+收回"),("型態","吞噬K")]
print("| 類別 | 進場訊號（多空都做） | 2024～25 筆數 | 勝率 | 每筆 | 2026 勝率 | 每筆 |\n|---|---|---:|---:|---:|---:|---:|")
for g,n in L:
    a=np.flatnonzero(F[0][0][n]&(M.ent>=0)&(M.se==2));b=np.flatnonzero(F[1][0][n]&(M.ent>=0)&(M.se==2));I=np.r_[a,b];sd=np.r_[np.zeros(len(a),int),np.ones(len(b),int)];o=np.argsort(I,kind="stable");I,sd=I[o],sd[o];q=pick(I,sd,M.P,M.X,M.ent,M.key);p=M.P[sd[q],I[q]];k=M.key[I[q]];d=k<20260101
    print(f"| {g} | {n} | {d.sum()} | {100*(p[d]>0).mean():.1f}% | {p[d].mean():+.0f} | {100*(p[~d]>0).mean():.1f}% | {p[~d].mean():+.0f} |")
