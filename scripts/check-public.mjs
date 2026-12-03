import fs from 'node:fs/promises';
const files=await fs.readdir(new URL('../public/',import.meta.url));
if(files.length!==1||files[0]!=='index.html')throw Error('Public allowlist mismatch');
console.log('Public allowlist verified: index.html');
