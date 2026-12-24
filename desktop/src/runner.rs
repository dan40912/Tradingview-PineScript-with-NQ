//! 行情來源 → 判斷引擎，在背景執行緒跑。Yahoo 每分鐘補一次；有本機即時 K 棒時改用即時的；也能播放歷史某一天。
use crate::{advisor::*, cal::*, data::*, engine::Decision, indicator::Bar};
use serde::{Deserialize, Serialize};
use std::{fs, io::{Read, Write}, net::{TcpListener, TcpStream}, path::{Path, PathBuf}, sync::{atomic::{AtomicBool, Ordering}, mpsc, Arc, Mutex}, thread, time::{Duration, Instant, SystemTime, UNIX_EPOCH}};

pub fn now_ms() -> i64 { SystemTime::now().duration_since(UNIX_EPOCH).map(|d| d.as_millis() as i64).unwrap_or(0) }

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(default, rename_all = "camelCase")]
pub struct Feed { pub kind: String, pub port: u16, pub key: String, pub demo_day: i64, pub demo_speed: f64 }
impl Default for Feed { fn default() -> Self { Self { kind: "yahoo".into(), port: 8787, key: String::new(), demo_day: 20260908, demo_speed: 8.0 } } }

#[derive(Clone, Debug, Serialize)]
pub struct Signal { pub late: i64, pub demo: bool, pub kind: &'static str, pub dir: i32, pub qty: i32, #[serde(rename = "ref")] pub entry: f64, pub tp: f64, pub sl: f64 }
pub enum Event { State(Box<State>), Signal(Signal), Error(String), End }
fn signal(d: &Decision, late: i64, demo: bool) -> Signal { Signal { late, demo, kind: d.kind, dir: d.dir, qty: d.qty, entry: d.entry, tp: d.tp, sl: d.sl } }

const SYM: [&str; 2] = ["NQ", "ES"];
/// 純邏輯，時間由外面給，方便測試
pub struct Runner { pub a: Advisor, dir: PathBuf, q: [Bars; 2], at: [i64; 2], rt: [i64; 2], rt_from: i64, pub err: String, live: bool, pub recent: Arc<Mutex<Vec<Bar>>> }

impl Runner {
    pub fn new(acct: &Acct, dir: &Path) -> Self {
        let _ = fs::create_dir_all(dir);
        Self { a: Advisor::new(acct), dir: dir.into(), q: Default::default(), at: [0; 2], rt: [0; 2], rt_from: 0, err: String::new(), live: false, recent: Default::default() }
    }
    fn file(&self, s: usize) -> PathBuf { self.dir.join(format!("bars_{}.csv", SYM[s])) }
    pub fn cached(&self, s: usize) -> Bars {
        fs::read_to_string(self.file(s)).unwrap_or_default().lines().filter_map(|l| {
            let f: Vec<f64> = l.split(',').filter_map(|x| x.parse().ok()).collect();
            (f.len() == 6 && f.iter().all(|x| x.is_finite())).then(|| Bar { ms: f[0] as i64, o: f[1], h: f[2], l: f[3], c: f[4], v: f[5] })
        }).map(|b| (b.ms, b)).collect()
    }
    fn keep<'a>(&self, s: usize, bars: impl Iterator<Item = &'a Bar>) {
        let t: String = bars.map(|b| format!("{},{},{},{},{},{}\n", b.ms, b.o, b.h, b.l, b.c, b.v)).collect();
        if !t.is_empty() { if let Ok(mut f) = fs::OpenOptions::new().create(true).append(true).open(self.file(s)) { let _ = f.write_all(t.as_bytes()); } }
    }
    /// 暖機：歷史 ＋ 剛補到的
    pub fn start(&mut self, now: i64, old: [Bars; 2], add: [Bars; 2]) -> Result<(), String> {
        for (s, (o, a)) in old.into_iter().zip(add).enumerate() { self.keep(s, a.values()); self.q[s] = o; for (k, b) in a { self.q[s].entry(k).or_insert(b); } }
        if self.q[0].len() < 13_000 { return Err("歷史資料不足 10 個交易日，算不出價位和波動。請確認網路後重新啟動".into()); }
        self.drain(now, true, 0); self.live = true; Ok(())
    }
    /// 下次要從哪裡補；None＝即時 K 棒正常，不用問
    pub fn want(&self, now: i64) -> Option<[i64; 2]> { (!self.realtime(now)).then(|| [self.at[0] + MIN, self.at[1] + MIN]) }
    pub fn realtime(&self, now: i64) -> bool { now - self.rt[0] < 3 * MIN && self.at[0] >= self.rt_from - MIN }
    pub fn fetched(&mut self, now: i64, got: Result<[Bars; 2], String>) -> Vec<Signal> {
        match got {
            Err(e) => { self.err = format!("行情更新失敗：{e}"); }
            Ok(g) => { self.err.clear(); for (s, mut b) in g.into_iter().enumerate() { b.retain(|k, _| *k > self.at[s] && !self.q[s].contains_key(k)); self.keep(s, b.values()); self.q[s].append(&mut b); } }
        }
        self.drain(now, false, 0)
    }
    pub fn bar(&mut self, now: i64, sym: &str, b: Bar, contract: &str) -> Vec<Signal> {
        let s = usize::from(sym == "ES");
        if ![b.o, b.h, b.l, b.c, b.v].iter().all(|x| x.is_finite()) || b.ms % MIN != 0 || b.h < b.l || b.c <= 0.0 || b.ms > now { self.err = "即時行情接口：K 棒格式或時間錯誤".into(); return vec![]; }
        let want = front(trade_key(b.ms));
        let c = contract.trim_start_matches('M'); let c = c.strip_prefix("NQ").or(c.strip_prefix("ES")).unwrap_or("?");
        let (m, y) = c.split_at(c.char_indices().nth(1).map_or(c.len(), |x| x.0));
        if m != &want[..1] || y.is_empty() || !y.bytes().all(|x| x.is_ascii_digit()) || !format!("20{}", &want[1..]).ends_with(y) { self.err = format!("{sym} 送來的合約是 {contract}，現在主力是 {want}，已忽略"); return vec![]; }
        if b.ms <= self.at[s] || self.q[s].contains_key(&b.ms) { return vec![]; }
        if self.rt_from == 0 || (s == 0 && now - self.rt[0] > 10 * MIN) { self.rt_from = b.ms; }
        self.rt[s] = now; self.keep(s, [b].iter()); self.q[s].insert(b.ms, b);
        self.drain(now, false, 0)
    }
    /// 依時間處理。即時 K 棒前面有洞（Yahoo 還沒補到）或 ES 還沒到就先等，最多 20 分鐘；up_to 之前的不再等 ES
    pub fn drain(&mut self, now: i64, force: bool, up_to: i64) -> Vec<Signal> {
        let es_last = self.q[1].keys().next_back().copied().unwrap_or(self.at[1]); let mut out = vec![];
        while let Some((&ms, &b)) = self.q[0].first_key_value() {
            let gap = self.at[0] > 0 && ms - self.at[0] > MIN && trade_key(ms) == trade_key(self.at[0]);
            if !force && now - ms < 20 * MIN && ((gap && self.rt_from > 0 && ms >= self.rt_from) || (es_last < ms && ms > up_to)) { break; }
            while let Some(e) = self.q[1].first_entry().filter(|e| *e.key() <= ms) { let (k, x) = e.remove_entry(); self.a.es(&x); self.at[1] = k; }
            let r = self.a.nq(&b); self.q[0].remove(&ms); self.at[0] = ms;
            if let Ok(mut v) = self.recent.lock() { v.push(b); if v.len() > 12_000 { v.drain(..2_000); } }
            if self.live { out.extend(r.iter().map(|d| signal(d, (now - d.ms) / 1000, false))); }
        }
        out
    }
    pub fn state(&self, now: i64) -> Option<State> { self.a.state().map(|s| State { now, mode: if self.realtime(now) { "realtime" } else { "delayed" }, waiting: self.q[0].len(), err: self.err.clone(), ..s }) }
}

pub enum Msg { Bar(String, Bar, String), Fetched(Result<[Bars; 2], String>) }
pub struct Handle { stop: Arc<AtomicBool>, pub recent: Arc<Mutex<Vec<Bar>>> }
impl Drop for Handle { fn drop(&mut self) { self.stop.store(true, Ordering::Relaxed); } }

fn fetch(from: [i64; 2], to: i64) -> Result<[Bars; 2], String> {
    thread::scope(|s| { let es = s.spawn(move || yahoo_front("ES", from[1], to)); let nq = yahoo_front("NQ", from[0], to); Ok([nq?, es.join().map_err(|_| "ES 下載中斷")??]) })
}
/// 啟動背景引擎；Handle 丟掉就會停
pub fn spawn(feed: Feed, acct: Acct, repo: PathBuf, dir: PathBuf, emit: impl Fn(Event) + Send + 'static) -> Handle {
    let stop = Arc::new(AtomicBool::new(false)); let mut r = Runner::new(&acct, &dir);
    let h = Handle { stop: stop.clone(), recent: r.recent.clone() };
    thread::spawn(move || {
        let dead = || stop.load(Ordering::Relaxed);
        if feed.kind == "demo" { if let Err(e) = demo(&feed, &acct, &repo, &r.recent, &emit, &dead) { emit(Event::Error(e)); } return; }
        let (tx, rx) = mpsc::channel::<Msg>();
        if feed.kind == "local" { if let Err(e) = serve(feed.port, feed.key.clone(), tx.clone(), stop.clone()) { r.err = e; } }
        loop {
            let now = now_ms(); let since = now - 45 * DAY;
            let old = [0, 1].map(|s| { let mut b = load_repo(&repo, SYM[s], since); for (k, v) in r.cached(s) { if k >= since { b.entry(k).or_insert(v); } } b });
            let from = old.each_ref().map(|b| b.keys().next_back().map_or(0, |k| k + MIN).max(now - 28 * DAY));
            let add = fetch(from, now).unwrap_or_else(|e| { r.err = format!("行情更新失敗：{e}"); Default::default() });
            if dead() { return; }
            match r.start(now_ms(), old, add) { Ok(()) => break, Err(e) => { emit(Event::Error(format!("{e}（30 秒後再試）"))); for _ in 0..60 { thread::sleep(Duration::from_millis(500)); if dead() { return; } } } }
        }
        let push = |r: &Runner, sig: Vec<Signal>| { if dead() { return; } for s in sig { emit(Event::Signal(s)); } if let Some(s) = r.state(now_ms()) { emit(Event::State(Box::new(s))); } };
        push(&r, vec![]);
        let (mut poll, mut late, mut busy) = (Instant::now() + Duration::from_secs(60), None::<(Instant, i64)>, false);
        while !dead() {
            match rx.recv_timeout(Duration::from_millis(400)) {
                Ok(Msg::Bar(s, b, x)) => { if s == "NQ" { late = Some((Instant::now() + Duration::from_secs(4), b.ms)); } let g = r.bar(now_ms(), &s, b, &x); push(&r, g); }
                Ok(Msg::Fetched(g)) => { busy = false; let g = r.fetched(now_ms(), g); push(&r, g); }
                Err(_) => {}
            }
            if let Some((t, ms)) = late { if Instant::now() >= t { late = None; let g = r.drain(now_ms(), false, ms); push(&r, g); } } // ES 4 秒內沒到就不等
            if Instant::now() >= poll { poll = Instant::now() + Duration::from_secs(60); if let (Some(from), false) = (r.want(now_ms()), busy) { busy = true; let tx = tx.clone(); thread::spawn(move || { let _ = tx.send(Msg::Fetched(fetch(from, now_ms()))); }); } else { push(&r, vec![]); } }
        }
    });
    h
}

/// 示範：前面的資料暖機，再把指定日從美東 09:25 逐根播放
fn demo(f: &Feed, acct: &Acct, repo: &Path, recent: &Mutex<Vec<Bar>>, emit: &dyn Fn(Event), dead: &dyn Fn() -> bool) -> Result<(), String> {
    let (y, m, d) = split(f.demo_day); let lo = (days(y, m, d) - 45) * DAY;
    let mut a = Advisor::new(&Acct { start_key: f.demo_day, base: acct.base, ..Default::default() });
    let (nq, es) = (load_repo(repo, "NQ", lo), load_repo(repo, "ES", lo)); let mut j = es.values().peekable();
    if !nq.keys().any(|k| trade_key(*k) == f.demo_day) { return Err(format!("沒有 {} 的資料，請換一天（週末和假日沒有）", f.demo_day)); }
    for b in nq.values().filter(|b| trade_key(b.ms) <= f.demo_day) {
        while let Some(e) = j.next_if(|e| e.ms <= b.ms) { a.es(e); }
        let (sig, m) = (a.nq(b), et(b.ms).1);
        if let Ok(mut v) = recent.lock() { v.push(*b); }
        if trade_key(b.ms) != f.demo_day || !(565..=760).contains(&m) { continue; }
        if dead() { return Ok(()); }
        if let Some(s) = a.state() { emit(Event::State(Box::new(s))); }
        for d in &sig { emit(Event::Signal(signal(d, 0, true))); }
        thread::sleep(Duration::from_secs_f64(1.0 / f.demo_speed.clamp(0.5, 500.0)));
    }
    emit(Event::End); Ok(())
}

/// 本機接口：POST /bar，JSON {key, s:"NQ"|"ES", x:合約, t:毫秒, o,h,l,c,v}。只聽 127.0.0.1
pub fn serve(port: u16, key: String, tx: mpsc::Sender<Msg>, stop: Arc<AtomicBool>) -> Result<(), String> {
    let mut tries = 0; // 改設定後舊的接口可能還沒放掉，等一下再試
    let l = loop { match TcpListener::bind(("127.0.0.1", port)) { Ok(l) => break l, Err(e) if tries >= 10 => return Err(format!("連接埠 {port} 打不開：{e}")), _ => { tries += 1; thread::sleep(Duration::from_millis(300)); } } };
    l.set_nonblocking(true).map_err(|e| e.to_string())?;
    thread::spawn(move || while !stop.load(Ordering::Relaxed) {
        match l.accept() { Ok((c, _)) => { let (k, t) = (key.clone(), tx.clone()); thread::spawn(move || { let _ = handle(c, &k, &t); }); } Err(_) => thread::sleep(Duration::from_millis(50)) }
    });
    Ok(())
}
fn handle(mut c: TcpStream, key: &str, tx: &mpsc::Sender<Msg>) -> std::io::Result<()> {
    c.set_nonblocking(false)?; c.set_read_timeout(Some(Duration::from_secs(5)))?;
    let (mut buf, mut tmp) = (vec![], [0u8; 2048]);
    let (head, len) = loop {
        let n = c.read(&mut tmp)?; if n == 0 { return Ok(()); }
        buf.extend_from_slice(&tmp[..n]);
        if let Some(p) = buf.windows(4).position(|w| w == b"\r\n\r\n") {
            let h = String::from_utf8_lossy(&buf[..p]).to_string();
            let len = h.lines().find_map(|l| l.to_ascii_lowercase().strip_prefix("content-length:").and_then(|x| x.trim().parse::<usize>().ok())).unwrap_or(0);
            buf.drain(..p + 4); break (h, len);
        }
        if buf.len() > 8000 { return Ok(()); }
    };
    let mut reply = |s: &str| c.write_all(format!("HTTP/1.1 {s}\r\nContent-Length: 0\r\nConnection: close\r\n\r\n").as_bytes());
    if !head.starts_with("POST /bar ") { return reply("404 Not Found"); }
    if len > 2000 { return reply("413 Too Large"); }
    drop(reply);
    while buf.len() < len { let n = c.read(&mut tmp)?; if n == 0 { break; } buf.extend_from_slice(&tmp[..n]); }
    let j: serde_json::Value = serde_json::from_slice(&buf).unwrap_or_default();
    let mut reply = |s: &str| c.write_all(format!("HTTP/1.1 {s}\r\nContent-Length: 0\r\nConnection: close\r\n\r\n").as_bytes());
    let k = j["key"].as_str().unwrap_or("").as_bytes();
    if key.is_empty() || k.len() != key.len() || k.iter().zip(key.as_bytes()).fold(0, |a, (x, y)| a | (x ^ y)) != 0 { return reply("403 Forbidden"); }
    let n = |f: &str| j[f].as_f64().or_else(|| j[f].as_str()?.parse().ok());
    let (Some(s @ ("NQ" | "ES")), Some(t), Some(o), Some(h), Some(l), Some(cl), Some(v)) = (j["s"].as_str(), n("t"), n("o"), n("h"), n("l"), n("c"), n("v")) else { return reply("400 Bad Request") };
    let _ = tx.send(Msg::Bar(s.into(), Bar { ms: t as i64, o, h, l, c: cl, v }, j["x"].as_str().unwrap_or("?").into()));
    reply("200 OK")
}
