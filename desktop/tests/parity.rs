//! 和 JS 版判斷引擎逐筆、逐狀態對帳。參考檔由 tests/parity_ref.js 產生。
use nq_trade_desk::{advisor::*, cal::*, data::*};
use serde_json::{json, Value};
use std::{collections::BTreeMap, path::PathBuf};

fn data() -> PathBuf { PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../data") }
fn near(a: &Value, b: &Value, at: &str) -> Result<(), String> {
    match (a, b) {
        (Value::Number(x), Value::Number(y)) if (x.as_f64().unwrap() - y.as_f64().unwrap()).abs() < 1e-6 => Ok(()),
        (Value::Array(x), Value::Array(y)) if x.len() == y.len() => x.iter().zip(y).enumerate().try_for_each(|(i, (p, q))| near(p, q, &format!("{at}[{i}]"))),
        (Value::Object(x), Value::Object(y)) => x.keys().chain(y.keys()).try_for_each(|k| near(x.get(k).unwrap_or(&Value::Null), y.get(k).unwrap_or(&Value::Null), &format!("{at}.{k}"))),
        _ if a == b => Ok(()),
        _ => Err(format!("{at}：JS {a}｜Rust {b}")),
    }
}
#[test]
fn same_as_js() {
    let Ok(r) = std::env::var("PARITY_REF") else { eprintln!("沒有 PARITY_REF，略過"); return };
    let r: Value = serde_json::from_str(&std::fs::read_to_string(r).unwrap()).unwrap();
    let (nq, es) = (load_repo(&data(), "NQ", 0), load_repo(&data(), "ES", 0));
    assert_eq!(nq.len() as i64, r["bars"], "NQ 根數");
    let mut a = Advisor::new(&Acct { base: 4.0, ..Default::default() });
    let shots: BTreeMap<i64, &Value> = r["shots"].as_array().unwrap().iter().map(|s| (s["barMs"].as_i64().unwrap(), s)).collect();
    let (mut j, mut ds, mut n) = (es.values().peekable(), vec![], 0);
    for b in nq.values() {
        while let Some(e) = j.next_if(|e| e.ms <= b.ms) { a.es(e); }
        // 測的是規則，不讓停機擋住後面的單
        if !a.e.halted.is_empty() { a.e.resume(); }
        a.nq(b);
        if let Some(s) = shots.get(&b.ms) {
            let mut got = serde_json::to_value(a.state().unwrap()).unwrap();
            for k in ["now", "mode", "waiting", "err"] { got.as_object_mut().unwrap().remove(k); }
            let t = got["trades"].as_array().unwrap(); got["trades"] = Value::Array(t[t.len().saturating_sub(5)..].to_vec());
            near(s, &got, &format!("{} {}", trade_key(b.ms), hhmm(b.ms))).unwrap(); n += 1;
        }
        if et(b.ms).1 == 1000 { let s = a.state().unwrap(); ds.extend(s.today.into_iter().map(|c| json!([c.key, hhmm(c.ms), c.kind, c.dir, c.take, c.entry, c.qty, c.why, c.no, c.exit, c.result, c.usd]))); }
    }
    let want = r["decisions"].as_array().unwrap();
    for (w, g) in want.iter().zip(&ds) { near(w, g, "決策").unwrap(); }
    assert_eq!(want.len(), ds.len(), "決策筆數");
    let plans = r["plans"].as_u64().unwrap();
    println!("{} 根 K 棒、{} 個決策（其中 {} 筆成交）、{n} 個完整畫面狀態、{plans} 天計畫：全部相同", nq.len(), ds.len(), ds.iter().filter(|d| d[4] == true).count());
    assert_eq!(n, shots.len(), "狀態個數");
}
