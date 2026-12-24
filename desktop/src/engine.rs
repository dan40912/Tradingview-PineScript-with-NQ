//! 決策引擎：指標的點 ＋ ES 同步 ＋ 風控 ＋ 口數 → 做／不做、理由、TP／SL。含紙上成交。
use crate::{cal::*, indicator::*};
use serde::{Deserialize, Serialize};

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct Cfg {
    pub tp_points: f64, pub sl_points: f64, pub base_contracts: f64, pub account_cushion: f64, pub account_daily_loss: f64, pub profit_goal: f64,
    pub cost_per_contract: f64, pub daily_loss_limit_per10: f64, pub shock_points: f64, pub min_overnight_bars: i64, pub max_missing_rth_bars: i64,
    pub halt_consecutive_stops: i32, pub halt_cum_loss_per10: f64,
}
impl Default for Cfg { fn default() -> Self { serde_json::from_str(include_str!("../../autotrade/config.json")).expect("config.json") } }

pub const ES_KINDS: [&str; 3] = ["亞洲前低多", "亞洲VAL多", "早盤夜低多"];
pub fn is_asia(kind: &str) -> bool { kind.starts_with("亞洲") }

/// 千分位；n0 四捨五入到整數、n2 兩位小數
fn group(s: &str) -> String {
    let (neg, s) = s.strip_prefix('-').map_or((false, s), |x| (true, x));
    let (i, f) = s.split_once('.').map_or((s, None), |(a, b)| (a, Some(b)));
    let mut o = String::new();
    for (n, c) in i.chars().enumerate() { if n > 0 && (i.len() - n) % 3 == 0 { o.push(','); } o.push(c); }
    format!("{}{}{}", if neg && s.bytes().any(|b| (b'1'..=b'9').contains(&b)) { "-" } else { "" }, o, f.map(|x| format!(".{x}")).unwrap_or_default())
}
pub fn n0(x: f64) -> String { if x.is_nan() { "—".into() } else { group(&format!("{:.0}", (x + 0.5).floor())) } }
pub fn n2(x: f64) -> String { if x.is_nan() { "—".into() } else { group(&format!("{x:.2}")) } }
pub fn n1(x: f64) -> String { if x.is_nan() { "—".into() } else { format!("{x:.1}") } }

#[derive(Clone, Debug)]
pub struct Decision {
    pub id: usize, pub key: i64, pub ms: i64, pub kind: &'static str, pub dir: i32, pub entry: f64, pub tp: f64, pub sl: f64, pub deadline: i64,
    pub take: bool, pub why: String, pub no: String, pub qty: i32, pub halted: String,
    pub mfe: f64, pub exit: Option<f64>, pub exit_ms: i64, pub reason: &'static str, pub pts: f64, pub usd: f64,
}
#[derive(Default)]
pub struct Day { pub key: i64, pub realized10: f64, pub realized: f64, pub asia: bool, overnight: i64, bad: bool }
struct RthCount { key: i64, n: i64, last: i64 }

pub struct Engine {
    pub cfg: Cfg, pub nq: Indicator, pub es: Indicator, i: usize, ie: usize, id: usize,
    pub open: Vec<Decision>, pub day: Day, streak: i32, cum10: f64, pub halted: String, pub eq: f64, pub pk: f64, pub start_key: i64,
    rth: Option<RthCount>, prev_missing: i64,
}

/// 進場那根之後，這根 K 棒有沒有碰到 SL／TP／時間。同一分鐘都碰到算 SL。
pub fn exit_on(dir: i32, entry_ms: i64, tp: f64, sl: f64, deadline: i64, b: &Bar) -> Option<(f64, &'static str)> {
    let long = dir == 1;
    if b.ms < entry_ms { return None; }
    if b.ms > deadline { return Some((b.o, "時間到")); }
    if if long { b.l <= sl } else { b.h >= sl } {
        let gap = b.ms > entry_ms && if long { b.o < sl } else { b.o > sl };
        return Some((if gap { b.o } else { sl }, "止損"));
    }
    if if long { b.h >= tp } else { b.l <= tp } { return Some((tp, "止盈")); }
    (b.ms == deadline).then_some((b.c, "時間到"))
}
/// 最後一根的開始時間：美盤 12:29、亞洲 02:59
pub fn deadline(ms: i64, asia: bool) -> i64 { ms + (if asia { 179 } else { 749 } - et(ms).1).rem_euclid(1440) * MIN }

impl Engine {
    pub fn new(cfg: Cfg) -> Self {
        Self { cfg, nq: Indicator::new(false), es: Indicator::new(true), i: 0, ie: 0, id: 0, open: vec![], day: Day::default(), streak: 0, cum10: 0.0, halted: String::new(), eq: 0.0, pk: 0.0, start_key: 0, rth: None, prev_missing: 0 }
    }
    fn roll(&mut self, ms: i64) { let k = trade_key(ms); if self.day.key != k { self.day = Day { key: k, ..Default::default() }; } }
    pub fn resume(&mut self) { self.halted.clear(); self.streak = 0; self.cum10 = 0.0; }
    fn missing_rth(&self) -> i64 { match &self.rth { None => 0, Some(r) if r.key != self.day.key => r.last - 570 + 1 - r.n, _ => self.prev_missing } }

    pub fn close_es(&mut self, b: &Bar) { self.es.step(b, self.ie); self.ie += 1; }
    pub fn close_nq(&mut self, b: &Bar) {
        self.roll(b.ms);
        let m = et(b.ms).1;
        if !(570..1080).contains(&m) { self.day.overnight += 1; }
        if (570..=959).contains(&m) {
            if self.rth.as_ref().map(|r| r.key) != Some(self.day.key) { self.prev_missing = self.missing_rth(); self.rth = Some(RthCount { key: self.day.key, n: 0, last: m }); }
            if let Some(r) = &mut self.rth { r.n += 1; r.last = m; }
        }
        self.nq.step(b, self.i); self.i += 1;
    }
    /// NQ 新的一分鐘開始 → 這一分鐘的決策
    pub fn open_bar(&mut self, ms: i64, price: f64) -> Vec<Decision> {
        self.roll(ms);
        if et(ms).1 == 570 { self.day.bad = self.day.overnight < self.cfg.min_overnight_bars; }
        let pts = self.nq.enter(ms, price, self.i, self.day.key);
        pts.into_iter().filter(|p| p.tier < 2).map(|p| self.decide(&p, ms, price)).collect()
    }
    /// 口數＝基準 ÷ 波動倍數（1～3）；離高點回撤超過緩衝 1/3 減半、2/3 再減半，最少 1 口
    pub fn size(&self, vol: f64) -> (i32, String) {
        let v = if vol.is_nan() || vol == 0.0 { 1.0 } else { vol.clamp(1.0, 3.0) };
        let u = (self.pk - self.eq) / self.cfg.account_cushion;
        let cut = if u > 2.0 / 3.0 { 0.25 } else if u > 1.0 / 3.0 { 0.5 } else { 1.0 };
        let qty = ((self.cfg.base_contracts / v * cut + 0.5).floor()).max(1.0);
        let mut note = vec![];
        if v > 1.05 { note.push(format!("波動 {} 倍", n1(v))); }
        if cut < 1.0 { note.push(format!("回撤 ${}", n0(self.pk - self.eq))); }
        (qty as i32, if !note.is_empty() && qty < self.cfg.base_contracts { format!("（{}，減碼）", note.join("、")) } else { String::new() })
    }
    /// 帳戶快撐不住時不再下單（空字串＝可以）
    pub fn thin(&self, qty: i32) -> &'static str {
        let c = &self.cfg; let one = |q: i32| q as f64 * (c.sl_points * 2.0 + c.cost_per_contract); let worst = one(qty);
        if c.account_cushion - (self.pk - self.eq) < worst * 1.5 { "帳戶緩衝快用完" }
        else if self.day.realized - self.open.iter().map(|x| one(x.qty)).sum::<f64>() - worst < -c.account_daily_loss * 0.9 { "再輸一筆會接近單日強平線" } else { "" }
    }
    fn decide(&mut self, t: &Point, ms: i64, price: f64) -> Decision {
        let (l, dir, kind, vw) = (self.nq.levels(), t.dir, t.kind, self.nq.vwap());
        let (mut yes, mut no): (Vec<String>, Vec<String>) = (vec![], vec![]);
        yes.push(match kind {
            "I2" if dir == 1 => format!("開在價值區下方，連續 2 根 5 分K 收回 VAL {} 之上", n0(l.val)),
            "I2" => format!("開在價值區上方，連續 2 根 5 分K 收回 VAH {} 之下", n0(l.vah)),
            "前高空" => format!("突破前日高 {} 後 5 分K 收回", n0(l.pdh)),
            "前低多" | "亞洲前低多" => format!("跌破前日低 {} 後 5 分K 收回", n0(l.pdl)),
            "亞洲VAL多" => format!("亞洲盤跌破 VAL {} 後 5 分K 收回", n0(l.val)),
            _ => format!("跌破夜盤低 {} 後 5 分K 收回", n0(self.nq.on_lo)),
        });
        if matches!(kind, "前高空" | "前低多") {
            let with = if dir == 1 { price > vw } else { price < vw };
            let s = format!("價格在 VWAP {} {}（{}）", n0(vw), if price > vw { "之上" } else { "之下" }, if with { "順勢" } else { "逆勢" });
            if with { yes.push(s) } else { no.push(s) }
        }
        if ES_KINDS.contains(&kind) {
            if self.es.es_ok.iter().any(|e| e.0 == kind && e.1 <= ms && trade_key(e.1) == self.day.key) { yes.push("ES 同步確認".into()) } else { no.push("ES 沒有同步".into()) }
        }
        if kind == "早盤夜低多" && !(l.vol >= 1.2) { no.push(format!("波動 {} 倍，不到 1.2 倍", n1(l.vol))); }
        if no.is_empty() {
            let (c, shock, k) = (&self.cfg, self.nq.shock(ms), self.day.key);
            if is_roll(k) { no.push("換月日，前一日價位不同合約".into()) }
            else if self.day.bad { no.push(format!("夜盤資料只有 {} 根，價位不可靠", self.day.overnight)) }
            else if self.missing_rth() > c.max_missing_rth_bars { no.push(format!("前一日盤中缺 {} 根 1 分K，價位不可靠", self.missing_rth())) }
            else if is_asia(kind) && self.day.asia { no.push("今晚已經做過一筆亞洲多".into()) }
            else if shock >= c.shock_points { no.push(format!("30 分鐘內暴衝 {} 點", n0(shock))) }
            else if self.day.realized10 - 2948.0 * ((self.open.len() + 1) as f64) < -c.daily_loss_limit_per10 {
                no.push(if self.open.is_empty() { format!("今天已實現 {}（10 口計），再輸一筆會超過每日上限", n0(self.day.realized10)) } else { "已有持倉，再輸一筆會超過每日上限".into() })
            }
        }
        let (take, qty) = (no.is_empty(), self.size(l.vol).0);
        self.id += 1;
        let d = Decision {
            id: self.id, key: self.day.key, ms, kind, dir, entry: price, tp: price + dir as f64 * self.cfg.tp_points, sl: price - dir as f64 * self.cfg.sl_points, deadline: deadline(ms, is_asia(kind)),
            take, why: yes.join("；"), no: no.join("；"), qty, halted: if self.halted.is_empty() { self.thin(qty).into() } else { self.halted.clone() },
            mfe: 0.0, exit: None, exit_ms: 0, reason: "", pts: 0.0, usd: 0.0,
        };
        if take { self.open.push(d.clone()); if is_asia(kind) { self.day.asia = true; } }
        d
    }
    /// 紙上成交：這根 K 棒有哪些單出場
    pub fn settle(&mut self, b: &Bar) -> Vec<Decision> {
        let mut done = vec![];
        for id in self.open.iter().map(|d| d.id).collect::<Vec<_>>() {
            let (cap, n) = (self.cfg.tp_points, self.open.iter().position(|d| d.id == id).unwrap());
            let d = &mut self.open[n];
            if b.ms < d.ms { continue; }
            d.mfe = cap.min(d.mfe.max(if d.dir == 1 { b.h - d.entry } else { d.entry - b.l }));
            let Some((x, why)) = exit_on(d.dir, d.ms, d.tp, d.sl, d.deadline, b) else { continue };
            let mut d = self.open.remove(n);
            d.exit = Some(x); d.reason = why; d.exit_ms = b.ms; d.pts = d.dir as f64 * (x - d.entry);
            let pnl10 = d.pts * 20.0 - self.cfg.cost_per_contract * 10.0;
            d.usd = pnl10 / 10.0 * d.qty as f64;
            self.closed(&d, pnl10); done.push(d);
        }
        done
    }
    fn closed(&mut self, d: &Decision, pnl10: f64) {
        if self.day.key == d.key { self.day.realized10 += pnl10; if d.halted.is_empty() { self.day.realized += d.usd; } }
        if !d.halted.is_empty() || d.key < self.start_key { return; } // 停機後只剩紙上，不再累計
        self.streak = if d.reason == "止損" { self.streak + 1 } else { 0 }; self.cum10 += pnl10;
        self.pk = self.pk.max(self.eq + d.mfe * 2.0 * d.qty as f64); // 最高點含持倉中的浮盈（較嚴格）
        self.eq += d.usd; self.pk = self.pk.max(self.eq);
        if self.eq >= self.cfg.profit_goal { self.halted = format!("已達標 +${}，可以出金", n0(self.eq)) }
        else if self.streak >= self.cfg.halt_consecutive_stops { self.halted = format!("連續 {} 筆止損", self.streak) }
        else if self.cum10 <= -self.cfg.halt_cum_loss_per10 { self.halted = format!("累計虧損 {}（10 口計）", n0(self.cum10)) }
    }
    /// 09:30 的當日判斷
    pub fn day_plan(&self, open: f64) -> String {
        let l = self.nq.levels();
        if is_roll(self.day.key) { return "換月日：前一日價位是舊合約的，今天不做。".into(); }
        if self.nq.day.rth.is_none() { return "美股休市（期貨提早收盤），今天不做。".into(); }
        if self.day.bad { return format!("夜盤資料只有 {} 根（資料來源缺漏），價位不可靠，今天不做。", self.day.overnight); }
        if self.prev_missing > self.cfg.max_missing_rth_bars { return format!("前一日盤中缺 {} 根 1 分K，價位不可靠，今天不做。", self.prev_missing); }
        let a = if open > l.vah { format!("開在價值區上方 {} 點 → I2 只找空，等收回 {} 之下", n0(open - l.vah), n0(l.vah)) }
            else if open < l.val { format!("開在價值區下方 {} 點 → I2 只找多，等收回 {} 之上", n0(l.val - open), n0(l.val)) } else { "開在價值區內 → I2 不做".into() };
        let b = if open > l.pdh { "已在前日高之上，注意假突破收回做空".into() } else if open < l.pdl { "已在前日低之下，注意破底翻做多".into() } else { format!("前日高 {}、低 {} 被掃過再收回才動作", n0(l.pdh), n0(l.pdl)) };
        let (q, note) = self.size(l.vol);
        format!("{a}；{b}；今天口數 {q} 口{note}。")
    }
}
