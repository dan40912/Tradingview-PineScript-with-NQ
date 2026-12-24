//! 每根 K 棒更新後的完整狀態（給右邊面板和 AI 用）。只判斷，不送單。
use crate::{cal::*, engine::*, indicator::*};
use serde::{Deserialize, Serialize};

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(default, rename_all = "camelCase")]
pub struct Acct { pub start_key: i64, pub eq: f64, pub pk: f64, pub base: f64, pub resumes: Vec<i64> }
impl Default for Acct { fn default() -> Self { Self { start_key: 0, eq: 0.0, pk: 0.0, base: 4.0, resumes: vec![] } } }

#[derive(Clone, Debug, Serialize)]
pub struct Watch { pub kind: &'static str, pub dir: i32, pub level: Option<f64>, pub dist: Option<f64>, pub state: &'static str, pub text: String }
#[derive(Clone, Debug, Serialize)]
pub struct Head { pub side: i32, #[serde(skip_serializing_if = "Option::is_none")] pub lean: Option<i32>, pub title: String, pub text: String }
#[derive(Clone, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Card {
    pub id: String, pub key: i64, pub ms: i64, pub kind: &'static str, pub dir: i32, pub qty: i32, pub sym: String, #[serde(rename = "ref")] pub entry: f64, pub tp: f64, pub sl: f64, pub deadline: i64,
    pub take: bool, pub halted: String, pub why: String, pub no: String, pub exit: Option<f64>, pub exit_ms: Option<i64>, pub result: &'static str, pub pts: Option<f64>, pub usd: Option<f64>,
    #[serde(skip_serializing_if = "Option::is_none")] pub now_pts: Option<f64>,
}
#[derive(Clone, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Lv { pub vah: f64, pub poc: f64, pub val: f64, pub pdh: f64, pub pdl: f64, pub on_lo: f64, pub vwap: f64, pub vol: f64 }
#[derive(Clone, Debug, Serialize)]
pub struct Size { pub qty: i32, pub note: String, pub base: f64 }
#[derive(Clone, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Account { pub eq: f64, pub pk: f64, pub start_eq: f64, pub goal: f64, pub cushion: f64, pub left: f64, pub day_used: f64, pub day_limit: f64, pub start_key: i64 }
#[derive(Clone, Debug, Serialize)]
pub struct C1Stat { pub n: usize, pub win: usize, pub usd: f64 }
#[derive(Clone, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct State {
    pub bar_ms: i64, pub price: f64, pub contract: String, pub sym: String, pub day: i64, pub open: Option<f64>, pub plan: String, pub head: Head, pub watch: Vec<Watch>, pub levels: Lv, pub size: Size,
    pub positions: Vec<Card>, pub today: Vec<Card>, pub trades: Vec<Card>, pub halted: String, pub account: Account, pub c1: C1Stat,
    pub now: i64, pub mode: &'static str, pub waiting: usize, pub err: String,
}

pub struct Advisor { pub e: Engine, start_eq: f64, resumes: Vec<i64>, day: i64, plan: String, open: Option<f64>, log: Vec<Decision>, trades: Vec<Decision>, pub last: Option<Bar> }

impl Advisor {
    pub fn new(acct: &Acct) -> Self {
        let mut e = Engine::new(Cfg { base_contracts: acct.base, ..Cfg::default() });
        (e.start_key, e.eq, e.pk) = (acct.start_key, acct.eq, acct.pk.max(acct.eq));
        let mut resumes = acct.resumes.clone(); resumes.sort();
        Self { e, start_eq: acct.eq, resumes, day: 0, plan: String::new(), open: None, log: vec![], trades: vec![], last: None }
    }
    pub fn es(&mut self, b: &Bar) { self.e.close_es(b); }
    /// 一根收完的 NQ 1 分K：先結算持倉，再更新指標，再判斷下一分鐘。回傳新訊號
    pub fn nq(&mut self, b: &Bar) -> Vec<Decision> {
        while self.resumes.first().is_some_and(|r| *r <= b.ms) { self.resumes.remove(0); self.e.resume(); }
        let k = trade_key(b.ms);
        if k != self.day { self.day = k; self.plan.clear(); self.open = None; self.log.clear(); }
        for d in self.e.settle(b) {
            if let Some(x) = self.log.iter_mut().find(|x| x.id == d.id) { *x = d.clone(); }
            if d.key >= self.e.start_key { self.trades.push(d); }
        }
        self.e.close_nq(b); self.last = Some(*b);
        if et(b.ms).1 == 570 { self.open = Some(b.o); self.plan = self.e.day_plan(b.o); }
        let ds = self.e.open_bar(b.ms + MIN, b.c);
        self.log.extend(ds.iter().cloned());
        ds.into_iter().filter(|d| d.take && d.halted.is_empty() && d.key >= self.e.start_key).collect()
    }

    /// 六個點的狀態：off 時段外｜wait 等待｜armed 已掃過、等收回｜done 今天已出現過｜skip 今天不做
    fn watch(&self, last: &Bar) -> Vec<Watch> {
        let (c, l, px, m) = (&self.e.nq, self.e.nq.levels(), last.c, et(last.ms + MIN).1);
        let vw = c.vwap();
        let rth = (570..=690).contains(&m) && c.in_rth && c.day.rth.is_some();
        let asia = if (m >= 1080 || m <= 120) && !c.as_hi.is_nan() { c.asia } else { None };
        let row = |kind, dir, level: f64, state, text: String| Watch { kind, dir, level: (!level.is_nan()).then_some(level), dist: (!level.is_nan()).then_some(px - level), state, text };
        let sweep = |kind, dir: i32, level: f64, on: Option<(bool, bool)>, off: &str, extra: String| {
            let Some((swept, fired)) = on else { return row(kind, dir, level, "off", off.into()) };
            if fired { return row(kind, dir, level, "done", "今天已經出現過".into()); }
            if let Some(x) = extra.strip_prefix('✗') { return row(kind, dir, level, "skip", x.into()); }
            let verb = if dir > 0 { "跌破" } else { "突破" };
            if swept { row(kind, dir, level, "armed", format!("已{verb}，等 5 分K 收回 {} {}{extra}", n0(level), if dir > 0 { "之上" } else { "之下" })) } else { row(kind, dir, level, "wait", format!("等{verb} {}{extra}", n0(level))) }
        };
        let over = m > 690 && m < 1080;
        let late = if over { "今天的進場時段已結束" } else { "09:35～11:30 才看" };
        let mut out = vec![];
        let i2 = c.day.i2;
        let edge = |d: i32| if d > 0 { l.val } else { l.vah };
        out.push(if !rth { let d = if px > l.vah { -1 } else if px < l.val { 1 } else { 0 }; row("I2", d, if d == 0 { f64::NAN } else { edge(d) }, "off", if over { late.into() } else { "09:30 開盤位置決定方向".into() }) }
            else if i2.done { row("I2", i2.dir, edge(i2.dir), "done", "今天已經出現過".into()) }
            else if i2.dir == 0 { row("I2", 0, f64::NAN, "skip", "開在價值區內，今天不做".into()) }
            else { row("I2", i2.dir, edge(i2.dir), if i2.cnt > 0 { "armed" } else { "wait" }, format!("等 5 分K 連續 2 根收回價值區（{}/2）", i2.cnt)) });
        let r = c.day.rth.unwrap_or(Rth { open: f64::NAN, hi: f64::NAN, lo: f64::NAN });
        let tr = |d: i32| if !rth || vw.is_nan() || (if d > 0 { px > vw } else { px < vw }) { String::new() } else { format!("；現在在 VWAP {}，逆勢不做", if d > 0 { "之下" } else { "之上" }) };
        let on = |s: bool, f: bool| rth.then_some((s, f));
        out.push(sweep("前高空", -1, l.pdh, on(r.hi > l.pdh, c.day.ref_hi), late, tr(-1)));
        out.push(sweep("前低多", 1, l.pdl, on(r.lo < l.pdl, c.day.ref_lo), late, tr(1)));
        out.push(sweep("早盤夜低多", 1, if rth { c.on_lo } else { f64::NAN }, on(r.lo < c.on_lo, c.day.am), late, if l.vol >= 1.2 { "；要 ES 同步".into() } else { format!("✗波動 {} 倍，不到 1.2 倍", n1(l.vol)) }));
        let used = || if self.e.day.asia { "✗今晚已經做過一筆亞洲多".to_string() } else { "；要 ES 同步".into() };
        out.push(sweep("亞洲前低多", 1, l.pdl, asia.map(|a| (c.as_lo < l.pdl, a.low)), "美東 18:05～02:00 才看", used()));
        out.push(sweep("亞洲VAL多", 1, l.val, asia.map(|a| (c.as_lo < l.val, a.val)), "美東 18:05～02:00 才看", used()));
        out
    }

    pub fn state(&self) -> Option<State> {
        let last = self.last?;
        let (e, l, px, con) = (&self.e, self.e.nq.levels(), last.c, front(self.day));
        let sym = format!("MNQ{}{}", &con[..1], &con[2..]);
        let card = |d: &Decision| Card {
            id: format!("{}-{}-{}", d.key, d.kind, d.ms), key: d.key, ms: d.ms, kind: d.kind, dir: d.dir, qty: d.qty, sym: sym.clone(), entry: d.entry, tp: d.tp, sl: d.sl, deadline: d.deadline + MIN, take: d.take, halted: d.halted.clone(), why: d.why.clone(), no: d.no.clone(),
            exit: d.exit, exit_ms: d.exit.map(|_| d.exit_ms), result: d.reason, pts: d.exit.map(|_| d.pts), usd: d.exit.map(|_| d.usd), now_pts: None,
        };
        let watch = self.watch(&last);
        let positions: Vec<Card> = e.open.iter().filter(|d| d.key >= e.start_key).map(|d| Card { now_pts: Some(d.dir as f64 * (px - d.entry)), ..card(d) }).collect();
        let head = if let Some(a) = positions.iter().find(|d| d.halted.is_empty()) { Head { side: a.dir, lean: None, title: if a.dir > 0 { "做多" } else { "做空" }.into(), text: format!("{}：{}", a.kind, a.why) } }
            else if !e.halted.is_empty() { Head { side: 0, lean: None, title: "停止下單".into(), text: e.halted.clone() } }
            else if let Some(w) = watch.iter().find(|w| w.state == "armed" && !w.text.contains("不做")) { Head { side: 0, lean: Some(w.dir), title: if w.dir > 0 { "準備做多" } else { "準備做空" }.into(), text: format!("{}：{}", w.kind, w.text) } }
            else { Head { side: 0, lean: None, title: "觀望".into(), text: "還沒有訊號成立，不要進場。".into() } };
        let c1: Vec<f64> = e.nq.log.iter().filter(|t| t.kind == "C1" && t.key >= e.start_key).filter_map(|t| t.pnl).collect();
        let (qty, note) = e.size(l.vol);
        Some(State {
            bar_ms: last.ms, price: px, contract: format!("NQ{con}"), day: self.day, open: self.open, plan: self.plan.clone(), head, watch,
            levels: Lv { vah: l.vah, poc: l.poc, val: l.val, pdh: l.pdh, pdl: l.pdl, on_lo: e.nq.on_lo, vwap: if e.nq.in_rth { e.nq.vwap() } else { f64::NAN }, vol: l.vol },
            size: Size { qty, note, base: e.cfg.base_contracts }, positions, today: self.log.iter().map(card).collect(), trades: self.trades.iter().map(card).collect(), halted: e.halted.clone(),
            account: Account { eq: e.eq, pk: e.pk, start_eq: self.start_eq, goal: e.cfg.profit_goal, cushion: e.cfg.account_cushion, left: e.cfg.account_cushion - (e.pk - e.eq), day_used: e.day.realized, day_limit: e.cfg.account_daily_loss, start_key: e.start_key },
            c1: C1Stat { n: c1.len(), win: c1.iter().filter(|x| **x > 0.0).count(), usd: c1.iter().sum() },
            sym, now: last.ms + MIN, mode: "demo", waiting: 0, err: String::new(),
        })
    }
}
