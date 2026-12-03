import http from 'node:http';
import fs from 'node:fs/promises';
http.createServer(async(req,res)=>{if(req.url!=='/'){res.writeHead(404);return res.end();}res.setHeader('content-type','text/html; charset=utf-8');res.end(await fs.readFile(new URL('../public/index.html',import.meta.url)));}).listen(8770,'127.0.0.1',()=>console.log('http://127.0.0.1:8770/'));
