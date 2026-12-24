//! 把關規則、排程、即時行情、AI 回答解析
use nq_trade_desk::{advisor::*, ai, app::to_url, cal::*, data::*, engine::*, indicator::Bar, judge::*, runner::*};
use std::{io::{Read, Write}, net::TcpStream, path::{Path, PathBuf}, sync::{atomic::AtomicBool, mpsc, Arc}, time::Duration};

fn repo() -> PathBuf { Path::new(env!("CARGO_MANIFEST_DIR")).join("../data") }
fn et_ms(y: i64, m: i64, d: i64, min: i64) -> i64 { let t = days(y, m, d) * DAY + min * MIN; t - et_offset(t + 5 * 60 * MIN) * MIN }
fn tmp(n: &str) -> PathBuf { let d = std::env::temp_dir().join(format!("nqdesk-{n}-{}", std::process::id())); let _ = std::fs::remove_dir_all(&d); std::fs::create_dir_all(&d).unwrap(); d }
/// 2026-12-16 09:40 左右的真實狀態
fn state_at(key: (i64, i64, i64), min: i64) -> State {
    let now = et_ms(key.0, key.1, key.2, min); let lo = now - 45 * DAY; let (nq, es) = (load_repo(&repo(), "NQ", lo), load_repo(&repo(), "ES", lo));
    let mut a = Advisor::new(&Acct { start_key: trade_key(now), ..Default::default() }); let mut j = es.values().peekable();
    for b in nq.values().take_while(|b| b.ms < now) { while let Some(e) = j.next_if(|e| e.ms <= b.ms) { a.es(e); } a.nq(b); }
    State { now, mode: "delayed", ..a.state().unwrap() }
}
fn good(s: &State) -> Look { // I2：依開盤位置做，現價放在價值區中間
    let l = &s.levels; let short = s.open.unwrap() > l.vah;
    Look { readable: true, symbol: "NQ1!".into(), interval: "5".into(), price: Some(((l.val + l.vah) / 2.0 * 4.0).round() / 4.0 + 0.1), setup: "I2".into(), dir: if short { "空" } else { "多" }.into(), state: "成立".into(), checks: vec![Check { rule: "收回".into(), ok: true, seen: "".into() }], ..Default::default() }
}

#[test]
fn calendar() {
    assert_eq!((front(20261223), front(20260908), roll_key(20261223)), ("H27".into(), "U26".into(), 20270316));
    for (k, h) in [(20261225, true), (20261224, false), (20260403, true), (20261126, true), (20260703, true), (20260525, true), (20250109, true), (20261216, false)] { assert_eq!(us_holiday(k), h, "{k}"); }
    assert_eq!(et(et_ms(2026, 7, 1, 570)), (20260701, 570)); assert_eq!(et(et_ms(2026, 12, 1, 570)), (20261201, 570));
    assert_eq!(last_rth_close(et_ms(2026, 12, 16, 575)), et_ms(2026, 12, 15, 959)); assert_eq!(last_rth_close(et_ms(2026, 12, 16, 1090)), et_ms(2026, 12, 16, 959)); assert_eq!(last_rth_close(et_ms(2026, 12, 21, 100)), et_ms(2026, 12, 18, 959));
}
#[test]
fn schedule_and_windows() {
    let t = et_ms(2026, 12, 16, 575);
    assert_eq!(next_look(t, 5), t + 6_000); assert_eq!(next_look(t + 6_000, 5), t + 5 * MIN + 6_000); assert_eq!(next_look(t + 10_000, 1), t + MIN + 6_000);
    let w = |m| window(et_ms(2026, 12, 16, m)); assert_eq!((w(574), w(575), w(600), w(605), w(690), w(700), w(1084), w(1085)), (None, Some(false), None, Some(false), Some(false), None, None, Some(true)));
    assert_eq!(window(et_ms(2026, 12, 25, 600)), None, "聖誕節"); assert_eq!(window(et_ms(2026, 12, 18, 1100)), None, "週五晚上"); assert_eq!(window(et_ms(2026, 12, 20, 1100)), Some(true), "週日晚上"); assert_eq!(window(et_ms(2026, 12, 15, 605)), None, "換月日");
    assert!(watching(et_ms(2026, 12, 16, 570)) && !watching(et_ms(2026, 12, 16, 720)) && watching(et_ms(2026, 12, 16, 60)));
}
#[test]
fn gate_blocks_what_ai_gets_wrong() {
    let s = state_at((2026, 12, 16), 580); let now = s.now; let run = |l: Look, tk: &[Ticket], now: i64| judge(l, &Ctx { now, practice: false, state: Some(&s), tickets: tk });
    let v = run(good(&s), &[], now); let t = v.ticket.clone().expect(&format!("{:?}", v.blocks)); let d = t.dir as f64;
    assert_eq!((t.tp - t.entry, t.sl - t.entry, t.entry * 4.0 % 1.0), (55.0 * d, -145.0 * d, 0.0)); assert_eq!((t.qty, t.sym.as_str(), t.deadline), (s.size.qty, "MNQH7", et_ms(2026, 12, 16, 750))); assert!(!t.unchecked);
    let no = |name: &str, f: &dyn Fn(&mut Look), want: &str| { let mut l = good(&s); f(&mut l); let v = run(l, &[], now); assert!(v.ticket.is_none() && v.side == 0, "{name} 沒擋下"); assert!(v.blocks.iter().any(|b| b.contains(want)), "{name}：{:?}", v.blocks); };
    no("方向相反", &|l| l.dir = if l.dir == "空" { "多" } else { "空" }.into(), "方向相反");
    no("延遲行情", &|l| l.delayed = Some(true), "延遲");
    no("商品不對", &|l| l.symbol = "ES1!".into(), "不是 NQ");
    no("條件自相矛盾", &|l| l.checks[0].ok = false, "自己列的條件");
    no("價格不在價值區", &|l| l.price = Some(s.levels.vah + 40.0), "還沒收回");
    no("價格讀錯", &|l| l.price = Some(2_600.0), "差太多");
    no("前高空做多", &|l| { l.setup = "前高空".into(); l.dir = "多".into(); }, "只能做空");
    no("前低多看不到 VWAP", &|l| { l.setup = "前低多".into(); l.dir = "多".into(); }, "VWAP");
    no("前低多逆勢", &|l| { l.setup = "前低多".into(); l.dir = "多".into(); l.vwap = l.price.map(|p| p + 20.0); }, "逆勢");
    no("沒有 ES", &|l| { l.setup = "早盤夜低多".into(); l.dir = "多".into(); }, "ES");
    no("亞洲盤的點", &|l| { l.setup = "亞洲VAL多".into(); l.dir = "多".into(); l.es_ok = Some(true); }, "進場時段");
    assert!(run(good(&s), &[], et_ms(2026, 12, 16, 600)).blocks[0].contains("進場時段"), "10:00 不進");
    assert!(run(good(&s), &[t.clone()], now + 5 * MIN).blocks[0].contains("已經出現過"));
    let other = Ticket { kind: "前低多".into(), ..t.clone() }; assert!(run(good(&s), &[other.clone()], now + 5 * MIN).blocks[0].contains("已有持倉"));
    let mut lost = other; let sl = lost.sl; finish(&mut lost, sl, "止損", now); assert!(run(good(&s), &[lost], now + 5 * MIN).blocks[0].contains("每日上限"));
    let mut l = good(&s); l.readable = false; assert_eq!(run(l, &[], now).title, "看不到圖表");
    let mut l = good(&s); l.state = "準備".into(); let v = run(l, &[], now); assert!(v.ticket.is_none() && v.lean != 0);
    let mut l = good(&s); l.setup = "突破追多".into(); assert_eq!(run(l, &[], now).title, "觀望", "計畫以外的點不做");
    // 停止下單、即時模式要規則引擎同意、還沒有今天價位要標示
    let h = State { halted: "連續 3 筆止損".into(), ..s.clone() }; assert!(judge(good(&s), &Ctx { now, practice: false, state: Some(&h), tickets: &[] }).blocks[0].contains("停止下單"));
    let r = State { mode: "realtime", today: vec![], ..s.clone() }; assert!(judge(good(&s), &Ctx { now, practice: false, state: Some(&r), tickets: &[] }).blocks[0].contains("規則引擎"));
    let old = State { bar_ms: now - 3 * DAY, ..s.clone() }; let v = judge(good(&s), &Ctx { now, practice: false, state: Some(&old), tickets: &[] }); assert!(v.ticket.unwrap().unchecked && !v.warns.is_empty());
    assert!(judge(good(&s), &Ctx { now: et_ms(2026, 12, 19, 100), practice: true, state: None, tickets: &[] }).ticket.unwrap().practice, "練習模式不看時間");
}
#[test]
fn position_check() {
    let s = state_at((2026, 12, 16), 580); let t = judge(good(&s), &Ctx { now: s.now, practice: false, state: Some(&s), tickets: &[] }).ticket.unwrap(); let d = t.dir as f64;
    let run = |p: Position, tk: &[Ticket]| judge(Look { readable: true, price: Some(t.entry), position: Some(p), ..Default::default() }, &Ctx { now: s.now + MIN, practice: false, state: Some(&s), tickets: tk }).issues;
    let ok = Position { symbol: "MNQH7".into(), dir: if d > 0.0 { "多" } else { "空" }.into(), qty: Some(t.qty as f64), entry: Some(t.entry), tp: Some(t.tp), sl: Some(t.sl) };
    assert!(run(ok.clone(), &[t.clone()]).is_empty()); assert!(run(ok.clone(), &[])[0].contains("不在計畫內"));
    let bad = run(Position { symbol: "NQH7".into(), sl: None, tp: Some(t.entry + 200.0 * d), ..ok.clone() }, &[t.clone()]); assert!(bad.len() == 3 && bad[0].contains("口數太大") && bad[1].contains("停損") && bad[2].contains("止盈"), "{bad:?}");
    assert!(run(Position { sl: Some(t.entry - 300.0 * d), ..ok }, &[t.clone()])[0].contains("停損太遠"));
}
#[test]
fn settle_with_bars() {
    let bar = |i: i64, l: f64, h: f64| Bar { ms: i * MIN, o: 100.0, h, l, c: 100.0, v: 1.0 }; let t = Ticket { ms: 10 * MIN + 8_000, dir: 1, qty: 2, entry: 100.0, tp: 155.0, sl: -45.0, deadline: 60 * MIN, ..Default::default() };
    let mut a = t.clone(); assert!(!settle(&mut a, &[bar(9, 90.0, 110.0), bar(10, 90.0, 400.0), bar(11, 90.0, 110.0)]), "進場那一分鐘的高點可能在進場前，不算");
    assert!(settle(&mut a, &[bar(9, 90.0, 110.0), bar(11, 90.0, 110.0), bar(12, 90.0, 160.0)])); assert_eq!((a.result.as_str(), a.pts, a.usd, a.sure), ("止盈", Some(55.0), Some((110.0 - 4.8) * 2.0), true));
    let mut b = t.clone(); assert!(settle(&mut b, &[bar(9, 90.0, 110.0), bar(12, -50.0, 160.0)])); assert_eq!(b.result, "止損", "同一根都碰到算止損");
    let mut c = t.clone(); assert!(settle(&mut c, &[bar(9, 90.0, 110.0), bar(59, 90.0, 110.0)])); assert_eq!(c.result, "時間到");
    let mut d = t; assert!(seen_result(&mut d, "止盈", 20 * MIN) && !d.sure); assert!(settle(&mut d, &[bar(9, 90.0, 110.0), bar(12, -50.0, 100.0)]) && d.result == "止損", "K 棒的結果蓋掉 AI 看圖");
}
#[test]
fn ai_answers() {
    let l = ai::parse("好的：\n```json\n{\"readable\":true,\"price\":\"29,600.25\",\"vwap\":null,\"es_ok\":null,\"delayed\":null,\"checks\":[{\"rule\":\"a\",\"ok\":null,\"seen\":5}],\"position\":null,\"ticket\":null,\"多的欄位\":1}\n```").unwrap();
    assert_eq!((l.price, l.vwap, l.checks[0].ok, l.ticket.as_str()), (Some(29600.25), None, false, "")); assert!(ai::parse("我不確定").is_err() && ai::parse("}{").is_err());
    assert_eq!((ai::b64(b"a"), ai::b64(b"ab"), ai::b64(b"abc"), ai::b64(&[255, 254, 253, 0])), ("YQ==".into(), "YWI=".into(), "YWJj".into(), "//79AA==".into()));
    let s = state_at((2026, 12, 16), 580); let p = |ok, pr| ai::prompt(&ai::Ask { now: s.now, practice: pr, levels_ok: ok, title: "NQ", state: Some(&s), prev: None, open: None, used: vec![] });
    assert!(p(true, false).contains("12/16 09:40") && p(true, false).contains("\"VAH\"") && !p(true, false).contains("\"VWAP\"")); assert!(!p(false, false).contains("\"VAH\"")); assert!(p(false, true).contains("回放練習"));
    for w in ["eq", "帳戶", "startKey"] { assert!(!p(true, false).contains(w), "不能把帳戶資料給 AI：{w}"); }
}
#[test]
fn urls() {
    for (a, b) in [("tradingview.com/chart/", "https://tradingview.com/chart/"), (" https://a.b/c?d=1 ", "https://a.b/c?d=1"), ("localhost:3000/x", "http://localhost:3000/x"), ("127.0.0.1:80", "http://127.0.0.1:80"), ("a.com:8443", "https://a.com:8443")] { assert_eq!(to_url(a).as_deref(), Some(b)); }
    for a in ["", "javascript:alert(1)", "file:///etc/passwd", "data:text/html,x", "nq 期貨", "abc", "https://", ".com"] { assert_eq!(to_url(a), None, "{a}"); }
}
/// 即時行情：補洞、切換模式、錯合約、訊號和示範日一致
#[test]
fn realtime_feed() {
    let dir = tmp("rt"); let at = |m| et_ms(2026, 9, 8, m); let lo = at(0) - 45 * DAY;
    let cut = |s: &str, a: i64, b: i64| -> Bars { load_repo(&repo(), s, lo).into_iter().filter(|(k, _)| *k >= a && *k < b).collect() };
    let mut r = Runner::new(&Acct { start_key: 20260908, ..Default::default() }, &dir); r.start(at(560), [cut("NQ", lo, at(0)), cut("ES", lo, at(0))], Default::default()).unwrap();
    assert_eq!(r.state(at(560)).unwrap().mode, "delayed");
    let (nq, es) = (cut("NQ", at(560), at(760)), cut("ES", at(560), at(760))); let mut sig = vec![];
    for m in 561..750 {
        let (t, k) = (at(m) + 1_500, at(m) - MIN);
        if let Some(b) = es.get(&k) { sig.extend(r.bar(t, "ES", *b, "ESU2026").into_iter().map(|s| (m, s))); } if let Some(b) = nq.get(&k) { sig.extend(r.bar(t + 300, "NQ", *b, "NQU2026").into_iter().map(|s| (m, s))); }
        if m == 563 { assert!(r.want(t).is_some(), "中間有洞要去補"); sig.extend(r.fetched(t, Ok([cut("NQ", at(0), at(561)), cut("ES", at(0), at(561))])).into_iter().map(|s| (m, s))); let s = r.state(t).unwrap(); assert_eq!((s.mode, s.waiting), ("realtime", 0)); }
    }
    let us: Vec<_> = sig.iter().filter(|x| x.0 > 570).map(|(m, s)| (*m, s.kind, s.dir, s.late)).collect(); assert_eq!(us, [(575, "前高空", -1, 1), (680, "I2", -1, 1)]);
    let b = *nq.values().last().unwrap(); r.bar(at(761), "NQ", Bar { ms: b.ms + MIN, ..b }, "NQZ2026"); assert!(r.err.contains("現在主力是 U26")); r.bar(at(761), "NQ", Bar { h: 1.0, ..b }, "NQU2026"); assert!(r.err.contains("格式"));
    assert!(r.cached(0).len() > 180, "收到的 K 棒有存下來"); assert_eq!(r.state(at(761)).unwrap().trades.len(), 3);
    assert!(Runner::new(&Acct::default(), &dir).start(at(0), Default::default(), Default::default()).is_err(), "資料不足要說");
    let _ = std::fs::remove_dir_all(dir);
}
#[test]
fn local_http() {
    let (tx, rx) = mpsc::channel(); let stop = Arc::new(AtomicBool::new(false)); let port = 18_000 + (std::process::id() % 2_000) as u16; serve(port, "secret-key".into(), tx, stop).unwrap();
    let send = |path: &str, body: &str| { let mut c = TcpStream::connect(("127.0.0.1", port)).unwrap(); c.write_all(format!("POST {path} HTTP/1.1\r\nHost: x\r\ncontent-length: {}\r\n\r\n{body}", body.len()).as_bytes()).unwrap(); let mut s = String::new(); let _ = c.read_to_string(&mut s); s.split(' ').nth(1).unwrap_or("").to_string() };
    let j = |k: &str| format!(r#"{{"key":"{k}","s":"NQ","x":"NQH2027","t":1798088280000,"o":1,"h":2,"l":1,"c":"2","v":3}}"#);
    assert_eq!((send("/bar", &j("secret-kex")), send("/bar", "{}"), send("/x", ""), send("/bar", r#"{"key":"secret-key","s":"YM"}"#), send("/bar", &"x".repeat(3000))), ("403".into(), "403".into(), "404".into(), "400".into(), "413".into()));
    assert!(rx.try_recv().is_err()); assert_eq!(send("/bar", &j("secret-key")), "200"); let Ok(Msg::Bar(s, b, x)) = rx.recv_timeout(Duration::from_secs(2)) else { panic!() }; assert_eq!((s.as_str(), b.c, b.ms, x.as_str()), ("NQ", 2.0, 1798088280000, "NQH2027"));
    assert!(serve(port, "k".into(), mpsc::channel().0, Default::default()).is_err(), "連接埠被占用要說");
    assert_eq!(Cfg::default().base_contracts, 4.0);
}
