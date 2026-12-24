"""紅隊共用：載入資料、事件、以「天」為單位的重抽樣。只讀 lib/deep.py，不改它。"""
import os, sys
W = os.environ["W"]
os.environ.setdefault("NUMBA_NUM_THREADS", "2")
os.environ.setdefault("NUMBA_CACHE_DIR", os.path.join(W, "cache", "nb_redteam"))
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "lib"))
import deep as D
IN = ["S1", "S2", "S3"]


def ev_load():
    ev = pd.read_csv(os.path.join(HERE, "..", "events.csv.gz"))
    ev["net"] = ev.pts - 2.4
    return ev


def boot(x, day, n=10000, seed=1, block=1):
    """以天（或連續 block 個交易日）為單位重抽，回傳每筆平均的分布。x 可以是多欄。"""
    x = np.asarray(x, float).reshape(len(day), -1)
    u, inv = np.unique(np.asarray(day), return_inverse=True)
    if block > 1:
        inv = inv // block
    m = inv.max() + 1
    s = np.zeros((m, x.shape[1])); np.add.at(s, inv, x)
    c = np.bincount(inv, minlength=m)
    rng = np.random.default_rng(seed)
    k = rng.integers(0, m, (n, m))
    return s[k].sum(1) / c[k].sum(1)[:, None]


def ci(b):
    return np.quantile(b, [.025, .975])


def md(name, lines):
    open(os.path.join(HERE, name), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))
