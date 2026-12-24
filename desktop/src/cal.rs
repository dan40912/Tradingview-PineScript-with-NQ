//! 美東時間、CME 交易日、換月、美股休市。
pub const MIN: i64 = 60_000;
pub const DAY: i64 = 86_400_000;

/// 1970-01-01 起的天數（公曆）。
pub fn days(y: i64, m: i64, d: i64) -> i64 {
    let y = if m <= 2 { y - 1 } else { y };
    let era = y.div_euclid(400);
    let yoe = y - era * 400;
    let doy = (153 * (if m > 2 { m - 3 } else { m + 9 }) + 2) / 5 + d - 1;
    era * 146_097 + yoe * 365 + yoe / 4 - yoe / 100 + doy - 719_468
}
pub fn civil(z: i64) -> (i64, i64, i64) {
    let z = z + 719_468;
    let era = z.div_euclid(146_097);
    let doe = z - era * 146_097;
    let yoe = (doe - doe / 1460 + doe / 36_524 - doe / 146_096) / 365;
    let doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    let mp = (5 * doy + 2) / 153;
    let m = if mp < 10 { mp + 3 } else { mp - 9 };
    (yoe + era * 400 + i64::from(m <= 2), m, doy - (153 * mp + 2) / 5 + 1)
}
/// 0＝星期日
pub fn dow(y: i64, m: i64, d: i64) -> i64 { (days(y, m, d) + 4).rem_euclid(7) }
fn nth_dow(y: i64, m: i64, wd: i64, n: i64) -> i64 { 1 + (wd - dow(y, m, 1)).rem_euclid(7) + 7 * (n - 1) }

pub fn et_offset(ms: i64) -> i64 {
    let y = civil(ms.div_euclid(DAY)).0;
    let start = days(y, 3, nth_dow(y, 3, 0, 2)) * DAY + 7 * 60 * MIN;
    let end = days(y, 11, nth_dow(y, 11, 0, 1)) * DAY + 6 * 60 * MIN;
    if ms >= start && ms < end { -240 } else { -300 }
}
fn ymd(ms: i64) -> i64 { let (y, m, d) = civil(ms.div_euclid(DAY)); y * 10_000 + m * 100 + d }
/// 美東的（年月日, 當天第幾分鐘）
pub fn et(ms: i64) -> (i64, i64) { let t = ms + et_offset(ms) * MIN; (ymd(t), t.rem_euclid(DAY) / MIN) }
/// 交易日：美東 18:00 起算
pub fn trade_key(ms: i64) -> i64 { ymd(ms + et_offset(ms) * MIN + 6 * 60 * MIN) }
pub fn hhmm(ms: i64) -> String { let m = et(ms).1; format!("{:02}:{:02}", m / 60, m % 60) }
pub fn split(k: i64) -> (i64, i64, i64) { (k / 10_000, k / 100 % 100, k % 100) }

fn code(m: i64) -> &'static str { match m { 3 => "H", 6 => "M", 9 => "U", _ => "Z" } }
/// 換月：3／6／9／12 月第三個星期五當週的星期二
fn roll_day(y: i64, m: i64) -> i64 { y * 10_000 + m * 100 + nth_dow(y, m, 5, 3) - 3 }
pub fn is_roll(k: i64) -> bool { let (y, m, _) = split(k); m % 3 == 0 && roll_day(y, m) == k }
fn next_quarter(y: &mut i64, m: &mut i64) { *m += 3; if *m > 12 { *m = 3; *y += 1; } }
/// 例如 20261223 → H27
pub fn front(k: i64) -> String {
    let (mut y, m, _) = split(k);
    let mut m = (m + 2) / 3 * 3;
    if k >= roll_day(y, m) { next_quarter(&mut y, &mut m); }
    format!("{}{:02}", code(m), y % 100)
}
/// k 當天或之後的第一個換月日
pub fn roll_key(k: i64) -> i64 {
    let (mut y, m, _) = split(k);
    let mut m = (m + 2) / 3 * 3;
    while roll_day(y, m) < k { next_quarter(&mut y, &mut m); }
    roll_day(y, m)
}

pub fn us_holiday(k: i64) -> bool {
    if k == 20250109 { return true; } // 臨時休市（卡特國葬日）
    let (y, mo, d) = split(k);
    let wd = dow(y, mo, d);
    let fixed = |mon: i64, day: i64, sat: bool| {
        let w = dow(y, mon, day);
        mo == mon && ((d == day && w != 0 && w != 6) || (sat && w == 6 && d == day - 1) || (w == 0 && d == day + 1))
    };
    if fixed(1, 1, false) || fixed(6, 19, true) || fixed(7, 4, true) || fixed(12, 25, true) { return true; }
    let last_mon_may = 31 - (dow(y, 5, 31) - 1).rem_euclid(7);
    if wd == 1 && ((mo == 1 && d == nth_dow(y, 1, 1, 3)) || (mo == 2 && d == nth_dow(y, 2, 1, 3)) || (mo == 5 && d == last_mon_may) || (mo == 9 && d == nth_dow(y, 9, 1, 1))) { return true; }
    if wd == 4 && mo == 11 && d == nth_dow(y, 11, 4, 4) { return true; }
    // 耶穌受難日＝復活節前兩天
    let (a, b, c) = (y % 19, y / 100, y % 100);
    let (dd, e, g) = (b / 4, b % 4, (b - (b + 8) / 25 + 1) / 3);
    let h = (19 * a + b - dd - g + 15) % 30;
    let l = (32 + 2 * e + 2 * (c / 4) - h - c % 4) % 7;
    let m = (a + 11 * h + 22 * l) / 451;
    let t = h + l - 7 * m + 114;
    let gf = civil(days(y, t / 31, t % 31 + 1) - 2);
    (gf.1, gf.2) == (mo, d)
}
/// 有美股盤中時段的交易日
pub fn has_rth(k: i64) -> bool { let (y, m, d) = split(k); !matches!(dow(y, m, d), 0 | 6) && !us_holiday(k) }
/// 給定時間之前最近一次美股收盤（那天 15:59 那根的開始時間）
pub fn last_rth_close(now: i64) -> i64 {
    let mut t = now;
    loop {
        let (k, m) = et(t);
        if has_rth(k) && (m >= 960 || t != now) { return t - (m - 959) * MIN - t.rem_euclid(MIN); }
        t -= (m + 1) * MIN; // 前一天 23:59
    }
}
