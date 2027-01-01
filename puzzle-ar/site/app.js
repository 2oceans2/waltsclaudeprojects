import * as T from 'three';
import {MapControls} from 'three/addons/controls/OrbitControls.js';

const MINDAR='https://cdn.jsdelivr.net/npm/mind-ar@1.2.5/dist/mindar-image.prod.js';
const $=i=>document.getElementById(i), stage=$('stage'), say=t=>$('say').textContent=t;
const calm=matchMedia('(prefers-reduced-motion: reduce)').matches;

/* Titles readable on the store pictures. The rest wait for photos of the cards. */
const TITLES={4:'The newspaper arson',10:'Attack on a policeman near the park',11:'Theater jewelry theft',12:'Poisoning in the bakery',13:'Poodle kidnapping in the park',16:'The missing invention',18:'The bridge case',21:'Phantom of the opera stage'};
const title=n=>TITLES[n]||'See your case card';

/* Vehicles: direction on the map (y down), how far back and forward they travel, seconds per trip. */
const DRIVE={
  bus:{d:[-.87,.5],a:-45,b:45,s:7}, taxi:{d:[-.8,.6],a:-22,b:28,s:5}, greencar:{d:[-.87,.49],a:-75,b:190,s:9},
  purplecar:{d:[-.8,.6],a:-75,b:75,s:7}, limecar:{d:[.83,.56],a:-45,b:60,s:6}, redcar:{d:[.84,.55],a:-85,b:130,s:8},
  pinkcar:{d:[.84,.55],a:-70,b:55,s:7}, ferry:{d:[-.89,.45],a:-60,b:150,s:16}, barge:{d:[-.89,.45],a:-60,b:45,s:15},
  seaplane:{d:[-.86,.5],fly:1,s:13}, blueplane:{d:[-.86,.5],fly:1,s:16}, biplane:{d:[.88,.47],fly:1,s:14}};
const CHIMNEYS=[[335,128],[875,128],[1080,190],[560,440],[790,1015],[1030,790],[385,1040],[1470,1040]];

const meta=await (await fetch('assets/meta.json')).json(), {W,H}=meta;
const ux=x=>(x-W/2)/1000, uy=y=>(H/2-y)/1000;           // map pixels -> city units

const renderer=new T.WebGLRenderer({canvas:$('gl'),antialias:true,alpha:true});
renderer.outputEncoding=T.sRGBEncoding;
const scene=new T.Scene(), city=new T.Group(); scene.add(city);
const cam=new T.PerspectiveCamera(42,1,.02,20), arCam=new T.PerspectiveCamera();
const ctl=new MapControls(cam,renderer.domElement);
Object.assign(ctl,{enableDamping:true,minDistance:.45,maxDistance:3.4,maxPolarAngle:1.25,screenSpacePanning:false});

const loader=new T.TextureLoader();
const tex=n=>loader.loadAsync('assets/'+n).then(t=>{t.encoding=T.sRGBEncoding;t.anisotropy=4;return t});
const quad=(w,h,m)=>new T.Mesh(new T.PlaneGeometry(w/1000,h/1000),m);

const ground=quad(W,H,new T.MeshBasicMaterial({map:await tex('map.jpg')})); city.add(ground);

/* Night wash, lifted around each woken piece. */
const N=42, wash=quad(W,H,new T.ShaderMaterial({transparent:true,depthWrite:false,
  uniforms:{p:{value:Array.from({length:N},()=>new T.Vector3())},k:{value:.62}},
  vertexShader:'varying vec2 v;void main(){v=position.xy;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
  fragmentShader:`varying vec2 v;uniform vec3 p[${N}];uniform float k;void main(){float a=1.;for(int i=0;i<${N};i++){float r=p[i].z;if(r>0.)a*=smoothstep(r*.55,r,distance(v,p[i].xy));}gl_FragColor=vec4(.09,.05,.2,a*k);}`}));
wash.position.z=.001; wash.renderOrder=1; city.add(wash);

const pieces=[];
const sheet=(map,o={})=>new T.MeshBasicMaterial({map,transparent:true,alphaTest:.35,side:T.DoubleSide,...o});
await Promise.all([
  ...Object.entries(meta.build).map(async([id,[x,y,w,h]])=>{
    const map=await tex(id+'.webp'), g=new T.Group(), hinge=new T.Group();
    const hole=quad(w,h,sheet(map,{color:0x120619,opacity:.6,depthWrite:false}));
    hole.position.set(ux(x+w/2),uy(y+h/2),.002); hole.renderOrder=2;
    hinge.position.set(ux(x+w/2),uy(y+h),.004);
    for(let i=4;i>=0;i--){const q=quad(w,h,sheet(map,{color:i?(i%2?0xb99a62:0xe8d9ae):0xffffff}));q.position.set(0,h/2000,-i*.004);q.renderOrder=6;hinge.add(q)}
    g.add(hole,hinge); g.visible=false; city.add(g);
    pieces.push({id,g,cx:x+w/2,cy:y+h*.6,r:Math.max(w,h)/1000*.62,k:0,on:0,t:0,
      tick(t,k){const e=k<1?1+2.2*Math.pow(k-1,3)+1.2*Math.pow(k-1,2):1;
        hinge.rotation.x=Math.max(0,e)*(1.02+(calm?0:.018*Math.sin(t*1.3+x))); hole.material.opacity=.6*Math.min(1,k*3)}});
  }),
  ...Object.entries(meta.move).map(async([id,[x,y,w,h,X,Y,BW,BH]])=>{
    const [map,bg]=await Promise.all([tex(id+'.webp'),tex(id+'_bg.webp')]), D=DRIVE[id], g=new T.Group(), body=new T.Group();
    const cover=quad(BW,BH,new T.MeshBasicMaterial({map:bg,transparent:true,depthWrite:false})); cover.position.set(ux(X+BW/2),uy(Y+BH/2),.002); cover.renderOrder=2;
    const sh=quad(w,h,sheet(map,{color:0,opacity:.3,depthWrite:false})); sh.renderOrder=3;
    const top=quad(w,h,sheet(map)); top.renderOrder=7; body.add(top); g.add(cover,sh,body); g.visible=false; city.add(g);
    const px=x+w/2, py=y+h/2, L=Math.hypot(D.d[0],D.d[1]);
    pieces.push({id,g,cx:px,cy:py,r:.24,k:0,on:0,t:0,tick(t,k,age){
      let s,z,f=1,sc=1;
      if(calm){s=0;z=.02}
      else if(D.fly){                       // take off from the print, then cross the city again and again
        const first=px*(D.d[0]>0?-1:1)+(D.d[0]>0?W:0), span=(W+500)/Math.abs(D.d[0]), v=span/D.s;
        const q=age*v, run=first/Math.abs(D.d[0])+250; s=q<run?q:((q-run)%span)+run-span;
        const up=q<run?Math.min(1,q/420):1; z=.02+.3*up*up*(3-2*up)+.012*Math.sin(t*2); sc=1+.5*up;
        f=Math.min(1,(run-s)/120,q<run?1:(s-run+span)/120);
      }else{                                // drive to the end, fade, start again from behind
        const len=D.b-D.a, q=(age/D.s-D.a/len)%1; s=D.a+q*len; f=Math.min(1,q/.1,(1-q)/.1); if(age<1&&s<20)f=1;
        z=.014+(['ferry','barge'].includes(id)?.004*Math.sin(t*1.8):.0015*Math.abs(Math.sin(t*16)));
        body.rotation.z=['ferry','barge'].includes(id)?.035*Math.sin(t*1.4):.012*Math.sin(t*19);
      }
      const ax=ux(px+D.d[0]/L*s), ay=uy(py+D.d[1]/L*s);
      body.position.set(ax,ay,z*k); body.scale.setScalar(sc); top.material.opacity=Math.max(0,f); top.material.alphaTest=.35*Math.max(.02,f); top.visible=f>.02;
      sh.position.set(ax+z*.35,ay-z*.25,.003); sh.scale.setScalar(sc); sh.material.opacity=.3*Math.max(0,f); sh.material.alphaTest=.1*Math.max(.02,f); cover.material.opacity=k;
    }});
  })]);

/* Drawn in code: smoke, fountain spray, fireworks, numbered pins. */
const paint=(s,f)=>{const c=document.createElement('canvas');c.width=c.height=s;f(c.getContext('2d'));const t=new T.CanvasTexture(c);t.encoding=T.sRGBEncoding;return t};
const puffT=paint(128,c=>{for(const[r,f]of[[4,'#3a2030'],[0,'#fbd9dc']]){c.fillStyle=f;for(const[x,y,q]of[[44,72,27],[72,54,32],[92,78,22],[62,84,24]]){c.beginPath();c.arc(x,y,q+r,0,7);c.fill()}}});
const dropT=paint(32,c=>{c.fillStyle='#fff';c.beginPath();c.arc(16,16,12,0,7);c.fill()});
const puffs=CHIMNEYS.flatMap(([x,y],i)=>[0,1,2].map(j=>{const s=new T.Sprite(new T.SpriteMaterial({map:puffT,transparent:true,depthWrite:false}));s.renderOrder=9;s.userData={x,y,o:(j+i*.37)/3};city.add(s);return s}));
const spray=Array.from({length:22},(_,i)=>{const s=new T.Sprite(new T.SpriteMaterial({map:dropT,color:0xc9f1ff,transparent:true,depthWrite:false}));s.renderOrder=8;s.scale.setScalar(.011);s.userData={a:i*2.4,o:i/22};city.add(s);return s});
const FN=240, fpos=new Float32Array(FN*3), fcol=new Float32Array(FN*3), fg=new T.BufferGeometry();
fg.setAttribute('position',new T.BufferAttribute(fpos,3)); fg.setAttribute('color',new T.BufferAttribute(fcol,3));
const fire=new T.Points(fg,new T.PointsMaterial({size:5,sizeAttenuation:false,map:dropT,vertexColors:true,transparent:true,depthWrite:false})); fire.frustumCulled=false; fire.renderOrder=10; fire.visible=false; city.add(fire);
const burst=Array.from({length:6},(_,i)=>({o:i/6,n:-1,c:new T.Color(),x:0,y:0}));
const pinT=n=>paint(128,c=>{c.fillStyle='#1d0a2b';c.beginPath();c.arc(64,54,46,0,7);c.fill();c.beginPath();c.moveTo(40,90);c.lineTo(64,126);c.lineTo(88,90);c.fill();c.fillStyle='#f6cd14';c.beginPath();c.arc(64,54,38,0,7);c.fill();c.fillStyle='#1d0a2b';c.font='46px Anton,Impact,sans-serif';c.textAlign='center';c.textBaseline='middle';c.fillText(n,64,57)});
const pins={};
const pin=(n,x,y)=>{if(!pins[n]){const s=new T.Sprite(new T.SpriteMaterial({map:pinT(n),transparent:true,depthTest:false}));s.center.set(.5,0);s.scale.setScalar(.085);s.renderOrder=12;city.add(s);pins[n]=s}pins[n].position.set(ux(x),uy(y),.01)};
const unpin=n=>{if(pins[n]){city.remove(pins[n]);pins[n].material.map.dispose();delete pins[n]}};

/* Case state, kept in this browser. */
const KEY='roaring-twenties-v1'; let closed={}, sel=null, spot=null, preview=false;
try{closed=JSON.parse(localStorage.getItem(KEY))||{}}catch{}
for(const n in closed)if(!(n>=1&&n<=21&&pieces.some(p=>p.id===closed[n].piece)))delete closed[n];
const save=()=>{try{localStorage.setItem(KEY,JSON.stringify(closed))}catch{}};
const count=()=>Object.keys(closed).length;

function sync(){
  const used=new Set(Object.values(closed).map(c=>c.piece));
  for(const p of pieces){const on=preview||used.has(p.id);if(on&&!p.on)p.t=clock;p.on=on?1:0}
  for(const n in pins)if(!closed[n]&&+n!==sel)unpin(n);
  for(const n in closed)if(+n!==sel||!spot)pin(n,closed[n].x,closed[n].y);
  $('count').textContent=`${count()} of 21 closed`;
  for(const b of $('rail').children){const n=+b.dataset.n;b.className=closed[n]?'done':'';b.setAttribute('aria-pressed',n===sel);b.querySelector('b').textContent=`Case ${n}${closed[n]?' closed':''}`}
  const a=$('act'); a.hidden=!sel; if(!sel)return;
  const c=closed[sel]; $('aT').textContent=`Case ${sel}: ${title(sel)}`;
  $('aD').textContent=c?'Closed. Reopen it if you marked the wrong spot.':spot?'Spot marked. Tap again to move it.':'Work your case card, then tap the spot where you found the culprit.';
  $('go').textContent=c?'Reopen case':'Close case'; $('go').disabled=!c&&!spot; $('no').textContent=c?'Done':'Cancel';
}
$('rail').innerHTML=Array.from({length:21},(_,i)=>`<button data-n="${i+1}"><b></b><span>${title(i+1)}</span></button>`).join('');
$('rail').onclick=e=>{const b=e.target.closest('button');if(!b)return;if(sel&&!closed[sel])unpin(sel);spot=null;sel=sel===+b.dataset.n?null:+b.dataset.n;if(mode==='map')say('');sync();resize()};
$('no').onclick=()=>{if(sel&&!closed[sel])unpin(sel);sel=spot=null;sync();resize()};
$('go').onclick=()=>{
  if(closed[sel]){unpin(sel);delete closed[sel];spot=null;save();sync();return}
  const used=new Set(Object.values(closed).map(c=>c.piece));
  const p=pieces.filter(p=>!used.has(p.id)).sort((a,b)=>Math.hypot(a.cx-spot.x,a.cy-spot.y)-Math.hypot(b.cx-spot.x,b.cy-spot.y))[0];
  if(preview){preview=false;$('all').setAttribute('aria-pressed',false)}
  closed[sel]={...spot,piece:p.id}; const n=sel; sel=spot=null; save(); sync(); resize();
  const s=$('stamp'); s.textContent=count()===21?'City saved':`Case ${n} closed`; s.classList.remove('on'); void s.offsetWidth; s.classList.add('on');
};
$('all').onclick=()=>{preview=!preview;$('all').setAttribute('aria-pressed',preview);if(mode==='map')say('');sync()};

/* A tap (not a drag) marks the culprit. */
let down=null; const ray=new T.Raycaster(), plane=new T.Plane(), hit=new T.Vector3();
const gl=$('gl');
gl.addEventListener('pointerdown',e=>down=e.isPrimary?[e.clientX,e.clientY]:null);
gl.addEventListener('pointerup',e=>{
  if(!down||Math.hypot(e.clientX-down[0],e.clientY-down[1])>8)return; down=null;
  if(!sel){if(mode==='map'||city.visible)say('Pick a case below first.');return} if(closed[sel]||!city.visible)return;
  const r=gl.getBoundingClientRect(), c=mode==='map'?cam:arCam;
  ray.setFromCamera(new T.Vector2((e.clientX-r.left)/r.width*2-1,1-(e.clientY-r.top)/r.height*2),c);
  plane.set(new T.Vector3(0,0,1),0).applyMatrix4(city.matrixWorld);
  if(!ray.ray.intersectPlane(plane,hit))return; city.worldToLocal(hit);
  spot={x:Math.round(hit.x*1000+W/2),y:Math.round(H/2-hit.y*1000)};
  if(spot.x<-50||spot.x>W+500||spot.y<-400||spot.y>H+50){spot=null;return}
  pin(sel,spot.x,spot.y); if(mode==='map')say(''); sync();
});

/* ---- AR: one pipeline for the live camera and for a still photo ---- */
let mode='map', ctlr=null, src=null, work=null, want=null, seen=0, fit=null, targets=null, run=0, stream=null;
const layout=()=>{ // place the camera picture and bend the projection to match it
  if(!src||!fit)return; const w=stage.clientWidth,h=stage.clientHeight;
  const s=(mode==='cam'?Math.max:Math.min)(w/fit.w,h/fit.h), dw=fit.w*s, dh=fit.h*s;
  Object.assign(src.style,{width:dw+'px',height:dh+'px',left:(w-dw)/2+'px',top:(h-dh)/2+'px'});
  if(ctlr){arCam.projectionMatrix.makeScale(dw/w,dh/h,1).multiply(new T.Matrix4().fromArray(ctlr.getProjectionMatrix()));arCam.projectionMatrixInverse.copy(arCam.projectionMatrix).invert()}
};
function stopAR(){run++;if(ctlr){ctlr.stopProcessVideo();const c=ctlr;setTimeout(()=>{try{c.dispose()}catch{}},600);ctlr=null}
  stream?.getTracks().forEach(t=>t.stop());stream=null;src?.remove();src=work=want=fit=null;seen=0}
function setMode(m){stopAR();mode=m;$('mMap').setAttribute('aria-pressed',m==='map');$('mCam').setAttribute('aria-pressed',m==='cam');$('mPic').setAttribute('aria-pressed',m==='pic');
  ground.visible=m==='map';city.visible=m==='map';city.matrixAutoUpdate=m==='map';ctl.enabled=m==='map';wash.material.uniforms.k.value=m==='map'?.62:.45;
  if(m==='map'){city.position.set(0,0,0);city.quaternion.identity();city.rotation.x=-Math.PI/2;city.scale.setScalar(1);city.updateMatrix()}}
async function track(el,w,h,my){
  src=el; fit={w,h}; stage.prepend(el); layout();
  const k=Math.min(1,800/Math.max(w,h)); work=document.createElement('canvas'); work.width=Math.round(w*k); work.height=Math.round(h*k);
  work.getContext('2d').drawImage(el,0,0,work.width,work.height);
  say('Loading the puzzle tracker');
  const [{Controller},tj]=await Promise.all([import(MINDAR),targets||fetch('assets/targets.json').then(r=>r.json())]);
  if(my!==run)return; targets=tj;
  const c=new Controller({inputWidth:work.width,inputHeight:work.height,maxTrack:1,missTolerance:12,onUpdate:d=>{
    if(d.type!=='updateMatrix'||my!==run)return;
    if(!d.worldMatrix){if(mode==='cam'){want=null;city.visible=false;say('Point the camera at the finished puzzle.')}return}
    const {rect:[rx,ry,rw],w:cw,h:ch}=tj.targets[d.targetIndex], s=cw/rw;
    const m=new T.Matrix4().fromArray(d.worldMatrix).multiply(new T.Matrix4().set(1000*s,0,0,(W/2-rx)*s, 0,1000*s,0,ch-(H/2-ry)*s, 0,0,1000*s,0, 0,0,0,1));
    if(!want){city.matrix.copy(m);city.visible=true;say('')} want=m; seen++;
    if(mode==='pic'&&seen>12)c.stopProcessVideo();
  }});
  // MindAR assumes a 45 degree lens; phone main cameras see about 66 degrees along the long side.
  const f=Math.max(work.width,work.height)/2/Math.tan(33*Math.PI/180), K=c.projectionTransform;
  K[0][0]=K[1][1]=f; c.projectionMatrix=c._glProjectionMatrix({projectionTransform:K,width:work.width,height:work.height,near:10,far:100000});
  ctlr=c; c.addImageTargetsFromBuffer(Uint8Array.from(atob(tj.b64),x=>x.charCodeAt(0)).buffer);
  await new Promise(r=>setTimeout(r,30)); c.dummyRun(work); if(my!==run)return; layout();
  say(mode==='cam'?'Point the camera at the finished puzzle.':'Looking for the puzzle in your photo'); c.processVideo(work);
  if(mode==='pic')setTimeout(()=>{if(my===run&&!want){c.stopProcessVideo();say('No match in that photo. Try one from straight above, without glare.')}},45000);
}
$('mMap').onclick=()=>{setMode('map');say('')};
$('mCam').onclick=async()=>{
  setMode('cam'); const my=run; say('Starting the camera');
  try{const s=await navigator.mediaDevices.getUserMedia({audio:false,video:{facingMode:'environment',width:{ideal:1280},height:{ideal:720}}});
    if(my!==run){s.getTracks().forEach(t=>t.stop());return} stream=s;
    const v=document.createElement('video'); v.muted=v.playsInline=v.autoplay=true; v.srcObject=s; await v.play();
    if(my!==run)return; await track(v,v.videoWidth,v.videoHeight,my);
  }catch(e){if(my!==run)return;console.warn(e);const cam=stream;setMode('map');say(cam?'The tracker could not start here. Try “Use a photo”.':'No camera here. Open this page in your phone’s web browser, or choose “Use a photo”.')}
};
$('pic').onchange=async e=>{
  const f=e.target.files[0]; e.target.value=''; if(!f)return; setMode('pic'); const my=run;
  try{const b=await createImageBitmap(f), k=Math.min(1,1600/Math.max(b.width,b.height)), c=document.createElement('canvas');
    c.width=Math.round(b.width*k);c.height=Math.round(b.height*k);c.getContext('2d').drawImage(b,0,0,c.width,c.height);
    await track(c,c.width,c.height,my);
  }catch(err){if(my!==run)return;console.warn(err);setMode('map');say('That photo could not be used. Try a JPEG.')}
};

/* ---- Frame loop ---- */
function resize(){const w=stage.clientWidth,h=stage.clientHeight;renderer.setPixelRatio(Math.min(2,devicePixelRatio));renderer.setSize(w,h,false);cam.aspect=w/h;cam.updateProjectionMatrix();layout()}
const ro=new ResizeObserver(resize); ro.observe(stage);
let clock=0,last=performance.now();
function frame(now){
  const dt=Math.min(.05,(now-last)/1000); last=now; clock+=dt; const t=clock, done=preview||count()===21;
  const ps=wash.material.uniforms.p.value;
  pieces.forEach((p,i)=>{p.k+=Math.sign(p.on-p.k)*Math.min(Math.abs(p.on-p.k),dt*(p.on?1.1:2.5));p.g.visible=p.k>0;if(p.k>0)p.tick(t,p.k,t-p.t);ps[i].set(ux(p.cx),uy(p.cy),p.r*p.k)});
  const cs=Object.values(closed); for(let i=0;i<21;i++){const c=cs[i],v=ps[21+i];c?v.set(ux(c.x),uy(c.y),.17):v.setZ(0)}
  const k=wash.material.uniforms.k, goal=done?0:mode==='map'?.62:.45; k.value+=(goal-k.value)*Math.min(1,dt*2);
  for(const s of puffs){const q=((calm?.3:t*.09)+s.userData.o)%1;s.position.set(ux(s.userData.x)+q*.07,uy(s.userData.y)+q*.03,.03+q*.2);s.scale.setScalar(.025+q*.06);s.material.opacity=.85*Math.min(1,q*6,(1-q)*2.5)}
  for(const s of spray){const q=((calm?.5:t*.7)+s.userData.o)%1,r=q*.045;s.position.set(ux(733)+Math.cos(s.userData.a)*r,uy(500)+Math.sin(s.userData.a)*r*.8,.004+.13*q*(1-q)*2)}
  fire.visible=done&&!calm; if(fire.visible){burst.forEach((b,i)=>{const q=t*.45+b.o,n=Math.floor(q),f=q%1;if(n!==b.n){b.n=n;b.x=(Math.random()-.5)*1.5;b.y=(Math.random()-.5)*1.1;b.c.setHSL(Math.random(),1,.62)}
    for(let j=0;j<40;j++){const a=i*40+j,z=1-2*(j+.5)/40,r=Math.sqrt(1-z*z),h=j*2.4,R=.2*(1-Math.pow(1-f,3));fpos.set([b.x+Math.cos(h)*r*R,b.y+Math.sin(h)*r*R,.55+z*R-.12*f*f],a*3);const d=1-f*f;fcol.set([b.c.r*d,b.c.g*d,b.c.b*d],a*3)}});
    fg.attributes.position.needsUpdate=fg.attributes.color.needsUpdate=true; fire.material.opacity=.95}
  if(mode==='map')ctl.update();
  else{if(src&&work&&mode==='cam')work.getContext('2d').drawImage(src,0,0,work.width,work.height);
    if(want){const a=city.matrix.elements,b=want.elements,q=mode==='cam'?.45:1;for(let i=0;i<16;i++)a[i]+=(b[i]-a[i])*q;city.matrixWorldNeedsUpdate=true}}
  renderer.render(scene,mode==='map'?cam:arCam); requestAnimationFrame(frame);
}
setMode('map'); resize();
const d=Math.max(1.75,1.55/cam.aspect+.4); cam.position.set(0,d*.8,d*.62); ctl.target.set(0,0,.06); ctl.update();
sync(); say('Pick a case, find the culprit, and wake that part of the city.');
window.__ar={city,arCam,T,get want(){return want},get seen(){return seen}};
requestAnimationFrame(frame);
