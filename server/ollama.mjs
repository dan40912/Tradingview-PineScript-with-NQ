export async function runOllama(prompt, schema, {model}, request = fetch) {
  const response = await request("http://127.0.0.1:11434/api/chat", {
    method:"POST",headers:{"content-type":"application/json"},signal:AbortSignal.timeout(60000),
    body:JSON.stringify({model,messages:[{role:"user",content:prompt}],format:schema,stream:false})
  });
  if (!response.ok) throw Error("本機模型請求失敗 " + response.status);
  const body=await response.json();
  if (body.done !== true || typeof body.message?.content !== "string") throw Error("本機模型回覆未完成。");
  let raw;
  try {raw=JSON.parse(body.message.content);} catch {throw Error("本機模型 JSON 無效。");}
  return {raw,model:body.model || model,usage:{input_tokens:body.prompt_eval_count,output_tokens:body.eval_count}};
}
