// Compile AR tracking targets from site/assets/map.jpg in headless Chromium.
// usage: node compile_targets.mjs SITE_DIR NODE_MODULES_DIR   (needs mind-ar@1.2.5 and playwright)
import {createRequire} from 'module'; import http from 'http'; import fs from 'fs'; import path from 'path';
const require=createRequire(import.meta.url); const {chromium}=require('playwright');
const [site,mods]=process.argv.slice(2).map(p=>path.resolve(p));
const {W,H}=JSON.parse(fs.readFileSync(site+'/assets/meta.json'));
// whole map for stepping back, four overlapping quarters for leaning in
const tw=Math.round(W*.58),th=Math.round(H*.58);
const rects=[[0,0,W,H],[0,0,tw,th],[W-tw,0,tw,th],[0,H-th,tw,th],[W-tw,H-th,tw,th]];
const srv=http.createServer((q,r)=>{const u=decodeURIComponent(q.url.split('?')[0]);
  const f=u==='/'?null:u.startsWith('/nm/')?mods+u.slice(3):site+u;
  if(!f){r.setHeader('content-type','text/html');return r.end('<!doctype html>')}
  if(!fs.existsSync(f)){r.statusCode=404;return r.end()}
  r.setHeader('content-type',f.endsWith('.js')?'text/javascript':'application/octet-stream');r.end(fs.readFileSync(f))}).listen(0);
const b=await chromium.launch({args:['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
const p=await b.newPage(); p.on('console',m=>console.log(m.text())); p.on('pageerror',e=>console.log('ERR',e.message));
await p.goto(`http://localhost:${srv.address().port}/`);
const res=await p.evaluate(async rects=>{
  const {Compiler}=await import('/nm/mind-ar/dist/mindar-image.prod.js');
  const im=new Image();im.src='/assets/map.jpg';await im.decode();
  const cs=rects.map(([x,y,w,h])=>{const c=document.createElement('canvas');c.width=720;c.height=Math.round(720*h/w);
    c.getContext('2d').drawImage(im,x,y,w,h,0,0,c.width,c.height);return c});
  const k=new Compiler();await k.compileImageTargets(cs,()=>{});
  const u=new Uint8Array(k.exportData());let s='';for(let i=0;i<u.length;i+=32768)s+=String.fromCharCode(...u.subarray(i,i+32768));
  return {b64:btoa(s),targets:cs.map((c,i)=>({rect:rects[i],w:c.width,h:c.height}))}},rects);
fs.writeFileSync(site+'/assets/targets.json',JSON.stringify(res));
console.log('targets',res.targets.length,(res.b64.length/1e6).toFixed(2)+' MB'); await b.close(); srv.close();
