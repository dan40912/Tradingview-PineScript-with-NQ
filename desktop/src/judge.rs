//! AI 說的不直接算數：時段、方向、價位、次數、風控都由程式再檢查一次；TP／SL／口數由程式算。
use crate::{advisor::State, cal::*, engine::*, indicator::Bar};
use serde::{Deserialize, Deserializer, Serialize};

/// 數字可能寫成 "29,600.25" 或 null
fn num<'d, D: Deserializer<'d>>(d: D) -> Result<Option<f64>, D::Error> {
    Ok(match serde_json::Value::deserialize(d)? { serde_json::Value::Number(n) => n.as_f64(), serde_json::Value::String(s) => s.replace([',', ' '], "").parse().ok(), _ => None })
}
fn text<'d, D: Deserializer<'d>>(d: D) -> Result<String, D::Error> {
    Ok(match serde_json::Value::deserialize(d)? { serde_json::Value::String(s) => s.chars().take(500).collect(), serde_json::Value::Null => String::new(), v => v.to_string() })
}
/// 沒把握的條件 AI 會填 null，一律當成沒過
fn yes<'d, D: Deserializer<'d>>(d: D) -> Result<bool, D::Error> { Ok(serde_json::Value::deserialize(d)? == true) }
#[derive(Clone, Debug, Default, Serialize, Deserialize)]
#[serde(default)]
pub struct Check { #[serde(deserialize_with = "text")] pub rule: String, #[serde(deserialize_with = "yes")] pub ok: bool, #[serde(deserialize_with = "text")] pub seen: String }
#[derive(Clone, Debug, Default, Serialize, Deserialize)]
#[serde(default)]
pub struct Position { #[serde(deserialize_with = "text")] pub symbol: String, #[serde(deserialize_with = "text")] pub dir: String, #[serde(deserialize_with = "num")] pub qty: Option<f64>, #[serde(deserialize_with = "num")] pub entry: Option<f64>, #[serde(deserialize_with = "num")] pub tp: Option<f64>, #[serde(deserialize_with = "num")] pub sl: Option<f64> }
/// AI 的回答
#[derive(Clone, Debug, Default, Serialize, Deserialize)]
#[serde(default)]
pub struct Look {
    #[serde(deserialize_with = "yes")] pub readable: bool, #[serde(deserialize_with = "text")] pub symbol: String, #[serde(deserialize_with = "text")] pub interval: String, pub delayed: Option<bool>,
    #[serde(deserialize_with = "num")] pub price: Option<f64>, #[serde(deserialize_with = "num")] pub vwap: Option<f64>, pub es_ok: Option<bool>,
    #[serde(deserialize_with = "text")] pub see: String, #[serde(deserialize_with = "text")] pub setup: String, #[serde(deserialize_with = "text")] pub dir: String, #[serde(deserialize_with = "text")] pub state: String,
    pub checks: Vec<Check>, #[serde(deserialize_with = "text")] pub reason: String, #[serde(deserialize_with = "text")] pub next: String, pub position: Option<Position>, #[serde(deserialize_with = "text")] pub ticket: String,
}
#[derive(Clone, Debug, Default, Serialize, Deserialize)]
#[serde(default, rename_all = "camelCase")]
pub struct Ticket {
    pub id: String, pub key: i64, pub ms: i64, pub kind: String, pub dir: i32, pub qty: i32, pub sym: String, #[serde(rename = "ref")] pub entry: f64, pub tp: f64, pub sl: f64, pub deadline: i64, pub why: String,
    pub practice: bool, pub unchecked: bool, pub result: String, pub sure: bool, pub exit: Option<f64>, pub exit_ms: Option<i64>, pub pts: Option<f64>, pub usd: Option<f64>,
}
/// 給面板看的結論
#[derive(Clone, Debug, Default, Serialize, Deserialize)]
#[serde(default, rename_all = "camelCase")]
pub struct Verdict {
    pub at: i64, pub side: i32, pub lean: i32, pub title: String, pub text: String, pub see: String, pub next: String, pub price: Option<f64>, pub symbol: String, pub interval: String,
    pub checks: Vec<Check>, pub blocks: Vec<String>, pub warns: Vec<String>, pub ticket: Option<Ticket>, pub position: Option<Position>, pub issues: Vec<String>, pub cli: String, pub secs: f64, pub practice: bool,
}

pub const KINDS: [(&str, i32); 6] = [("I2", 0), ("前高空", -1), ("前低多", 1), ("早盤夜低多", 1), ("亞洲前低多", 1), ("亞洲VAL多", 1)];
/// 現在可以進場的時段：Some(true)＝亞洲、Some(false)＝美股
pub fn window(now: i64) -> Option<bool> {
    let (k, m) = (trade_key(now), et(now).1);
    if !has_rth(k) || is_roll(k) { return None; }
    if (575..=691).contains(&m) && !(598..=602).contains(&m) { Some(false) } else if m >= 1085 || m <= 121 { Some(true) } else { None }
}
/// 需要看盤的時段（比進場時段早幾分鐘開始，知道開盤位置和有沒有掃過）
pub fn watching(now: i64) -> bool { let (k, m) = (trade_key(now), et(now).1); has_rth(k) && !is_roll(k) && ((570..=691).contains(&m) || m >= 1080 || m <= 121) }
/// 下次看畫面的時間：對齊整點分鐘，K 棒收盤後 6 秒
pub fn next_look(now: i64, every_min: i64) -> i64 { let e = every_min.max(1) * MIN; ((now - 6_000).div_euclid(e) + 1) * e + 6_000 }
/// 今天的價位（前一個美股盤中時段）程式是不是已經有完整資料
pub fn levels_ok(s: &State, now: i64) -> bool { s.mode != "demo" && s.bar_ms >= last_rth_close(now) - 5 * MIN && !s.levels.val.is_nan() }

fn dir_of(s: &str) -> i32 { if s.contains('多') { 1 } else if s.contains('空') { -1 } else { 0 } }
fn tick(x: f64) -> f64 { (x * 4.0).round() / 4.0 }

pub struct Ctx<'a> { pub now: i64, pub practice: bool, pub state: Option<&'a State>, pub tickets: &'a [Ticket] }

pub fn judge(l: Look, c: &Ctx) -> Verdict {
    let mut v = Verdict { at: c.now, see: l.see.clone(), next: l.next.clone(), price: l.price, symbol: l.symbol.clone(), interval: l.interval.clone(), checks: l.checks.clone(), practice: c.practice, text: l.reason.clone(), ..Default::default() };
    let Some(px) = l.price.filter(|p| l.readable && *p > 0.0) else {
        v.title = "看不到圖表".into(); if v.text.is_empty() { v.text = "請把左邊切到 NQ 的 K 線圖，價格軸要看得到。".into(); } return v;
    };
    let key = trade_key(c.now); let cfg = Cfg::default();
    let known = c.state.filter(|s| levels_ok(s, c.now) && !c.practice);
    check_position(&mut v, &l, c, &cfg);
    let kind = KINDS.iter().find(|k| k.0 == l.setup.trim()); let dir = dir_of(&l.dir);
    let (state, Some(&(kind, want))) = (l.state.trim(), kind) else { v.title = "觀望".into(); return v };
    if dir == 0 || !matches!(state, "成立" | "準備") { v.title = "觀望".into(); return v; }
    if want != 0 && want != dir { v.title = "觀望".into(); v.blocks.push(format!("{kind}只能做{}，AI 說的方向不對", if want > 0 { "多" } else { "空" })); return v; }
    if state == "準備" { v.lean = dir; v.title = if dir > 0 { "準備做多" } else { "準備做空" }.into(); v.warns.push("還沒成立，先不要進場".into()); return v; }

    // ---- AI 說成立：逐項檢查 ----
    let asia = is_asia(kind); let mut no: Vec<String> = vec![];
    if !l.symbol.to_uppercase().contains("NQ") { no.push(format!("圖上的商品是「{}」，不是 NQ", l.symbol)); }
    if l.delayed == Some(true) { no.push("左邊圖表是延遲行情".into()); }
    if let Some(x) = l.checks.iter().find(|x| !x.ok) { no.push(format!("AI 自己列的條件沒過：{}", x.rule)); }
    let vwap = c.state.filter(|s| s.mode == "realtime" && !c.practice).map(|s| s.levels.vwap).filter(|x| !x.is_nan()).or(l.vwap);
    if matches!(kind, "前高空" | "前低多") { match vwap { None => no.push("看不到 VWAP，不能確認順勢".into()), Some(w) if (px - w) * dir as f64 <= 0.0 => no.push(format!("價格在 VWAP {} {}，逆勢", n0(w), if dir > 0 { "之下" } else { "之上" })), _ => {} } }
    if ES_KINDS.contains(&kind) && l.es_ok != Some(true) { no.push("看不到 ES 同步確認".into()); }
    if !c.practice {
        match window(c.now) { Some(a) if a == asia => {}, _ => no.push(format!("現在美東 {} 不是{kind}的進場時段", hhmm(c.now))) }
        let today: Vec<&Ticket> = c.tickets.iter().filter(|t| t.key == key && !t.practice).collect();
        if today.iter().any(|t| t.kind == kind) { no.push(format!("今天已經出現過{kind}")); } else if asia && today.iter().any(|t| is_asia(&t.kind)) { no.push("今晚已經做過一筆亞洲多".into()); }
        let real: f64 = today.iter().filter_map(|t| t.pts).map(|p| p * 20.0 - 48.0).sum();
        let open = today.iter().filter(|t| t.result.is_empty() && c.now < t.deadline).count();
        if real - 2948.0 * ((open + 1) as f64) < -cfg.daily_loss_limit_per10 { no.push(if open > 0 { "已有持倉，再輸一筆會超過每日上限" } else { "今天再輸一筆會超過每日上限" }.into()); }
        match known {
            None => v.warns.push("程式還沒有今天的價位，這筆只有 AI 看圖，沒有核對".into()),
            Some(s) => {
                let k = &s.levels;
                if (px / s.price - 1.0).abs() > 0.06 { no.push(format!("AI 讀到的價格 {} 和行情差太多", n2(px))); }
                let bad = match kind { "I2" => px < k.val - 3.0 || px > k.vah + 3.0, "前高空" => px > k.pdh, "前低多" | "亞洲前低多" => px < k.pdl, "亞洲VAL多" => px < k.val, _ => false };
                if bad { no.push(format!("價格 {} 還沒收回（VAL {}・VAH {}・前日高 {}・前日低 {}）", n2(px), n0(k.val), n0(k.vah), n0(k.pdh), n0(k.pdl))); }
                if kind == "早盤夜低多" && !(k.vol >= 1.2) { no.push(format!("波動 {} 倍，不到 1.2 倍", n1(k.vol))); }
                if let Some(o) = s.open.filter(|_| kind == "I2" && s.day == key) { let d = if o > k.vah { -1 } else if o < k.val { 1 } else { 0 }; if d != dir { no.push(format!("09:30 開在 {}，I2 {}", n2(o), if d == 0 { "今天不做" } else { "方向相反" })); } }
                if s.mode == "realtime" { match s.today.iter().rev().find(|t| t.kind == kind && c.now - t.ms < 3 * MIN) { Some(t) if t.take => {}, Some(t) => no.push(format!("規則引擎：{}", t.no)), None => no.push("規則引擎用即時資料算，沒有這個訊號".into()) } }
            }
        }
        if let Some(s) = c.state.filter(|s| s.mode != "demo") { if !s.halted.is_empty() { no.push(format!("停止下單中：{}", s.halted)); } }
    }
    if !no.is_empty() { v.title = "觀望".into(); v.lean = 0; v.blocks = no; return v; }
    let px = tick(px); let d = dir as f64;
    let qty = c.state.map_or(1, |s| s.size.qty); let sym = c.state.map_or("MNQ".into(), |s| s.sym.clone());
    v.side = dir; v.title = if dir > 0 { "做多" } else { "做空" }.into();
    v.ticket = Some(Ticket { id: format!("{key}-{kind}-{}", c.now), key, ms: c.now, kind: kind.into(), dir, qty, sym, entry: px, tp: px + d * cfg.tp_points, sl: px - d * cfg.sl_points, deadline: deadline(c.now, asia) + MIN, why: l.reason, practice: c.practice, unchecked: !c.practice && known.is_none(), ..Default::default() });
    v
}

/// 畫面上的持倉有沒有照計畫
fn check_position(v: &mut Verdict, l: &Look, c: &Ctx, cfg: &Cfg) {
    let Some(p) = l.position.clone() else { return }; let dir = dir_of(&p.dir); if dir == 0 { return; }
    let (d, mut bad) = (dir as f64, vec![]); let key = trade_key(c.now);
    let mine = c.tickets.iter().rev().find(|t| t.key == key && t.practice == c.practice && t.dir == dir);
    match mine { None => bad.push("今天沒有這個方向的訊號，這筆不在計畫內".to_string()), Some(t) if c.now > t.deadline => bad.push(format!("已經過了最晚平倉時間（美東 {}）", hhmm(t.deadline))), _ => {} }
    let max = mine.map(|t| t.qty).or(c.state.map(|s| s.size.qty)).unwrap_or(1) as f64; let up = p.symbol.to_uppercase();
    let micro = if up.contains("NQ") && !up.contains("MNQ") { 10.0 } else { 1.0 };
    if let Some(q) = p.qty { if q.abs() * micro > max { bad.push(format!("口數太大：{} 口{}，計畫最多 {} 口 MNQ", n0(q.abs()), if micro > 1.0 { " NQ" } else { "" }, n0(max))); } }
    match (p.sl, p.entry) { (None, _) => bad.push("沒有看到停損單".into()), (Some(s), Some(e)) => { let x = (e - s) * d; if x <= 0.0 && (e - s).abs() > 1.0 && l.price.is_some_and(|p| (p - s) * d < 0.0) { bad.push("停損掛錯邊".into()) } else if x > cfg.sl_points + 5.0 { bad.push(format!("停損太遠：{} 點，計畫 {} 點", n0(x), n0(cfg.sl_points))) } } _ => {} }
    match (p.tp, p.entry) { (None, _) => bad.push("沒有看到止盈單".into()), (Some(t), Some(e)) if ((t - e) * d - cfg.tp_points).abs() > 5.0 => bad.push(format!("止盈是 {} 點，計畫 {} 點", n0((t - e) * d), n0(cfg.tp_points))), _ => {} }
    v.position = Some(p); v.issues = bad;
}

/// 用後來的 1 分K 結算 AI 的單（和規則引擎同一套出場規則），蓋掉 AI 看圖的暫定結果
pub fn settle(t: &mut Ticket, bars: &[Bar]) -> bool {
    if t.sure || t.practice { return false; }
    let from = (t.ms + MIN - 1).div_euclid(MIN) * MIN; // 進場後第一根完整的 1 分K
    if bars.first().is_none_or(|b| b.ms > from) { return false; }
    let Some((x, why, ms)) = bars.iter().filter(|b| b.ms >= from).find_map(|b| exit_on(t.dir, from, t.tp, t.sl, t.deadline - MIN, b).map(|(x, w)| (x, w, b.ms))) else { return false };
    finish(t, x, why, ms); t.sure = true; true
}
pub fn finish(t: &mut Ticket, x: f64, why: &str, ms: i64) {
    let p = t.dir as f64 * (x - t.entry); (t.exit, t.exit_ms, t.pts, t.usd, t.result) = (Some(x), Some(ms), Some(p), Some((p * 2.0 - Cfg::default().cost_per_contract) * t.qty as f64), why.into());
}
/// AI 看圖說進行中的單已經碰到 TP／SL（暫定，之後用 K 棒核對）
pub fn seen_result(t: &mut Ticket, said: &str, now: i64) -> bool {
    if !t.result.is_empty() { return false; }
    match said.trim() { "止盈" => finish(t, t.tp, "止盈", now), "止損" => finish(t, t.sl, "止損", now), _ => return false } true
}
