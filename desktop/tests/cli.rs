//! 呼叫 AI 命令列程式：PATH 尋找（含 Windows 的 .cmd）、送出圖片、讀回答、錯誤訊息
use nq_trade_desk::ai;
use std::{env, fs, path::PathBuf};
fn install(d: &PathBuf, name: &str, answer: &str, code: i32) {
    fs::write(d.join(format!("{name}.out")), answer).unwrap(); let base = d.join(name).display().to_string();
    if cfg!(windows) { fs::write(d.join(format!("{name}.cmd")), format!("@echo off\r\nfindstr x > \"%~dp0{name}.in\"\r\ntype \"%~dp0{name}.out\"\r\nexit /b {code}\r\n")).unwrap(); }
    else { let p = d.join(name); fs::write(&p, format!("#!/bin/sh\ncat > '{base}.in'\necho \"$@\" > '{base}.args'\ncat '{base}.out'\nexit {code}\n")).unwrap(); #[cfg(unix)] { use std::os::unix::fs::PermissionsExt; fs::set_permissions(&p, fs::Permissions::from_mode(0o755)).unwrap(); } }
}
#[test]
fn calls_cli() {
    let d = env::temp_dir().join(format!("nqdesk 測試 {}", std::process::id())); fs::create_dir_all(&d).unwrap(); let old = env::var_os("PATH").unwrap_or_default();
    env::set_var("PATH", env::join_paths(std::iter::once(d.clone()).chain(env::split_paths(&old))).unwrap()); let png = [137u8, 80, 78, 71, 0, 255];
    let res = |t: &str, e: bool| serde_json::json!({ "type": "result", "is_error": e, "result": t }).to_string() + "\n";
    install(&d, "claude", &(String::from("{\"type\":\"system\"}\n") + &res("```json\n{\"readable\":true,\"price\":123.5,\"reason\":\"收回前日低\"}\n```", false)), 0);
    let l = ai::look("claude", &png, "看盤 \"引號\" & | <x>", &d).unwrap(); assert_eq!((l.price, l.reason.as_str()), (Some(123.5), "收回前日低"));
    let j: serde_json::Value = serde_json::from_str(fs::read_to_string(d.join("claude.in")).unwrap().trim()).unwrap(); let c = &j["message"]["content"];
    assert_eq!((c[0]["source"]["data"].as_str(), c[1]["text"].as_str()), (Some(ai::b64(&png).as_str()), Some("看盤 \"引號\" & | <x>")));
    install(&d, "claude", &res("Not logged in · Please run /login", true), 1); assert!(ai::look("claude", &png, "x", &d).unwrap_err().contains("Not logged in"));
    install(&d, "claude", "", 0); assert!(ai::look("claude", &png, "x", &d).unwrap_err().contains("沒有回傳"));
    install(&d, "codex", "好的 {\"readable\":false,\"reason\":\"空白\"}", 0); assert_eq!(ai::look("codex", &png, "x", &d).unwrap().reason, "空白"); assert!(!d.join("ai/screen.png").exists(), "截圖用完要刪");
    env::set_var("PATH", ""); for k in ["HOME", "USERPROFILE", "APPDATA"] { env::set_var(k, d.join("none")); } assert!(ai::look("codex", &png, "x", &d).unwrap_err().contains("找不到 codex")); let _ = fs::remove_dir_all(d);
}
