//! 1 分K：讀 data/*.csv.gz、從 Yahoo 補資料。
use crate::{cal::*, indicator::Bar};
use std::{collections::BTreeMap, fs, io::Read, path::{Path, PathBuf}, time::Duration};
pub type Bars = BTreeMap<i64, Bar>;
type Res<T> = Result<T, String>;

pub fn iso(s: &str) -> Option<i64> {
    let n = |a: usize, b: usize| s.get(a..b)?.parse::<i64>().ok();
    Some(days(n(0, 4)?, n(5, 7)?, n(8, 10)?) * DAY + n(11, 13)? * 60 * MIN + n(14, 16)? * MIN)
}
fn read_gz(f: &Path) -> Res<Vec<Bar>> {
    let mut s = String::new();
    flate2::read::MultiGzDecoder::new(fs::File::open(f).map_err(|e| e.to_string())?).read_to_string(&mut s).map_err(|e| e.to_string())?;
    let mut it = s.trim_start_matches('\u{feff}').lines();
    let head: Vec<&str> = it.next().unwrap_or("").split(',').map(str::trim).collect();
    let col = |n: &str| head.iter().position(|h| *h == n).ok_or(format!("{} 缺欄位 {n}", f.display()));
    let (t, o, h, l, c, v) = (col("timestamp_utc")?, col("open")?, col("high")?, col("low")?, col("close")?, col("volume")?);
    Ok(it.filter_map(|x| {
        let f: Vec<&str> = x.split(',').collect(); let n = |i: usize| f.get(i)?.trim().parse::<f64>().ok();
        Some(Bar { ms: iso(f.get(t)?)?, o: n(o)?, h: n(h)?, l: n(l)?, c: n(c)?, v: n(v)? })
    }).collect())
}
/// since：只讀結束日在這之後的檔案（檔名有起訖日）
pub fn load_repo(dir: &Path, sym: &str, since: i64) -> Bars {
    let from = { let (y, m, d) = civil((since - DAY).max(0) / DAY); y * 10_000 + m * 100 + d };
    let end = |n: &str| n.rsplit(['-', '_', '.']).find_map(|p| (p.len() == 8).then(|| p.parse::<i64>().ok()).flatten().filter(|x| (20_200_000..21_000_000).contains(x))).unwrap_or(99_999_999);
    let mut files: Vec<PathBuf> = fs::read_dir(dir).into_iter().flatten().flatten().map(|e| e.path()).filter(|p| {
        let n = p.file_name().unwrap_or_default().to_string_lossy(); n.starts_with(&format!("{sym}_1m_")) && n.ends_with(".csv.gz") && end(&n) >= from }).collect();
    files.sort_by_key(|p| { let n = p.file_name().unwrap_or_default().to_string_lossy().to_string(); (!n.contains("continuous"), n) });
    let mut out = Bars::new();
    for f in files { for b in read_gz(&f).unwrap_or_default() { if b.ms >= since { out.entry(b.ms).or_insert(b); } } }
    out
}

fn agent() -> ureq::Agent {
    use ureq::tls::*;
    ureq::Agent::config_builder().timeout_global(Some(Duration::from_secs(20))).user_agent("Mozilla/5.0")
        .tls_config(TlsConfig::builder().provider(TlsProvider::NativeTls).root_certs(RootCerts::PlatformVerifier).build()).build().into()
}
/// 1 分K 只有最近 30 天，每次最多 7 天
fn yahoo(a: &ureq::Agent, symbol: &str, from: i64, to: i64, now: i64) -> Res<Bars> {
    let mut out = Bars::new(); let mut x = from;
    while x < to {
        let y = to.min(x + 6 * DAY);
        let u = format!("https://query1.finance.yahoo.com/v8/finance/chart/{}?interval=1m&period1={}&period2={}&includePrePost=true", symbol.replace('=', "%3D"), x / 1000, y / 1000);
        let s = a.get(&u).call().map_err(|e| format!("Yahoo {symbol} {e}"))?.body_mut().read_to_string().map_err(|e| e.to_string())?;
        let j: serde_json::Value = serde_json::from_str(&s).map_err(|e| e.to_string())?;
        let r = &j["chart"]["result"][0]; let q = &r["indicators"]["quote"][0];
        for (i, t) in r["timestamp"].as_array().into_iter().flatten().enumerate() {
            let t = t.as_i64().unwrap_or(1); let g = |k: &str| q[k][i].as_f64();
            let (0, Some(o), Some(h), Some(l), Some(c)) = (t % 60, g("open"), g("high"), g("low"), g("close")) else { continue }; // 不是整分鐘＝還沒走完
            if t * 1000 < now - 12 * MIN { out.entry(t * 1000).or_insert(Bar { ms: t * 1000, o, h, l, c, v: g("volume").unwrap_or(0.0) }); }
        }
        x += 6 * DAY;
    }
    Ok(out)
}
/// 依交易日取當時的主力合約；已下市的合約用連續代號補，換月前缺的幾小時用下一個合約扣價差接上
pub fn yahoo_front(sym: &str, from: i64, to: i64) -> Res<Bars> {
    let ag = agent(); let (mut out, mut a) = (Bars::new(), from);
    while a < to {
        let con = front(trade_key(a)); let mut b = a;
        while b < to && front(trade_key(b)) == con { b += 60 * MIN; }
        b = b.min(to);
        let bars = match yahoo(&ag, &format!("{sym}{con}.CME"), a, b, to) {
            Ok(x) if !x.is_empty() => x,
            _ => {
                let mut cont: Vec<Bar> = yahoo(&ag, &format!("{sym}=F"), a, b, to)?.into_values().collect();
                let next = yahoo(&ag, &format!("{sym}{}.CME", front(roll_key(trade_key(b)))), a, b, to)?;
                let had = cont.len();
                while cont.last().is_some_and(|x| next.get(&x.ms).is_some_and(|y| y.c == x.c && y.o == x.o)) { cont.pop(); }
                let mut sp: Vec<f64> = cont.iter().filter_map(|x| next.get(&x.ms).map(|y| y.c - x.c)).collect();
                sp = sp.split_off(sp.len().saturating_sub(60)); sp.sort_by(f64::total_cmp);
                if let (Some(d), Some(last), true) = (sp.get(sp.len() / 2), cont.last().map(|x| x.ms), cont.len() < had) {
                    let d = (d * 4.0).round() / 4.0;
                    cont.extend(next.values().filter(|x| x.ms > last).map(|x| Bar { o: x.o - d, h: x.h - d, l: x.l - d, c: x.c - d, ..*x }));
                }
                cont.into_iter().map(|b| (b.ms, b)).collect()
            }
        };
        for (k, v) in bars { out.entry(k).or_insert(v); }
        a = b;
    }
    Ok(out)
}
