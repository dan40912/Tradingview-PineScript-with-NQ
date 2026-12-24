"""X2：exam/exam.py 的三個主考，原封不動考 BTC（ES 位置放 ETH）和 ETH（ES 位置放 BTC）。用法：python x2.py BTC ETH"""
import os, sys, shutil, tempfile
from crypto import *
a, b = sys.argv[1:3]; setup(); t = tempfile.mkdtemp(); os.symlink(f"{CDIR}/{a}.npz", f"{t}/NQ.npz"); os.symlink(f"{CDIR}/{b}.npz", f"{t}/ES.npz")
src = open(os.path.join(HERE, "..", "exam", "exam.py")).read()
def sub(x, y):
    global src
    assert src.count(x) == 1, x; src = src.replace(x, y)
sub('a, b = norm("NQ"); norm("ES"); D.DATA, D.CACHE, D.FILES = tmp, tmp, ["all"]', f'a, b = "2017-08-17", "2023-12-29"; D.CACHE = "{t}"')     # 只換資料來源
sub("cost = 2.4 * F", "cost = np.full(len(F), 2.4)")                                                                                              # 成本固定占 ADR 的同樣比例
sys.argv = ["exam.py", t]; os.environ["OUT"] = t; ns = {"__name__": "exam", "__file__": os.path.join(HERE, "..", "exam", "exam.py")}; open(f"{t}/exam_k.py", "w").write(src); exec(compile(src, f"{t}/exam_k.py", "exec"), ns)
np.savez(os.path.join(D.W, "cache", f"x2_{a}.npz"), real=ns["real"], tot=ns["tot"], dates=ns["g"].dates[ns["days"]]); shutil.rmtree(t)
