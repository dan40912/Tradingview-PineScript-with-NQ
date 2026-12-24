// 面板 ⇄ Rust 的溝通
(() => {
    const wait = new Map(), subs = []; let id = 0; const from = document.documentElement.dataset.view;
    window.__reply = (i, r) => { const f = wait.get(i); wait.delete(i); if (f) f(r); };
    window.__msg = (m) => subs.forEach((f) => f(m));
    window.desk = { cmd: (name, arg = null) => new Promise((ok) => { wait.set(++id, ok); window.ipc.postMessage(JSON.stringify({ id, from, name, arg })); }), on: (f) => subs.push(f) };
})();
