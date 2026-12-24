//! AI 看圖準不準：用歷史時刻的 K 線圖問 AI，和規則引擎比。
//!   cargo run --release --example eval -- pick 資料夾 日期:分鐘,…     產生每個時刻的資料（tests/tools/draw.js 畫成 PNG）
//!   cargo run --release --example eval -- ask 資料夾 claude|codex      問 AI、過程式檢查、列出對照
use nq_trade_desk::{advisor::*, ai, cal::*, data::*, judge::*};
use serde_json::{json, Value};
use std::{collections::BTreeMap, fs, path::{Path, PathBuf}, sync::{atomic::{AtomicUsize, Ordering}, Mutex, OnceLock}, thread};

/// 跑到指定時刻（那一分鐘開始），回傳畫面狀態、那一刻的 5 分K 和 VWAP
fn at(key: i64, m: i64) -> (State, Vec<Value>, i64) {
    static D: OnceLock<[Bars; 2]> = OnceLock::new();
    let [nq, es] = D.get_or_init(|| ["NQ", "ES"].map(|s| load_repo(&Path::new(env!("CARGO_MANIFEST_DIR")).join("../data"), s, 0)));
    let (y, mo, d) = split(key); let lo = (days(y, mo, d) - 45) * DAY; let mut a = Advisor::new(&Acct { start_key: key, ..Default::default() });
    let day0 = days(y, mo, d) * DAY; let mut now = day0 + m * MIN - et_offset(day0 + 12 * 60 * MIN) * MIN; if m >= 1080 { now -= DAY; }
    let mut j = es.range(lo..).map(|x| x.1).peekable(); let mut b5: BTreeMap<i64, [f64; 5]> = BTreeMap::new();
    for b in nq.range(lo..).map(|x| x.1).take_while(|b| b.ms < now) {
        while let Some(e) = j.next_if(|e| e.ms <= b.ms) { a.es(e); }
        a.nq(b); let g = b.ms / (5 * MIN) * 5 * MIN; let vw = if a.e.nq.in_rth { a.e.nq.vwap() } else { f64::NAN };
        let x = b5.entry(g).or_insert([b.o, b.h, b.l, b.c, vw]); x[1] = x[1].max(b.h); x[2] = x[2].min(b.l); x[3] = b.c; x[4] = vw;
    }
    let s = a.state().unwrap(); b5.insert(now, [s.price, s.price, s.price, s.price, s.levels.vwap]);
    let n = b5.len(); (s, b5.into_iter().skip(n - 100).map(|(k, x)| json!([k, hhmm(k), x[0], x[1], x[2], x[3], x[4]])).collect(), now)
}
fn main() {
    let a: Vec<String> = std::env::args().collect(); let dir = PathBuf::from(&a[2]);
    if a[1] == "pick" {
        let _ = fs::create_dir_all(&dir); let cases: Vec<(i64, i64)> = a[3].split(',').map(|x| { let (k, m) = x.split_once(':').unwrap(); (k.parse().unwrap(), m.parse().unwrap()) }).collect();
        thread::scope(|s| for (k, m) in cases { let dir = &dir; s.spawn(move || { let (st, b, now) = at(k, m); fs::write(dir.join(format!("{k}-{m:04}.json")), json!({ "now": now, "bars": b, "levels": st.levels, "contract": st.contract, "price": st.price }).to_string()).unwrap(); }); });
        return;
    }
    let mut f: Vec<PathBuf> = fs::read_dir(&dir).unwrap().flatten().map(|e| e.path()).filter(|p| p.extension().is_some_and(|x| x == "png")).collect(); f.sort();
    let (i, out) = (AtomicUsize::new(0), Mutex::new(BTreeMap::new()));
    thread::scope(|s| for w in 0..5 { let (f, i, out, cli, dir) = (&f, &i, &out, &a[3], &dir); s.spawn(move || while let Some(p) = f.get(i.fetch_add(1, Ordering::Relaxed)) {
        let n = p.file_stem().unwrap().to_string_lossy().to_string(); let (k, m) = n.split_once('-').unwrap(); let (mut st, _, now) = at(k.parse().unwrap(), m.parse().unwrap());
        let hit = st.today.iter().find(|c| c.ms == now).cloned(); let want = match &hit { Some(c) if c.take => format!("{} {}", if c.dir > 0 { "做多" } else { "做空" }, c.kind), Some(c) => format!("觀望（{}：{}）", c.kind, c.no), None => "觀望".into() };
        st.mode = "delayed"; let used = st.today.iter().filter(|c| c.ms < now).map(|c| c.kind.to_string()).collect(); // 模擬 Yahoo 落後：不給 VWAP 和夜盤低
        let text = ai::prompt(&ai::Ask { now, practice: false, levels_ok: true, title: &format!("{} {}", st.contract, st.price), state: Some(&st), prev: None, open: None, used });
        let png = fs::read(p).unwrap(); let r = ai::look(cli, &png, &text, &dir.join(format!("w{w}")));
        let line = match r { Err(e) => format!("✗ {n}｜{e}"), Ok(l) => {
            let raw = format!("{}/{}/{}", l.setup, l.dir, l.state); let px = l.price.unwrap_or(0.0); let (see, vw) = (l.see.clone(), l.vwap);
            let v = judge(l, &Ctx { now, practice: false, state: Some(&st), tickets: &[] });
            let got = v.ticket.as_ref().map_or("觀望".to_string(), |t| format!("{} {}", v.title, t.kind));
            format!("{} {n}｜規則：{want}｜App：{got}｜AI 原話：{raw}｜價 {px}（實際 {}）VWAP {vw:?}（實際 {:.0}）{}\n      {see}", if want.split('（').next() == Some(&got) { "✓" } else { "✗" }, st.price, st.levels.vwap, if v.blocks.is_empty() { String::new() } else { format!("｜擋下：{}", v.blocks.join("；")) })
        } };
        out.lock().unwrap().insert(n, line);
    }); });
    let o = out.into_inner().unwrap(); for l in o.values() { println!("{l}"); } println!("{} 張，{} 張一致", o.len(), o.values().filter(|l| l.starts_with('✓')).count());
}
