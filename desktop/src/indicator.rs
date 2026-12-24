//! 指標「順勢多點」：價值區、前日高低、夜盤低、VWAP、波動、六個進場點與紙上 C1。
//! 和 tradovate/NQ_順勢多點_Tradovate.js 同一套規則，用 tests/parity.rs 對帳。
use crate::cal::*;
use std::collections::BTreeMap;

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Bar { pub ms: i64, pub o: f64, pub h: f64, pub l: f64, pub c: f64, pub v: f64 }

const NAN: f64 = f64::NAN;
#[derive(Clone, Copy)]
pub struct Levels { pub val: f64, pub poc: f64, pub vah: f64, pub pdh: f64, pub pdl: f64, pub vol: f64 }
struct Session { ymd: i64, hi: f64, lo: f64, last: i64 }
#[derive(Clone, Copy)]
pub struct Rth { pub open: f64, pub hi: f64, pub lo: f64 }
#[derive(Clone, Copy, Default)]
pub struct I2 { pub dir: i32, pub cnt: i32, pub done: bool }
#[derive(Clone, Default)]
pub struct DayState { pub rth: Option<Rth>, pub i2: I2, pub ref_hi: bool, pub ref_lo: bool, pub am: bool, c1: bool }
#[derive(Clone, Copy, Default)]
pub struct Asia { pub low: bool, pub val: bool }

/// 指標看到的一個點。tier：1＝I2／前高空／前低多，0＝要 ES 同步的多點，2＝C1（只紙上）
#[derive(Clone, Debug)]
pub struct Point { pub kind: &'static str, pub tier: i32, pub dir: i32, pub ms: i64, pub key: i64, pub pnl: Option<f64> }
struct Pending { kind: &'static str, tier: i32, dir: i32, dist: f64 }
struct C1 { at: usize, i: usize, dir: i32, entry: f64, stop: f64, best: f64, ymd: i64, last: f64 }

pub struct Indicator {
    es: bool,
    prof: BTreeMap<i64, f64>, pub in_rth: bool, ses: Option<Session>,
    pub val: f64, pub poc: f64, pub vah: f64, pub pdh: f64, pub pdl: f64,
    ranges: Vec<f64>, pub pv: f64, pub vv: f64, recent: Vec<(i64, f64)>,
    pub day: DayState, pub on_lo: f64, on_day: i64, pub as_hi: f64, pub as_lo: f64, pub asia: Option<Asia>,
    plan_key: i64, queue: Vec<Pending>, c1: Vec<C1>, pub log: Vec<Point>,
    pub es_ok: Vec<(&'static str, i64)>,
}

fn value_area(p: &BTreeMap<i64, f64>) -> Option<(f64, f64, f64)> {
    let (min, max) = (*p.keys().next()?, *p.keys().next_back()?);
    let (mut total, mut poc, mut pv) = (0.0, min, -1.0);
    for (k, v) in p { total += v; if *v > pv { pv = *v; poc = *k; } }
    let (mut lo, mut hi, mut acc) = (poc, poc, pv);
    while acc < 0.70 * total && (lo > min || hi < max) {
        let (lv, hv) = (p.get(&(lo - 1)).copied().unwrap_or(-1.0), p.get(&(hi + 1)).copied().unwrap_or(-1.0));
        if hv > lv { hi += 1; acc += hv.max(0.0); } else { lo -= 1; acc += lv.max(0.0); }
    }
    Some((lo as f64 * 5.0, poc as f64 * 5.0, (hi + 1) as f64 * 5.0))
}

impl Indicator {
    pub fn new(es: bool) -> Self {
        Self { es, prof: BTreeMap::new(), in_rth: false, ses: None, val: NAN, poc: NAN, vah: NAN, pdh: NAN, pdl: NAN, ranges: vec![], pv: 0.0, vv: 0.0, recent: vec![],
            day: DayState::default(), on_lo: NAN, on_day: 0, as_hi: NAN, as_lo: NAN, asia: None, plan_key: 0, queue: vec![], c1: vec![], log: vec![], es_ok: vec![] }
    }
    pub fn adr10(&self) -> f64 { let n = self.ranges.len(); if n < 10 { NAN } else { self.ranges[n - 10..].iter().sum::<f64>() / 10.0 } }
    pub fn levels(&self) -> Levels { Levels { val: self.val, poc: self.poc, vah: self.vah, pdh: self.pdh, pdl: self.pdl, vol: self.adr10() / 255.2 } }
    pub fn vwap(&self) -> f64 { if self.vv > 0.0 { self.pv / self.vv } else { NAN } }
    /// 最近 30 分鐘裡，相隔 5 根的最大漲跌
    pub fn shock(&self, now: i64) -> f64 {
        let w: Vec<f64> = self.recent.iter().filter(|x| x.0 >= now - 30 * MIN).map(|x| x.1).collect();
        w.iter().zip(w.iter().skip(5)).map(|(a, b)| (b - a).abs()).fold(0.0, f64::max)
    }

    /// 一根收盤的 1 分K
    pub fn step(&mut self, b: &Bar, i: usize) {
        let ((ymd, m), tk) = (et(b.ms), trade_key(b.ms));
        let (rth, i1) = ((570..=959).contains(&m), m - 570);
        if let (true, Some(s)) = (self.in_rth, &self.ses) {
            if !rth || ymd != s.ymd {
                if let Some((val, poc, vah)) = value_area(&self.prof) { (self.val, self.poc, self.vah) = (val, poc, vah); }
                (self.pdh, self.pdl) = (s.hi, s.lo);
                if s.last > 209 { self.ranges.push(s.hi - s.lo); } // 只算正常交易日
                self.prof.clear(); self.in_rth = false;
            }
        }
        self.plan_key = tk;
        if m >= 1080 && self.on_day != ymd {
            self.on_day = ymd; self.on_lo = b.l; self.as_hi = b.h; self.as_lo = b.l; self.asia = Some(Asia::default());
        } else {
            if !(570..1080).contains(&m) && !self.on_lo.is_nan() { self.on_lo = self.on_lo.min(b.l); }
            if (m >= 1080 || m <= 179) && !self.as_hi.is_nan() { self.as_hi = self.as_hi.max(b.h); self.as_lo = self.as_lo.min(b.l); }
        }
        if m == 570 { self.pv = 0.0; self.vv = 0.0; self.new_day(b, ymd); }
        self.manage_c1(b, i, m, ymd);
        if rth {
            if !self.in_rth { self.in_rth = true; self.ses = Some(Session { ymd, hi: b.h, lo: b.l, last: i1 }); }
            else if let Some(s) = &mut self.ses { s.hi = s.hi.max(b.h); s.lo = s.lo.min(b.l); s.last = i1; }
            let (a, z) = ((b.l / 5.0).floor() as i64, (b.h / 5.0).floor() as i64);
            for k in a..=z { *self.prof.entry(k).or_insert(0.0) += b.v / (z - a + 1) as f64; }
            if let Some(r) = &mut self.day.rth { if i1 <= 179 && m != 570 { r.hi = r.hi.max(b.h); r.lo = r.lo.min(b.l); } }
            self.signals_rth(i1, b);
        }
        if (m >= 1084 || m <= 119) && m % 5 == 4 { self.signals_asia(b); }
        if rth { self.pv += (b.h + b.l + b.c) / 3.0 * b.v; self.vv += b.v; }
        self.recent.push((b.ms, b.c)); if self.recent.len() > 30 { self.recent.remove(0); }
    }

    fn new_day(&mut self, b: &Bar, ymd: i64) {
        self.day = DayState::default();
        if us_holiday(ymd) { return; }
        self.day.rth = Some(Rth { open: b.o, hi: b.h, lo: b.l });
        self.day.i2.dir = if b.o > self.vah { -1 } else if b.o < self.val { 1 } else { 0 };
    }

    fn push(&mut self, kind: &'static str, tier: i32, dir: i32, dist: f64, ms: i64) {
        if !self.es { self.queue.push(Pending { kind, tier, dir, dist }); }
        else if tier == 0 { self.es_ok.push((kind, ms + MIN)); }
    }
    fn signals_rth(&mut self, i1: i64, b: &Bar) {
        let (c, Some(r)) = (b.c, self.day.rth) else { return };
        let ei = i1 + 1;
        if !(4..=119).contains(&i1) || i1 % 5 != 4 { return; }
        let ok = !(28..=32).contains(&ei); // 10:00 前後不進場
        if self.day.i2.dir != 0 && !self.day.i2.done {
            self.day.i2.cnt = if c >= self.val && c <= self.vah { self.day.i2.cnt + 1 } else { 0 };
            if self.day.i2.cnt >= 2 { self.day.i2.done = true; if ok { self.push("I2", 1, self.day.i2.dir, 0.0, b.ms); } }
        }
        if ok {
            if !self.day.ref_hi && r.hi > self.pdh && c < self.pdh { self.day.ref_hi = true; self.push("前高空", 1, -1, 0.0, b.ms); }
            if !self.day.ref_lo && r.lo < self.pdl && c > self.pdl { self.day.ref_lo = true; self.push("前低多", 1, 1, 0.0, b.ms); }
            if !self.day.am && r.lo < self.on_lo && c > self.on_lo { self.day.am = true; self.push("早盤夜低多", 0, 1, 0.0, b.ms); }
        }
        if i1 == 4 && !self.day.c1 { // C1：開盤 5 分鐘 ≥ 0.15×前 10 天振幅 → 順勢（只紙上）
            self.day.c1 = true;
            let (a, mv) = (self.adr10(), c - r.open);
            if mv.abs() >= 0.15 * a && mv != 0.0 { self.push("C1", 2, if mv > 0.0 { 1 } else { -1 }, (0.25 * a).clamp(10.0, 145.0), b.ms); }
        }
    }
    fn signals_asia(&mut self, b: &Bar) {
        let Some(mut a) = self.asia else { return };
        if self.as_hi.is_nan() || us_holiday(self.plan_key) { return; }
        if !a.low && self.as_lo < self.pdl && b.c > self.pdl { a.low = true; self.push("亞洲前低多", 0, 1, 0.0, b.ms); }
        if !a.val && self.as_lo < self.val && b.c > self.val { a.val = true; self.push("亞洲VAL多", 0, 1, 0.0, b.ms); }
        self.asia = Some(a);
    }

    /// 下一分鐘開盤：把剛成立的點記下來，回傳這一分鐘的新點
    pub fn enter(&mut self, ms: i64, price: f64, i: usize, key: i64) -> Vec<Point> {
        let q = std::mem::take(&mut self.queue);
        q.into_iter().map(|p| {
            if p.tier == 2 { self.c1.push(C1 { at: self.log.len(), i, dir: p.dir, entry: price, stop: price - p.dir as f64 * p.dist, best: 0.0, ymd: et(ms).0, last: price }); }
            let pt = Point { kind: p.kind, tier: p.tier, dir: p.dir, ms, key, pnl: None };
            self.log.push(pt.clone()); pt
        }).collect()
    }
    /// C1：停損 0.25×振幅，賺 100 點後移動停損 100，15:55 平倉；以 5 口 MNQ 計
    fn manage_c1(&mut self, b: &Bar, i: usize, m: i64, ymd: i64) {
        let mut done = vec![];
        for (n, t) in self.c1.iter_mut().enumerate() {
            let (long, d) = (t.dir == 1, t.dir as f64);
            let hit = if long { b.l <= t.stop } else { b.h >= t.stop };
            let exit = if ymd != t.ymd || !(570..=959).contains(&m) { Some(t.last) }
                else if hit { let gap = i > t.i && if long { b.o < t.stop } else { b.o > t.stop }; Some(if gap { b.o } else { t.stop }) }
                else if m >= 955 { Some(b.c) } else { None };
            if let Some(x) = exit { self.log[t.at].pnl = Some((d * (x - t.entry) * 20.0 - 48.0) * 0.5); done.push(n); continue; }
            t.last = b.c; t.best = t.best.max(if long { b.h - t.entry } else { t.entry - b.l });
            if t.best >= 100.0 { let ns = t.entry + d * (t.best - 100.0); if d * (ns - t.stop) > 0.0 { t.stop = ns; } }
        }
        for n in done.into_iter().rev() { self.c1.remove(n); }
    }
}
