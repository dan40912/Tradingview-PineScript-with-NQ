//! 只擷取左邊瀏覽器目前看得到的畫面（不含右邊面板、不含其他視窗）→ PNG
use wry::WebView;
pub type Done = Box<dyn FnOnce(Result<Vec<u8>, String>)>;

#[cfg(windows)]
pub fn capture(w: &WebView, done: Done) {
    use webview2_com::{CapturePreviewCompletedHandler, Microsoft::Web::WebView2::Win32::COREWEBVIEW2_CAPTURE_PREVIEW_IMAGE_FORMAT_PNG};
    use windows::Win32::{System::Com::{IStream, STATFLAG_NONAME, STATSTG, STREAM_SEEK_SET}, UI::Shell::SHCreateMemStream};
    use wry::WebViewExtWindows;
    fn read(s: &IStream) -> windows::core::Result<Vec<u8>> {
        unsafe {
            let mut st = STATSTG::default(); s.Stat(&mut st, STATFLAG_NONAME)?; s.Seek(0, STREAM_SEEK_SET, None)?;
            let mut b = vec![0u8; st.cbSize as usize]; let mut at = 0usize;
            while at < b.len() { let mut n = 0u32; s.Read(b[at..].as_mut_ptr().cast(), (b.len() - at) as u32, Some(&mut n)).ok()?; if n == 0 { break; } at += n as usize; }
            b.truncate(at); Ok(b)
        }
    }
    unsafe {
        let Some(s) = SHCreateMemStream(None) else { return done(Err("截圖失敗：記憶體不足".into())) };
        let (s2, slot) = (s.clone(), std::rc::Rc::new(std::cell::RefCell::new(Some(done)))); let back = slot.clone();
        let h = CapturePreviewCompletedHandler::create(Box::new(move |r| { if let Some(d) = back.borrow_mut().take() { d(r.and_then(|_| read(&s2)).map_err(|e| format!("截圖失敗：{e}"))); } Ok(()) }));
        if let Err(e) = w.webview().CapturePreview(COREWEBVIEW2_CAPTURE_PREVIEW_IMAGE_FORMAT_PNG, &s, &h) { if let Some(d) = slot.borrow_mut().take() { d(Err(format!("截圖失敗：{e}"))); } }
    }
}
#[cfg(target_os = "linux")]
pub fn capture(w: &WebView, done: Done) {
    use webkit2gtk::{SnapshotOptions, SnapshotRegion, WebViewExt};
    use wry::WebViewExtUnix;
    w.webview().snapshot(SnapshotRegion::Visible, SnapshotOptions::NONE, gtk::gio::Cancellable::NONE, move |r| {
        done(r.map_err(|e| e.to_string()).and_then(|s| { let i = cairo::ImageSurface::try_from(s).map_err(|_| "截圖格式不對".to_string())?; let mut b = vec![]; i.write_to_png(&mut b).map_err(|e| e.to_string())?; Ok(b) }));
    });
}
#[cfg(not(any(windows, target_os = "linux")))]
pub fn capture(_: &WebView, done: Done) { done(Err("這個系統還不支援截圖".into())); }
