export async function runOpenAI(prompt, schema, { model, effort }, request = fetch) {
  const key = process.env.OPENAI_API_KEY;
  if (!key) throw Error("OPENAI_API_KEY 尚未設定。");
  const response = await request("https://api.openai.com/v1/responses", {
    method:"POST",
    headers:{"content-type":"application/json",authorization:"Bearer " + key},
    signal:AbortSignal.timeout(60000),
    body:JSON.stringify({
      model,input:prompt,store:false,reasoning:{effort},
      text:{format:{type:"json_schema",name:"practice_decision",strict:true,schema}}
    })
  });
  if (!response.ok) throw Error("AI API 請求失敗 " + response.status);
  const body = await response.json();
  if (body.status !== "completed") throw Error("AI 回覆未完成。");
  const text = (body.output || []).filter(item=>item.type==="message")
    .flatMap(item=>item.content || []).filter(item=>item.type==="output_text").map(item=>item.text).join("");
  let raw;
  try { raw=JSON.parse(text); } catch { throw Error("AI API JSON 無效。"); }
  return {raw,model:body.model,usage:body.usage,cliVersion:undefined};
}
