// 封裝 Windows 版：把 App、判斷引擎、指標、行情資料放進同一個資料夾，解壓縮就能執行。npm run pack:win
const fs = require("fs"), path = require("path"), R = path.join(__dirname, ".."), ST = path.join(__dirname, "build", "stage"), OUT = path.join(__dirname, "dist");
(async () => {
    const { packager } = await import("@electron/packager"), pk = require("./package.json");
    fs.rmSync(ST, { recursive: true, force: true }); fs.mkdirSync(ST, { recursive: true });
    const cp = (from, to, ok = () => true) => { fs.mkdirSync(path.join(ST, to), { recursive: true }); for (const f of fs.readdirSync(from)) if (ok(f) && fs.statSync(path.join(from, f)).isFile()) fs.copyFileSync(path.join(from, f), path.join(ST, to, f)); };
    cp(__dirname, ".", (f) => ["main.js", "preload.js", "ai.js"].includes(f)); cp(path.join(__dirname, "panel"), "panel");
    cp(path.join(R, "autotrade"), "autotrade", (f) => ["advisor.js", "engine.js", "calendar.js", "data.js", "feed.js", "config.json"].includes(f));
    cp(path.join(R, "tradovate"), "tradovate", (f) => f.endsWith(".js")); cp(path.join(R, "data"), "data", (f) => f.endsWith(".csv.gz"));
    for (const d of ["cross-spawn", "path-key", "shebang-command", "shebang-regex", "which", "isexe"]) fs.cpSync(path.join(__dirname, "node_modules", d), path.join(ST, "node_modules", d), { recursive: true });
    fs.writeFileSync(path.join(ST, "package.json"), JSON.stringify({ name: pk.name, productName: pk.productName, version: pk.version, description: pk.description, author: pk.author, main: pk.main }));
    const [dir] = await packager({ dir: ST, out: OUT, overwrite: true, platform: process.argv[2] || "win32", arch: "x64", electronVersion: pk.devDependencies.electron, name: "NQ Trade Desk", executableName: "NQTradeDesk", prune: false, asar: false, appCopyright: "" });
    const loc = path.join(dir, "locales"); if (fs.existsSync(loc)) for (const f of fs.readdirSync(loc)) if (!/^(en-US|zh-TW|zh-CN)\.pak$/.test(f)) fs.unlinkSync(path.join(loc, f));
    console.log(dir);
})();
