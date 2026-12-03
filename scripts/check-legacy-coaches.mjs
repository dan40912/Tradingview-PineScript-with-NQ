import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { createHash } from "node:crypto";
import "../public/replay/sim.js";

// Private fixtures remain in the original checkout; never copy them to public/.
const original=path.resolve(process.argv[2] || "C:/Users/dan40/Documents/GitHub/GOOD-TRADER-handoff/paper_trading/good_trader");
const requireOriginal=createRequire(path.join(original,"coach_selftest.js"));
const requireHere=createRequire(import.meta.url);
const vendored=new Map();
for (const name of ["value-coach","rr-coach","auto-coach"]) {
  const source=fs.readFileSync(path.join(original,name+".js"));
  const local=fs.readFileSync(new URL("../research/vendor/"+name+".cjs",import.meta.url));
  if (!source.equals(local)) throw Error("原型規則不一致："+name);
  const browserCopy=fs.readFileSync(new URL("../public/replay/legacy/"+name+".js",import.meta.url));
  if (!source.equals(browserCopy)) throw Error("瀏覽器原型規則不一致："+name);
  console.log(name+" sha256 "+createHash("sha256").update(local).digest("hex"));
  vendored.set("./"+name+".js",requireHere("../research/vendor/"+name+".cjs"));
}
function resolve(request) {
  if (request==="./sim.js") return globalThis.ExamSim;
  return vendored.has(request)?vendored.get(request):requireOriginal(request);
}
const test=fs.readFileSync(path.join(original,"coach_selftest.js"),"utf8");
const testModule={exports:{}};
resolve.main=testModule;
new Function("require","__dirname","module",test)(resolve,original,testModule);
