//! Windows 執行檔的圖示和版本資訊
fn main() {
    println!("cargo:rerun-if-changed=ui");
    if std::env::var("CARGO_CFG_TARGET_OS").as_deref() == Ok("windows") {
        let mut r = winresource::WindowsResource::new(); r.set_icon("ui/icon.ico").set_manifest_file("ui/app.manifest").set("ProductName", "NQ Trade Desk").set("FileDescription", "NQ Trade Desk").set_language(0x0404);
        r.compile().expect("圖示資源");
    }
}
