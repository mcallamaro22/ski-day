// The real mountain for the Mountain tab: terrain, runs and lifts from maps/<id>.json (made by zones.py), drawn with WebGL.
// scene.js draws the sky, sun, labels and skier around it, and shows its simple model instead when this can't run.
window.Terrain=(()=>{
  const TALL=1.2,maps={}; // heights drawn 1.2 times taller
  let cv,gl,ground,ribbon,dead=false;

  const LOOK=`uniform vec4 r;uniform vec3 cam;uniform vec4 f;uniform vec2 size;
    vec3 see(vec3 p){vec3 q=p-cam;float x=q.x*r.x+q.y*r.y,d=q.y*r.x-q.x*r.y;
      return vec3(f.x+x*f.z,f.y-(d*r.z+q.z*r.w)*f.z,(d*r.w-q.z*r.z)/40.);}
    vec4 clip(vec3 s){return vec4(s.x/size.x*2.-1.,1.-s.y/size.y*2.,s.z,1.);}`;
  const program=(v,f)=>{const p=gl.createProgram();for(const[t,s]of[[gl.VERTEX_SHADER,v],[gl.FRAGMENT_SHADER,f]]){const x=gl.createShader(t);gl.shaderSource(x,s);gl.compileShader(x);if(!gl.getShaderParameter(x,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(x));gl.attachShader(p,x)}
    gl.linkProgram(p);if(!gl.getProgramParameter(p,gl.LINK_STATUS))throw Error("link");
    const o={p,u:{},a:{}};for(let i=gl.getProgramParameter(p,gl.ACTIVE_UNIFORMS);i--;){const n=gl.getActiveUniform(p,i).name;o.u[n]=gl.getUniformLocation(p,n)}for(let i=gl.getProgramParameter(p,gl.ACTIVE_ATTRIBUTES);i--;){const n=gl.getActiveAttrib(p,i).name;o.a[n]=gl.getAttribLocation(p,n)}return o};
  function start(){
    if(gl||dead)return!!gl;
    cv=document.createElement("canvas");gl=cv.getContext("webgl",{alpha:true,antialias:true,premultipliedAlpha:true});if(!gl){dead=true;return false}
    cv.addEventListener("webglcontextlost",()=>{dead=true});
    try{
      // the ground: gold in sun, blue in shade, one color per side, worked out from the same facing and steepness as its card. It eases across the card's cut-offs. Gray outside the ski area
      ground=program(`attribute vec3 p;attribute vec3 n;attribute vec3 g;attribute float m;attribute float o;varying vec3 N;varying vec3 G;varying float M;varying float O;varying float D;varying float T;uniform vec2 tall;${LOOK}void main(){T=(p.z-tall.x)/(tall.y-tall.x);D=p.y*r.x-p.x*r.y;N=n;G=g;M=m;O=o;gl_Position=clip(see(p));}`,
        `precision mediump float;varying vec3 N;varying vec3 G;varying float M;varying float O;uniform vec3 sun;uniform vec3 eye;uniform float dim;uniform float snow;uniform float falling;varying float D;varying float T;uniform vec2 haze;
        void main(){vec3 n=normalize(N);float s=max(0.,dot(normalize(G),sun))*dim,q=smoothstep(.07,.23,s)*.62+smoothstep(.3,.6,s)*.38;
          vec3 c=mix(vec3(.22,.337,.56),mix(vec3(1.,.875,.557),vec3(1.,.776,.25),clamp((q-.62)/.38,0.,1.)),clamp(q/.62,0.,1.));
          c=mix(c,mix(vec3(.6,.665,.74),vec3(.74,.8,.87),falling),snow);
          float e=max(0.,dot(n,eye)),k=clamp(M,0.,1.); // land that isn't skied: dark valleys, snowy tops, stronger ridges
          vec3 land=mix(vec3(.2,.31,.4),vec3(.66,.75,.85),smoothstep(.1,.85,T+(n.z-.85)*.5))*(.3+.95*e);
          c=mix(land,c*(.62+.5*e),k);
          float A=max(O*(1.-smoothstep(haze.x,haze.y,D)),smoothstep(0.,.7,M));if(A<.01)discard;gl_FragColor=vec4(c*A,A);}`);
      ribbon=program(`attribute vec3 a;attribute vec3 b;attribute vec2 k;uniform float wide;varying float V;${LOOK}
        void main(){vec3 A=see(a),B=see(b);vec2 d=B.xy-A.xy;float L=length(d);d=L>.001?d/L:vec2(1.,0.);vec3 s=k.x>.5?B:A;
          V=k.y;s.xy+=(vec2(-d.y,d.x)*k.y+d*(k.x*2.-1.)*.8)*wide*.5;s.z-=.0016;gl_Position=clip(s);}`,
        `precision mediump float;uniform vec4 color;uniform float px,soft;varying float V;void main(){float v=abs(V),a=soft>.5?pow(1.-v,1.6):smoothstep(1.,1.-2.4/max(px,1.),v);a*=color.a;gl_FragColor=vec4(color.rgb*a,a);}`);
    }catch(e){dead=true;gl=null;return false}
    return true;
  }

  function build(m,zones){
    const{nx,ny}=m,raw=atob(m.z),c=m.cell/1000,H=new Float32Array(nx*ny),X=(nx-1)*c/2,Y=(ny-1)*c/2; // kilometres, centred
    for(let i=0;i<nx*ny;i++)H[i]=(raw.charCodeAt(i*2)+raw.charCodeAt(i*2+1)*256)/10000*TALL;
    const h=(x,y)=>{const u=Math.max(0,Math.min(nx-1.001,(x+X)/c)),v=Math.max(0,Math.min(ny-1.001,(y+Y)/c)),i=u|0,j=v|0,a=u-i,b=v-j,k=j*nx+i;return(H[k]*(1-a)+H[k+1]*a)*(1-b)+(H[k+nx]*(1-a)+H[k+nx+1]*a)*b};
    const line=(pts,up,flat)=>{const o=[];for(let i=0;i+3<pts.length;i+=2){const[a,b,d,e]=[pts[i]/500-X,pts[i+1]/500-Y,pts[i+2]/500-X,pts[i+3]/500-Y],n=Math.max(1,Math.ceil(Math.hypot(d-a,e-b)/c/(flat?1:.8)));
      for(let k=i?1:0;k<=n;k++){const x=a+(d-a)*k/n,y=b+(e-b)*k/n;o.push([x,y,h(x,y)+up])}}return o};
    const runs=m.runs.map(([name,area,level,closed,p])=>{let q=line(p,.006);if(!closed&&q[0][2]<q[q.length-1][2])q.reverse();
      let len=0;const at=q.map((v,i)=>len+=i?Math.hypot(v[0]-q[i-1][0],v[1]-q[i-1][1]):0);return{name,area,level,closed,q,at,len}});
    const lifts=m.lifts.map(([name,p])=>{const q=line(p,.014,true),a=q[0][2],b=q[q.length-1][2];q.forEach((v,i)=>v[2]=Math.max(v[2],a+(b-a)*i/(q.length-1)));return{name,q}});
    // how far each spot is from a run or lift, to gray out what isn't skied
    const near=new Float32Array(nx*ny).fill(9);
    for(const s of[...runs,...lifts])for(const p of s.q){const u=Math.round((p[0]+X)/c),v=Math.round((p[1]+Y)/c),w=Math.ceil(.22/c);
      for(let j=Math.max(0,v-w);j<=Math.min(ny-1,v+w);j++)for(let i=Math.max(0,u-w);i<=Math.min(nx-1,u+w);i++){const d=Math.hypot(i*c-X-p[0],j*c-Y-p[1]),k=j*nx+i;if(d<near[k])near[k]=d}}
    // which side each spot belongs to: the one with the most runs around it
    const most=new Float32Array(nx*ny),flat=[0,0,1],side=Array(nx*ny).fill(flat),own=[],R=Math.max(1,Math.round(.1/c));
    zones.forEach((z,q)=>{const f=z[1]*Math.PI/180,s=z[3]*Math.PI/180,g=own[q]=[Math.sin(f)*Math.sin(s),Math.cos(f)*Math.sin(s),Math.cos(s)],hit=[];
      let x0=nx,x1=0,y0=ny,y1=0;for(const r of runs)if(r.area===q)for(const p of r.q){const i=Math.round((p[0]+X)/c),j=Math.round((p[1]+Y)/c);hit.push(i,j);x0=Math.min(x0,i);x1=Math.max(x1,i);y0=Math.min(y0,j);y1=Math.max(y1,j)}
      if(!hit.length)return;
      x0=Math.max(0,x0-3*R);x1=Math.min(nx-1,x1+3*R);y0=Math.max(0,y0-3*R);y1=Math.min(ny-1,y1+3*R); // only the ground this side's runs can reach
      const w=x1-x0+1,l=y1-y0+1;let a=new Float32Array(w*l),b=new Float32Array(w*l);for(let i=0;i<hit.length;i+=2)a[(hit[i+1]-y0)*w+hit[i]-x0]++;
      const blur=(n,rows,step,skip)=>{for(let r=0;r<rows;r++){let t=0;for(let i=-R;i<n;i++){if(i+R<n)t+=a[r*skip+(i+R)*step];if(i-R-1>=0)t-=a[r*skip+(i-R-1)*step];if(i>=0)b[r*skip+i*step]=t}}[a,b]=[b,a]};
      for(let i=0;i<3;i++){blur(w,l,1,w);blur(l,w,w,1)}
      for(let j=0;j<l;j++)for(let i=0;i<w;i++){const v=a[j*w+i],k=(j+y0)*nx+i+x0;if(v>most[k]){most[k]=v;side[k]=g}}});
    // a side always outvoted by its neighbors still gets the ground its runs are on
    zones.forEach((z,q)=>{if(!side.includes(own[q]))for(const r of runs)if(r.area===q)for(const p of r.q)side[Math.round((p[1]+Y)/c)*nx+Math.round((p[0]+X)/c)]=own[q]});
    // round off the borders between sides, so sun and shade meet in smooth curves
    {let f=[0,1,2,3].map(q=>Float32Array.from(side,g=>g===flat?0:q<3?g[q]:1));const r=Math.max(2,Math.round(.075/c)),t=new Float32Array(nx*ny);
      for(const a of f)for(let pass=0;pass<3;pass++)for(const[n,rows,step,skip,from,to]of[[nx,ny,1,nx,a,t],[ny,nx,nx,1,t,a]])for(let j=0;j<rows;j++){let v=0;for(let i=-r;i<n;i++){if(i+r<n)v+=from[j*skip+(i+r)*step];if(i-r-1>=0)v-=from[j*skip+(i-r-1)*step];if(i>=0)to[j*skip+i*step]=v/(2*r+1)}}
      for(let k=0;k<nx*ny;k++)if(f[3][k]>.002)side[k]=[f[0][k]/f[3][k],f[1][k]/f[3][k],f[2][k]/f[3][k]]}
    const wideFar=m.far?m.far.nx*m.far.ny:0,V=new Float32Array((nx*ny+wideFar+2*(nx+ny))*11),I=[],ease=t=>{t=Math.max(0,Math.min(1,t));return t*t*(3-2*t)};
    let vn=0;const put=(x,y,z,n,k,g)=>{V[vn]=x;V[vn+1]=y;V[vn+2]=z;V[vn+3]=n[0];V[vn+4]=n[1];V[vn+5]=n[2];V[vn+6]=k;V[vn+7]=g[0];V[vn+8]=g[1];V[vn+9]=g[2];V[vn+10]=1;vn+=11};
    for(let j=0;j<ny;j++)for(let i=0;i<nx;i++){const k=j*nx+i,e=H[j*nx+Math.min(nx-1,i+1)],w=H[j*nx+Math.max(0,i-1)],n=H[Math.min(ny-1,j+1)*nx+i],s=H[Math.max(0,j-1)*nx+i];
      const a=(w-e)/TALL/(c*(i&&i<nx-1?2:1)),b=(s-n)/TALL/(c*(j&&j<ny-1?2:1)),L=Math.hypot(a,b,1);put(i*c-X,j*c-Y,H[k],[a/L,b/L,1/L],Math.max(0,Math.min(1,(.2-near[k])/.12)),side[k])}
    for(let j=0;j<ny-1;j++)for(let i=0;i<nx-1;i++){const k=j*nx+i;I.push(k,k+1,k+nx,k+1,k+nx+1,k+nx)}
    if(m.far){ // the real mountains around it, on a coarser grid. A short lip under the fine grid's edge hides the seam
      const q=m.far,w=atob(q.z),C=q.cell/1000,FX=(q.nx-1)*C/2,FY=(q.ny-1)*C/2,Z=(i,j)=>{const k=Math.max(0,Math.min(q.ny-1,j))*q.nx+Math.max(0,Math.min(q.nx-1,i));return(q.z0*10+w.charCodeAt(k*2)+w.charCodeAt(k*2+1)*256)/10000*TALL},base=vn/11,within=(i,j,p)=>Math.abs(i*C-FX)<X-p&&Math.abs(j*C-FY)<Y-p;
      for(let j=0;j<q.ny;j++)for(let i=0;i<q.nx;i++){const a=(Z(i-1,j)-Z(i+1,j))/TALL/C/2,b=(Z(i,j-1)-Z(i,j+1))/TALL/C/2,L=Math.hypot(a,b,1),x=i*C-FX,y=j*C-FY;put(x,y,Z(i,j)-(within(i,j,0)?.12:0),[a/L,b/L,1/L],0,[0,0,1]);V[vn-1]=ease(Math.min(FX-Math.abs(x),FY-Math.abs(y))/C/8)}
      for(let j=0;j<q.ny-1;j++)for(let i=0;i<q.nx-1;i++){if(within(i,j,C)&&within(i+1,j+1,C))continue;const k=base+j*q.nx+i;I.push(k,k+1,k+q.nx,k+1,k+q.nx+1,k+q.nx)}
      const lip=list=>{let was=-1;for(const k of list){const t=vn/11;V.copyWithin(vn,k*11,k*11+11);V[vn+2]-=.3;vn+=11;if(was>=0)I.push(was,k,t-1,k,t,t-1);was=k}},seq=n=>[...Array(n).keys()];
      lip(seq(nx));lip(seq(nx).map(i=>(ny-1)*nx+i));lip(seq(ny).map(j=>j*nx));lip(seq(ny).map(j=>j*nx+nx-1));
    }
    const F=[];for(const s of[...runs,...lifts]){s.from=F.length/8;for(let i=1;i<s.q.length;i++)for(const[t,g]of[[0,-1],[0,1],[1,-1],[1,-1],[0,1],[1,1]])F.push(...s.q[i-1],...s.q[i],t,g);s.count=F.length/8-s.from}
    const buf=(t,d)=>{const b=gl.createBuffer();gl.bindBuffer(t,b);gl.bufferData(t,d,gl.STATIC_DRAW);return b};
    let peak=0;H.forEach((v,i)=>{if(v>H[peak])peak=i});
    return{h,side,nx,ny,runs,lifts,X,Y,c,peak:[peak%nx*c-X,(peak/nx|0)*c-Y,H[peak]],vb:buf(gl.ARRAY_BUFFER,V),ib:buf(gl.ELEMENT_ARRAY_BUFFER,new Uint16Array(I)),count:I.length,lb:buf(gl.ARRAY_BUFFER,new Float32Array(F))};
  }
  // asks for a mountain once; true when it can be drawn
  function load(id){
    if(maps[id]||dead||!start())return Promise.resolve(false);
    maps[id]={wait:true};
    return fetch(`maps/${id}.json?v=${window.MAPV||""}`).then(r=>{if(!r.ok)throw 0;return r.json()}).then(m=>{maps[id]=build(m,MTS[id].zones);return true}).catch(()=>{delete maps[id];return false});
  }
  const get=id=>!dead&&maps[id]&&!maps[id].wait?maps[id]:null;

  // view: {v: compass direction you look from, t: how far up you look from (0 level, 90 degrees straight down), x, y: where the camera's target sits on screen, k: pixels per km, cam: [e, n, up]}
  const point=(w,p)=>{const SP=Math.sin(w.t),CP=Math.cos(w.t),f=Math.PI-w.v,c=Math.cos(f),s=Math.sin(f),e=p[0]-w.cam[0],n=p[1]-w.cam[1],d=n*c-e*s;return{x:w.x+(e*c+n*s)*w.k,y:w.y-(d*SP+(p[2]-w.cam[2])*CP)*w.k,d}};
  // false when higher ground stands between this spot and you
  function seen(m,w,p){const SP=Math.sin(w.t),CP=Math.cos(w.t),f=Math.PI-w.v,ex=Math.sin(f)*CP,ny=-Math.cos(f)*CP;for(let t=.05;t<3;t+=.05){const x=p[0]+ex*t,y=p[1]+ny*t,z=p[2]+.012+SP*t;if(Math.abs(x)>m.X||Math.abs(y)>m.Y)return true;if(m.h(x,y)>z)return false}return true}
  // the ground under a spot on screen: walk down the line of sight to the first thing it hits
  function pick(m,w,x,y){const SP=Math.sin(w.t),CP=Math.cos(w.t),f=Math.PI-w.v,c=Math.cos(f),s=Math.sin(f),a=(x-w.x)/w.k,d=(w.y-y)/w.k/SP,e=w.cam[0]+a*c-d*s,n=w.cam[1]+a*s+d*c,at=t=>[e+s*CP*t,n-c*CP*t,w.cam[2]+SP*t];
    const under=t=>{const p=at(t);return Math.abs(p[0])<=m.X&&Math.abs(p[1])<=m.Y&&p[2]<=m.h(p[0],p[1])};
    for(let t=(m.peak[2]+.1-w.cam[2])/SP,end=(-.1-w.cam[2])/SP;t>end;t-=.02)if(under(t)){let lo=t,hi=t+.02;for(let i=0;i<8;i++){const q=(lo+hi)/2;if(under(q))lo=q;else hi=q}return at(lo)}
    return at(0)}
  function draw(m,w,W,H,ratio,o){
    const SP=Math.sin(w.t),CP=Math.cos(w.t);
    if(cv.width!==W*ratio|0||cv.height!==H*ratio|0){cv.width=W*ratio|0;cv.height=H*ratio|0}
    const f=Math.PI-w.v,c=Math.cos(f),s=Math.sin(f);
    const use=p=>{gl.useProgram(p.p);gl.uniform4f(p.u.r,c,s,SP,CP);gl.uniform3f(p.u.cam,...w.cam);gl.uniform4f(p.u.f,w.x,w.y,w.k,0);gl.uniform2f(p.u.size,W,H)};
    const attr=(p,b,step,list)=>{gl.bindBuffer(gl.ARRAY_BUFFER,b);for(let i=0;i<5;i++)gl.disableVertexAttribArray(i);for(const[n,size,at]of list){gl.enableVertexAttribArray(p.a[n]);gl.vertexAttribPointer(p.a[n],size,gl.FLOAT,false,step*4,at*4)}};
    gl.viewport(0,0,cv.width,cv.height);gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);gl.enable(gl.DEPTH_TEST);gl.depthFunc(gl.LEQUAL);gl.disable(gl.BLEND);
    use(ground);gl.uniform3f(ground.u.sun,...o.sun);gl.uniform1f(ground.u.dim,o.dim);gl.uniform1f(ground.u.snow,o.snow);gl.uniform1f(ground.u.falling,o.falling);gl.uniform2f(ground.u.tall,0,m.peak[2]);{const R=Math.hypot(m.X,m.Y);gl.uniform2f(ground.u.haze,R*.85,R*1.5)} // far ridges thin into the sky

    gl.uniform3f(ground.u.eye,s*CP*.6-c*.5,-c*CP*.6-s*.5,SP*.95); // light from over your left shoulder, so the shape reads in shade too
    attr(ground,m.vb,11,[["p",3,0],["n",3,3],["m",1,6],["g",3,7],["o",1,10]]);gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,m.ib);gl.drawElements(gl.TRIANGLES,m.count,gl.UNSIGNED_SHORT,0);
    use(ribbon);attr(ribbon,m.lb,8,[["a",3,0],["b",3,3],["k",2,6]]);gl.enable(gl.BLEND);gl.blendFunc(gl.ONE,gl.ONE_MINUS_SRC_ALPHA);gl.depthMask(false);
    for(const[l,col,wide,soft]of o.lines){gl.uniform4f(ribbon.u.color,...col);gl.uniform1f(ribbon.u.wide,wide);gl.uniform1f(ribbon.u.soft,soft?1:0);gl.uniform1f(ribbon.u.px,wide*ratio);gl.drawArrays(gl.TRIANGLES,l.from,l.count)}
    gl.depthMask(true);return cv;
  }
  return{load,get,point,seen,pick,draw};
})();
