import {recompute} from '../shared/recompute.js';
document.getElementById('auditFile').onchange=async event=>{
  const status=document.getElementById('auditResult');
  try{const file=event.target.files[0];if(!file)return;if(file.size>5*1024*1024)throw Error('檔案超過 5 MB');const result=recompute(JSON.parse(await file.text()));status.textContent=result.length?result.map(r=>`${r.id.slice(0,8)}：${r.pass?'通過':'不一致'}，重算淨損益 $${r.net.toFixed(2)}`).join('\n'):'本場無參賽帳戶';}catch(e){status.textContent=e.message;}
};
