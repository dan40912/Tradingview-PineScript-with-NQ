#![cfg_attr(not(any(debug_assertions, feature = "testhook")), windows_subsystem = "windows")]
use std::{env, path::PathBuf};

fn data_dir() -> PathBuf {
    if let Some(d) = env::var_os("NQDESK_DATA") { return d.into(); }
    let base = if cfg!(windows) { env::var_os("LOCALAPPDATA").map(PathBuf::from) } else { env::var_os("HOME").map(|h| PathBuf::from(h).join(".local/share")) };
    base.unwrap_or_else(env::temp_dir).join("NQTradeDesk")
}
/// 歷史 1 分K：放在執行檔旁邊的 data；開發時用專案裡的
fn repo_dir() -> PathBuf {
    let near = env::current_exe().ok().and_then(|e| Some(e.parent()?.join("data"))).filter(|d| d.is_dir());
    near.unwrap_or_else(|| PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../data"))
}
fn main() {
    if let Err(e) = nq_trade_desk::app::check_webview().and_then(|_| nq_trade_desk::app::run(data_dir(), repo_dir())) { nq_trade_desk::app::fatal(&e); std::process::exit(1); }
}
