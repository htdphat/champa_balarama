'use strict';
(() => {
const $=id=>document.getElementById(id),canvas=$('view'),loading=$('loading'),error=$('error');
const configs={
 tower:{name:'Tháp Chăm',number:'02',height:5.87,center:[0,2.72,.65],yaw:.62,pitch:.38,distance:10.6,focus:{face:[[0,4.1,0],4.3],hands:[[0,1.65,1.5],3.4],cloth:[[0,.6,1.3],4.3]}},
 balarama:{name:'Balarama',number:'01',height:4.5,center:[0,2.23,0],yaw:.16,pitch:.10,distance:7.4,focus:{face:[[0,3.48,.10],2.0],hands:[[0,2.35,.45],2.5],cloth:[[0,1.45,.3],2.9]}},
 shiva:{name:'Shiva Đại Hữu',number:'03',height:5.02,center:[0,2.5,.55],yaw:0,pitch:.02,distance:8.2,focus:{face:[[0,3.50,.70],2.2],hands:[[0,1.95,1.20],2.4],cloth:[[0,.9,1.0],3.4]}}
};
let key='shiva',generation=0,pending=new Map(),dataCache=new Map(),gl,prog,shadowProg,mesh,shadowFB,shadowTex,shadowMatrix,shadowSize=2048;
let yaw=0,pitch=0,distance=8,target=[0,2.5,0],auto=false,lightMode=0,material=0,queued=false,lastTime=0,shadowDirty=true,loadingModel=true;
function fail(message){loading.hidden=true;error.textContent=message;error.hidden=false;}
function norm(a){const n=Math.hypot(...a)||1;return a.map(x=>x/n)}
function cross(a,b){return[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]}
function dot(a,b){return a.reduce((s,v,i)=>s+v*b[i],0)}
function multiply(a,b){const c=new Float32Array(16);for(let i=0;i<4;i++)for(let j=0;j<4;j++)for(let k=0;k<4;k++)c[j*4+i]+=a[k*4+i]*b[j*4+k];return c}
function lookAt(eye,at){const z=norm(eye.map((v,i)=>v-at[i])),x=norm(cross([0,1,0],z)),y=cross(z,x);return new Float32Array([x[0],y[0],z[0],0,x[1],y[1],z[1],0,x[2],y[2],z[2],0,-dot(x,eye),-dot(y,eye),-dot(z,eye),1])}
function perspective(aspect){const f=1/Math.tan(.42),n=.05,r=100;return new Float32Array([f/aspect,0,0,0,0,f,0,0,0,0,(r+n)/(n-r),-1,0,0,2*r*n/(n-r),0])}
function ortho(r){return new Float32Array([1/r,0,0,0,0,1/r,0,0,0,0,-2/30,0,0,0,-1.01,1])}
const vert=`#version 300 es
layout(location=0) in vec3 p;layout(location=1) in vec3 n;layout(location=2) in vec3 color;
uniform mat4 mvp;uniform mat4 lightMVP;uniform vec3 boundMin;uniform vec3 boundSpan;
out vec3 P;out vec3 N;out vec3 C;out vec4 lightCoord;
void main(){P=boundMin+p*boundSpan;N=n;C=color;lightCoord=lightMVP*vec4(P,1.);gl_Position=mvp*vec4(P,1.);}`;
const frag=`#version 300 es
precision highp float;in vec3 P;in vec3 N;in vec3 C;in vec4 lightCoord;
uniform vec3 eyePos;uniform vec3 keyDir;uniform sampler2D shadowMap;uniform vec2 shadowPixel;uniform int lightMode;uniform int material;uniform bool photographic;out vec4 col;
float noise(vec3 p){return sin(p.x*147.1+sin(p.z*73.3))*sin(p.y*193.7+sin(p.x*51.4));}
vec3 aces(vec3 x){return clamp((x*(2.51*x+.03))/(x*(2.43*x+.59)+.14),0.,1.);}
void main(){
 vec3 n=normalize(N);if(!gl_FrontFacing)n=-n;
 float grain=noise(P);n=normalize(n+vec3(dFdx(grain),dFdy(grain),0.)*.008);
 vec3 base=C;float value=dot(C,vec3(.2126,.7152,.0722));
 if(material==1)base=vec3(value*.99,value*1.02,value*.96);if(material==2)base=vec3(value*1.23,value*.89,value*.58);
 float weather=.98+.018*sin(P.y*27.+sin(P.x*16.)+P.z*21.);base*=weather;
 vec3 L=normalize(keyDir),V=normalize(eyePos-P),H=normalize(L+V);
 float ndl=max(dot(n,L),0.);vec3 sc=lightCoord.xyz/lightCoord.w*.5+.5;
 float visibility=1.;if(all(greaterThan(sc,vec3(0.)))&&all(lessThan(sc,vec3(1.)))){
  float bias=max(.0009,.0023*(1.-ndl));float occlusion=0.;
  for(int x=-1;x<=1;x++)for(int y=-1;y<=1;y++)occlusion+=step(sc.z-bias,texture(shadowMap,sc.xy+vec2(float(x),float(y))*shadowPixel).r);
  visibility=occlusion/9.;
 }
 float hemi=mix(.20,.38,n.y*.5+.5);float ambient=lightMode==2?.57:(lightMode==1?.20:.36);
 float fill=max(dot(n,normalize(vec3(4.,3.,-3.))),0.);float spec=pow(max(dot(n,H),0.),36.)*.022*visibility;
 vec3 lit=base*(ambient+hemi*.25+ndl*(lightMode==2?.7:1.05)*(.13+.87*visibility)+fill*.17)+vec3(spec);
 float rim=pow(1.-max(dot(n,V),0.),4.)*.007;lit+=vec3(.9,.83,.68)*rim;
 if(photographic){vec3 photo=base*(.88+.19*ndl*(.7+.3*visibility)+.025*fill);col=vec4(pow(clamp(photo,0.,1.),vec3(1./2.2)),1.);}else col=vec4(pow(aces(lit*1.35),vec3(1./2.2)),1.);
}`;
const depthVert=`#version 300 es
layout(location=0) in vec3 p;uniform mat4 lightMVP;uniform vec3 boundMin;uniform vec3 boundSpan;
void main(){gl_Position=lightMVP*vec4(boundMin+p*boundSpan,1.);}`;
const depthFrag=`#version 300 es
precision highp float;void main(){}`;
function program(v,f){const p=gl.createProgram();for(const [type,source] of [[gl.VERTEX_SHADER,v],[gl.FRAGMENT_SHADER,f]]){const sh=gl.createShader(type);gl.shaderSource(sh,source);gl.compileShader(sh);if(!gl.getShaderParameter(sh,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(sh));gl.attachShader(p,sh);gl.deleteShader(sh)}gl.linkProgram(p);if(!gl.getProgramParameter(p,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(p));return p}
function uniform(p,name,type,value){const loc=gl.getUniformLocation(p,name);if(type==='m')gl.uniformMatrix4fv(loc,false,value);else if(type==='3')gl.uniform3fv(loc,value);else if(type==='2')gl.uniform2fv(loc,value);else if(type==='i')gl.uniform1i(loc,value)}
function init(){
 gl=canvas.getContext('webgl2',{antialias:true,alpha:true,powerPreference:'high-performance'});
 if(!gl)throw Error('Trình duyệt chưa hỗ trợ WebGL 2. Bạn có thể tải file GLB để mở trong phần mềm 3D.');
 prog=program(vert,frag);shadowProg=program(depthVert,depthFrag);shadowSize=Math.min(2048,gl.getParameter(gl.MAX_TEXTURE_SIZE));
 shadowTex=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,shadowTex);gl.texImage2D(gl.TEXTURE_2D,0,gl.DEPTH_COMPONENT24,shadowSize,shadowSize,0,gl.DEPTH_COMPONENT,gl.UNSIGNED_INT,null);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.NEAREST);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.NEAREST);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
 shadowFB=gl.createFramebuffer();gl.bindFramebuffer(gl.FRAMEBUFFER,shadowFB);gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.DEPTH_ATTACHMENT,gl.TEXTURE_2D,shadowTex,0);gl.drawBuffers([gl.NONE]);gl.readBuffer(gl.NONE);
 if(gl.checkFramebufferStatus(gl.FRAMEBUFFER)!==gl.FRAMEBUFFER_COMPLETE)throw Error('Không khởi tạo được ánh sáng 3D. Hãy thử tải lại trang.');gl.bindFramebuffer(gl.FRAMEBUFFER,null);
 gl.enable(gl.DEPTH_TEST);gl.disable(gl.CULL_FACE);
}
function deleteMesh(){if(!mesh)return;for(const b of [mesh.vertex,mesh.index])if(b)gl.deleteBuffer(b);gl.deleteVertexArray(mesh.vao);mesh=null;}
function upload(meta,raw){
 deleteMesh();const v=meta.vertices,vertexBytes=v*15,indexOffset=Math.ceil(vertexBytes/4)*4;
 if(raw.byteLength!==meta.bytes)throw Error('Dữ liệu mô hình chưa tải đủ.');
 const vao=gl.createVertexArray();gl.bindVertexArray(vao);const vertex=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,vertex);gl.bufferData(gl.ARRAY_BUFFER,new Uint8Array(raw,0,vertexBytes),gl.STATIC_DRAW);
 for(const [loc,type,offset] of [[0,gl.UNSIGNED_SHORT,0],[1,gl.SHORT,v*6],[2,gl.UNSIGNED_BYTE,v*12]]){gl.enableVertexAttribArray(loc);gl.vertexAttribPointer(loc,3,type,true,0,offset)}
 const ids=new Uint32Array(raw,indexOffset,meta.count);const index=gl.createBuffer();gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,index);gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,ids,gl.STATIC_DRAW);
 mesh={vao,vertex,index,count:meta.count,min:meta.min,span:meta.span};shadowDirty=true;
}
window.registerModel=meta=>{const p=pending.get(meta.key);if(p){p.resolve(meta);pending.delete(meta.key)}};
function getMeta(k){if(dataCache.has(k))return Promise.resolve(dataCache.get(k));if(pending.has(k))return pending.get(k).promise;
 let resolve,reject;const promise=new Promise((a,b)=>{resolve=a;reject=b});pending.set(k,{promise,resolve,reject});const script=document.createElement('script');script.src='models/'+k+'.js';script.async=true;
 script.onerror=()=>{pending.delete(k);reject(Error('Không tìm thấy file model. Hãy giải nén toàn bộ thư mục trước khi mở index.html.'))};script.onload=()=>script.remove();document.head.appendChild(script);
 return promise.then(meta=>{dataCache.set(k,meta);return meta});
}
async function decompress(meta){
 if(typeof DecompressionStream==='undefined')throw Error('Hãy mở bằng phiên bản mới của Chrome, Edge, Firefox hoặc Safari để xem mô hình.');
 const b=atob(meta.payload),bytes=new Uint8Array(b.length);for(let i=0;i<b.length;i++)bytes[i]=b.charCodeAt(i);
 const stream=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));return await new Response(stream).arrayBuffer();
}
function resetCamera(){const c=configs[key];yaw=c.yaw;pitch=c.pitch;distance=c.distance;target=[...c.center];auto=false;$('auto').setAttribute('aria-pressed','false');drawSoon()}
async function select(k){
 key=k;const serial=++generation;loadingModel=true;auto=false;$('auto').setAttribute('aria-pressed','false');error.hidden=true;loading.hidden=false;
 loading.querySelector('strong').textContent='Đang tải '+configs[k].name+'…';$('load-note').textContent='Đọc hình học và chất liệu';
 document.querySelectorAll('[data-model]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.model===k)));Object.keys(configs).forEach(x=>$('info-'+x).hidden=x!==k);
 $('stage-name').textContent=configs[k].name.toLocaleUpperCase('vi');$('model-counter').textContent=configs[k].number+' / 03';$('download').href='models/'+k+'.glb';resetCamera();
 try{const meta=await getMeta(k);if(serial!==generation)return;$('load-note').textContent='Chuẩn bị bề mặt và ánh sáng';const raw=await decompress(meta);if(serial!==generation)return;upload(meta,raw);loadingModel=false;loading.hidden=true;drawSoon();}
 catch(e){if(serial===generation){loadingModel=false;fail(e.message)}}
}
function lightDirection(){return lightMode===1?[-7,3.5,3.5]:[-5,8,7]}
function drawShadow(){
 const c=configs[key],L=norm(lightDirection()),at=[0,c.height*.45,0],eye=at.map((v,i)=>v+L[i]*13);
 shadowMatrix=multiply(ortho(c.height*.80),lookAt(eye,at));
 gl.bindFramebuffer(gl.FRAMEBUFFER,shadowFB);gl.viewport(0,0,shadowSize,shadowSize);gl.clear(gl.DEPTH_BUFFER_BIT);gl.useProgram(shadowProg);uniform(shadowProg,'lightMVP','m',shadowMatrix);uniform(shadowProg,'boundMin','3',mesh.min);uniform(shadowProg,'boundSpan','3',mesh.span);gl.bindVertexArray(mesh.vao);gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,mesh.index);gl.enable(gl.POLYGON_OFFSET_FILL);gl.polygonOffset(1.1,2);gl.drawElements(gl.TRIANGLES,mesh.count,gl.UNSIGNED_INT,0);gl.disable(gl.POLYGON_OFFSET_FILL);gl.bindFramebuffer(gl.FRAMEBUFFER,null);shadowDirty=false;
}
function drawSoon(){if(!queued){queued=true;requestAnimationFrame(frame)}}
function frame(now){
 queued=false;if(!gl||!mesh||loadingModel||document.hidden)return;
 if(auto){const dt=lastTime?Math.min((now-lastTime)/1000,.05):0;yaw+=dt*.16;}lastTime=now;
 const ratio=Math.min(devicePixelRatio||1,2),w=Math.max(1,Math.round(canvas.clientWidth*ratio)),h=Math.max(1,Math.round(canvas.clientHeight*ratio));if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h}
 if(shadowDirty)drawShadow();gl.viewport(0,0,w,h);gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);gl.useProgram(prog);
 const eye=[target[0]+Math.sin(yaw)*Math.cos(pitch)*distance,target[1]+Math.sin(pitch)*distance,target[2]+Math.cos(yaw)*Math.cos(pitch)*distance];
 uniform(prog,'mvp','m',multiply(perspective(w/h),lookAt(eye,target)));uniform(prog,'lightMVP','m',shadowMatrix);uniform(prog,'boundMin','3',mesh.min);uniform(prog,'boundSpan','3',mesh.span);uniform(prog,'eyePos','3',eye);uniform(prog,'keyDir','3',lightDirection());uniform(prog,'lightMode','i',lightMode);uniform(prog,'material','i',material);uniform(prog,'photographic','i',key==='shiva'?1:0);uniform(prog,'shadowMap','i',0);uniform(prog,'shadowPixel','2',[1/shadowSize,1/shadowSize]);gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,shadowTex);gl.bindVertexArray(mesh.vao);
 gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,mesh.index);gl.drawElements(gl.TRIANGLES,mesh.count,gl.UNSIGNED_INT,0);if(auto)drawSoon();
}
function focus(name){const preset=configs[key].focus[name];if(!preset)return;target=[...preset[0]];distance=preset[1];yaw=key==='tower'?.45:.10;pitch=.10;drawSoon();canvas.focus({preventScroll:true})}
document.querySelectorAll('[data-model]').forEach(b=>b.onclick=()=>select(b.dataset.model));document.querySelectorAll('[data-focus]').forEach(b=>b.onclick=()=>focus(b.dataset.focus));
$('home-view').onclick=resetCamera;$('front').onclick=()=>{resetCamera();yaw=0;pitch=0;drawSoon()};$('detail').onclick=()=>focus('face');
$('auto').onclick=e=>{auto=!auto;lastTime=0;e.currentTarget.setAttribute('aria-pressed',String(auto));drawSoon()};
$('lighting').onchange=e=>{lightMode=Number(e.target.value);shadowDirty=true;drawSoon()};$('material').onchange=e=>{material=Number(e.target.value);drawSoon()};
$('fullscreen').onclick=()=>{const v=document.querySelector('.viewer');if(document.fullscreenElement)document.exitFullscreen();else if(v.requestFullscreen)v.requestFullscreen().catch(()=>{});};
const pointers=new Map();let gesture=null;
function snapshot(){const p=[...pointers.values()];return p.length>1?{x:(p[0].x+p[1].x)/2,y:(p[0].y+p[1].y)/2,span:Math.hypot(p[0].x-p[1].x,p[0].y-p[1].y)}:p.length?{...p[0],span:0}:null}
canvas.onpointerdown=e=>{pointers.set(e.pointerId,{x:e.clientX,y:e.clientY});gesture=snapshot();canvas.setPointerCapture(e.pointerId)};
canvas.onpointermove=e=>{if(!pointers.has(e.pointerId))return;pointers.set(e.pointerId,{x:e.clientX,y:e.clientY});const next=snapshot();if(gesture&&next){const dx=next.x-gesture.x,dy=next.y-gesture.y;if(pointers.size>1||e.shiftKey||e.buttons===2){const factor=distance*.0012;target[0]-=dx*factor*Math.cos(yaw);target[2]+=dx*factor*Math.sin(yaw);target[1]+=dy*factor;if(next.span&&gesture.span)distance=Math.max(.6,Math.min(22,distance*gesture.span/next.span));}else{yaw-=dx*.006;pitch=Math.max(-1.25,Math.min(1.25,pitch+dy*.006))}drawSoon()}gesture=next};
canvas.onpointerup=canvas.onpointercancel=e=>{pointers.delete(e.pointerId);gesture=snapshot()};canvas.oncontextmenu=e=>e.preventDefault();canvas.addEventListener('wheel',e=>{e.preventDefault();distance=Math.max(.6,Math.min(22,distance*Math.exp(e.deltaY*.001)));drawSoon()},{passive:false});
canvas.onkeydown=e=>{let used=true;if(e.key==='ArrowLeft')yaw-=.10;else if(e.key==='ArrowRight')yaw+=.10;else if(e.key==='ArrowUp')pitch=Math.max(-1.25,pitch-.08);else if(e.key==='ArrowDown')pitch=Math.min(1.25,pitch+.08);else if(e.key==='+'||e.key==='=')distance=Math.max(.6,distance*.9);else if(e.key==='-')distance=Math.min(22,distance/ .9);else if(e.key==='Home')resetCamera();else used=false;if(used){e.preventDefault();drawSoon()}};
new ResizeObserver(drawSoon).observe(canvas);document.addEventListener('visibilitychange',()=>{lastTime=0;drawSoon()});canvas.addEventListener('webglcontextlost',e=>{e.preventDefault();auto=false;fail('Bộ nhớ đồ họa đã được làm mới. Tải lại trang để tiếp tục xem mô hình.')});
try{init();select(key)}catch(e){fail(e.message)}
})();
