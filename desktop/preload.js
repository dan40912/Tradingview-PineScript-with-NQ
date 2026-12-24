const { contextBridge, ipcRenderer } = require("electron");
contextBridge.exposeInMainWorld("desk", {
    cmd: (name, arg) => ipcRenderer.invoke("cmd", name, arg),
    on: (fn) => ipcRenderer.on("msg", (_, m) => fn(m))
});
