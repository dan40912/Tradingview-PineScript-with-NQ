const $ = (s) => document.querySelector(s);
window.desk.on(({ type, data }) => {
    if (type !== "nav") return; if (document.activeElement !== $("#url")) $("#url").value = data.url || "";
    $("#back").disabled = !data.back; $("#fwd").disabled = !data.fwd;
});
$("#nav").onsubmit = async (e) => { e.preventDefault(); const r = await window.desk.cmd("open", $("#url").value); $("#msg").textContent = r.err || ""; if (!r.err) $("#url").blur(); };
$("#url").onfocus = () => $("#url").select();
for (const id of ["back", "fwd", "reload"]) $("#" + id).onclick = () => window.desk.cmd(id);
window.desk.cmd("init").then((r) => { if (r.settings.url) $("#url").value = r.settings.url; else $("#url").focus(); });
