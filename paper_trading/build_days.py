"""Build the historical sample or enrich the checked-in sample without changing prices.

Full build expects the original research input files; see paper_trading/README.md.
"""
import argparse
import csv
from collections import defaultdict
from datetime import datetime, timedelta
import gzip
import io
import json
import math
from pathlib import Path
import re
import subprocess
import sys
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
NY = ZoneInfo("America/New_York")
V18 = "origin/claude/dreamy-lovelace-54nb9c"
CONFIRMED_KINDS = {"早盤夜低多", "亞洲前低多", "亞洲VAL多"}
CONTRACT = re.compile(r"^NQ[HMUZ][0-9]{2}$")


def eastern(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(NY)


def set_sources(day, dates, evening=None):
    day["sources"] = {"prior": dates[-1], "prior3": [dates[-3], dates[-1]],
                      "prior5": [dates[-5], dates[-1]]}
    if evening:
        day["sources"]["night"] = [evening, day["td"]]


def session_date(et):
    return (et + timedelta(hours=6)).date().isoformat()


def source_csv(branch, name):
    data = subprocess.check_output(["git", "show", branch + ":research/tradovate_port/" + name],
                                   cwd=REPO)
    return csv.DictReader(io.StringIO(gzip.decompress(data).decode("utf-8-sig")))


def enrich_existing(output, branch):
    days = json.loads(output.read_text(encoding="utf-8"))
    samples = {d["td"]: d for d in days}
    calendar = set()
    matching_codes = defaultdict(set)
    evenings = {}
    replay_bars = {td: {m+420: tuple(day["base"] + x/4 for x in (o,h,l,c))
                        for m,o,h,l,c,_ in day["bars"]} for td,day in samples.items()}
    for file in sorted((REPO / "data").glob("NQ_1m_*.csv.gz")):
        with gzip.open(file, "rt", encoding="utf-8-sig", newline="") as file_handle:
            for row in csv.DictReader(file_handle):
                td = row["trade_date"]
                calendar.add(td)
                if td not in samples:
                    continue
                et = eastern(row["timestamp_utc"])
                if et.date().isoformat() != td and et.hour >= 18:
                    evenings[td] = et.date().isoformat()
                minute = et.hour*60 + et.minute
                expected = replay_bars[td].get(minute)
                code = row["contract"]
                if et.date().isoformat() == td and expected and CONTRACT.fullmatch(code):
                    if expected == tuple(float(row[k]) for k in ("open","high","low","close")):
                        matching_codes[td].add(code)
    dates = sorted(calendar)
    for d in days:
        td = d["td"]
        if td in dates and dates.index(td) >= 5:
            i = dates.index(td)
            set_sources(d, dates[i-5:i], evenings.get(td))
        codes = matching_codes[td]
        if len(codes) == 1:
            d["contract"] = next(iter(codes))

    nq = defaultdict(list)
    es = defaultdict(list)
    for r in source_csv(branch, "tradovate_es_confirm.csv.gz"):
        et = eastern(r["entry_utc"])
        kind = r["kind"].removeprefix("ES確認")
        es[(session_date(et),kind)].append(et)
    for r in source_csv(branch, "tradovate_nq_trades.csv.gz"):
        et = eastern(r["entry_utc"])
        td = session_date(et)
        if td in samples:
            m = -1 if et.date().isoformat() != td else et.hour*60+et.minute
            nq[(td,r["kind"],int(r["dir"]),m,float(r["entry"]))].append((r,et))
    matches = 0
    total = 0
    for d in days:
        for s in d["sig"]:
            total += 1
            found = nq[(d["td"],s["kind"],s["dir"],s["m"],s["entry"])]
            if len(found) != 1:
                continue
            r, et = found[0]
            s["entryET"] = et.isoformat(timespec="minutes")
            if r["exit_utc"] and s["exit"] is not None and abs(float(r["exit"])-s["exit"]) < 1e-8:
                xt = eastern(r["exit_utc"])
                if xt.hour*60 + xt.minute == s["xm"]:
                    s["exitET"] = xt.isoformat(timespec="minutes")
            if s["kind"] in CONFIRMED_KINDS:
                # Use the source result only for the same archived NQ entry.
                synced = [t for t in es[(d["td"],s["kind"])] if t <= et]
                s["evidence"] = {"esConfirmed": bool(synced)}
                if synced:
                    s["evidence"]["esET"] = max(synced).isoformat(timespec="minutes")
            matches += 1
    output.write_text(json.dumps(days, ensure_ascii=False, separators=(",",":")) + "\n", encoding="utf-8")
    print(f"{len(days)} days; {sum('contract' in d for d in days)} verified contracts; "
          f"{matches}/{total} archived signal timestamps matched.")



def build_full(output):
    import numpy as np
    import pandas as pd
    rng=np.random.default_rng(20261126)
    d=pd.read_pickle("full_clean.pkl")
    b=pd.read_csv("tv/nq.csv.gz"); b["t"]=pd.to_datetime(b.timestamp_utc); et=b.t.dt.tz_convert("America/New_York")
    b["td"]=(et+pd.Timedelta(hours=6)).dt.strftime("%Y-%m-%d"); b["m"]=et.dt.hour*60+et.dt.minute; b["contract"]="NQZ26"
    d=pd.concat([d,b[b.t>d.t.max()]]).sort_values("t").reset_index(drop=True)
    vm=pd.read_csv("daily_vm.csv",index_col=0)
    ROLL={'2024-03-12','2024-06-18','2024-09-17','2024-12-17','2025-03-18','2025-06-17','2025-09-16','2025-12-16','2026-03-17','2026-06-16','2026-09-15'}
    def value_area(x,BIN=5.0,FR=0.7):
        prof={}
        for lo,hi,v in zip(x.low.values,x.high.values,x.volume.values):
            a=int(math.floor(lo/BIN)); bb=int(math.floor(hi/BIN)); nb=bb-a+1
            for k in range(a,bb+1): prof[k]=prof.get(k,0.0)+v/nb
        keys=sorted(prof); kmin,kmax=keys[0],keys[-1]; tot=sum(prof.values()); poc,pv=kmin,-1
        for k in keys:
            if prof[k]>pv: poc,pv=k,prof[k]
        lo=hi=poc; acc=pv
        while acc<FR*tot and (lo>kmin or hi<kmax):
            lv=prof.get(lo-1,-1.0); hv=prof.get(hi+1,-1.0)
            if hv>lv: hi+=1; acc+=max(0,hv)
            else: lo-=1; acc+=max(0,lv)
        return lo*BIN,poc*BIN,(hi+1)*BIN
    G={td:x for td,x in d.groupby("td",sort=True)}
    tds=[t for t in G if t in vm.index and not np.isnan(vm.loc[t,"adr10"])]
    # v18 signals
    sys.argv=["x","tv/nq_full_tr.csv","tv/es_full_tr.csv"]; ns={}; exec(open("tv/book6.py").read().split("if __name__")[0],ns)
    nA=ns["n"]; pA=ns["build"](nA)
    sys.argv=["x","tv/nq_tr.csv","tv/es_tr.csv"]; ns2={}; exec(open("tv/book6.py").read().split("if __name__")[0],ns2)
    nB=ns2["n"]; pB=ns2["build"](nB)
    n=pd.concat([nA[nA.date<"2026-11-25"],nB[nB.date=="2026-11-25"]]); p=pd.concat([pA[pA.date<"2026-11-25"],pB[pB.date=="2026-11-25"]])
    pkey=set(zip(p.date,p.kind,p.et.astype(str)))
    ok=[]
    for i,t in enumerate(tds):
        if i<6 or t in ROLL: continue
        x=G[t]; r=x[(x.m>=420)&(x.m<960)]
        if len(r)<480 or x.contract.iloc[-1]!=G[tds[i-1]].contract.iloc[-1]: continue
        ok.append(t)
    hv=[t for t in ok if vm.loc[t,"vm"]>=1.8]; nv=[t for t in ok if vm.loc[t,"vm"]<1.8]
    pick=sorted(set(rng.choice(hv,40,replace=False))|set(rng.choice(nv,80,replace=False)))
    days=[]
    for t in pick:
        i=tds.index(t); x=G[t]; prev=G[tds[i-1]]
        pr=prev[(prev.m>=570)&(prev.m<960)]
        val,poc,vah=value_area(pr)
        on=x[(x.m<570)|(x.m>=1080)]
        lows=[G[tds[j]].low.min() for j in range(i-5,i)]; highs=[G[tds[j]].high.max() for j in range(i-5,i)]
        r=x[(x.m>=420)&(x.m<960)]
        base=float(r.open.iloc[0])
        bars=[[int(mm-420),*[int(round((v-base)*4)) for v in (o,h,l,c)],int(vv)] for mm,o,h,l,c,vv in zip(r.m,r.open,r.high,r.low,r.close,r.volume)]
        s=n[n.date==t]; sig=[]
        for _,q in s.iterrows():
            e=q.et.tz_convert("America/New_York"); mm=e.hour*60+e.minute
            if e.strftime("%Y-%m-%d")!=t and mm>=1080: mm=-1   # previous evening
            xt=q.xt.tz_convert("America/New_York") if pd.notna(q.xt) else None
            inplan=(t,q.kind,str(q.et)) in pkey
            tier1=q.tier==1 or inplan
            sig.append(dict(m=int(mm),dir=int(q.dir),kind=str(q.kind),tier=int(q.tier),plan=bool(inplan),
                entryET=e.isoformat(timespec="minutes"),exitET=xt.isoformat(timespec="minutes") if xt is not None else None,
                evidence=({"esConfirmed":bool(q.esok),"esET":q.et_es.tz_convert("America/New_York").isoformat(timespec="minutes") if pd.notna(q.et_es) else None} if str(q.kind) in CONFIRMED_KINDS else {}),
                skip=("" if pd.isna(q.skipWhy) else str(q.skipWhy).strip('"')),entry=float(q.entry),
                tp=float(q.entry+q.dir*55) if tier1 else None,sl=float(q.entry-q.dir*145) if tier1 else None,
                xm=(xt.hour*60+xt.minute) if xt is not None else None,exit=None if pd.isna(q.exit) else float(q.exit),why=str(q.why),pnl=None if pd.isna(q.pnl) else float(q.pnl)))
        days.append(dict(td=t,base=base,vm=round(float(vm.loc[t,"vm"]),2),adr=round(float(vm.loc[t,"adr10"]),1),
            lv=dict(VAH=vah,POC=poc,VAL=val,PDH=float(pr.high.max()),PDL=float(pr.low.min()),PDC=float(pr.close.iloc[-1]),
                    ONH=float(on.high.max()),ONL=float(on.low.min()),H3=float(max(highs[-3:])),L3=float(min(lows[-3:])),H5=float(max(highs)),L5=float(min(lows))),
            bars=bars,sig=sig))
        contract=str(r.contract.iloc[0])
        if CONTRACT.fullmatch(contract) and r.contract.nunique()==1: days[-1]["contract"]=contract
        evening=on[on.m>=1080]
        start_date=evening.t.min().tz_convert("America/New_York").date().isoformat() if not evening.empty else None
        set_sources(days[-1],tds[i-5:i],start_date)
    output.write_text(json.dumps(days, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(len(days), "days; high volatility", sum(q["vm"] >= 1.8 for q in days))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--enrich-existing", action="store_true")
    parser.add_argument("--source-ref", default=V18)
    parser.add_argument("--output", type=Path, default=HERE / "days.json")
    args = parser.parse_args()
    if args.enrich_existing:
        enrich_existing(args.output, args.source_ref)
    else:
        build_full(args.output)
