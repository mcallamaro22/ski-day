// The little 3D mountain on the Mountain tab. Plain canvas, no libraries.
// With terrain.js it is the real mountain with its runs and lifts. Without it (no WebGL, or the map didn't load) it falls back
// to a simple cone: each octant is one compass direction, and the sides a zone really has are lit and tappable.
// Uses the page's own sun, snow and wind numbers.
window.Scene=(()=>{
  const PITCH=28*Math.PI/180,SP=Math.sin(PITCH),CP=Math.cos(PITCH),TAU=Math.PI*2,rad=d=>d*Math.PI/180;
  const RING=[0,.22,.48,.76,1,1.16],RISE=[1,.71,.41,.17,.03,-.02],SEG=24,TOPZ=1.12,ORBIT=1.5;
  const still=matchMedia("(prefers-reduced-motion: reduce)");
  const el={},st={zone:null,pick:null,h:10,hTo:10,v:Math.PI,vTo:null,play:false,vis:false,t:0,run:0,lean:0};
  let all=[],day=null,ctx,W=0,Hh=320,K=100,CX=0,CY=0,mesh=null,flakes=[],spray=[],raf=0,last=0,drag=null;

  const rnd=s=>()=>(s=Math.imul(s^s>>>15,2246822519)+0x9e3779b9|0,((s^s>>>13)>>>0)/4294967296);
  const hex=c=>[1,3,5].map(i=>parseInt(c.slice(i,i+2),16)),mix=(a,b,t)=>a.map((x,i)=>x+(b[i]-x)*t),css=(c,a=1)=>`rgba(${c.map(Math.round)},${a})`;
  const clamp=(x,a,b)=>Math.max(a,Math.min(b,x));
  const hourIx=()=>clamp(Math.round(st.h),9,15);
  // an hourly number eased between the hours, so cloud and snow drift in while the day plays
  const between=(f,h)=>{const x=clamp(h,9,15),i=Math.min(14,Math.floor(x)),t=x-i;return f(i)*(1-t)+f(i+1)*t};
  const cloudAt=(a,h)=>between(i=>a.w.hours[i-9].c,h),snowAt=(a,h)=>between(i=>snowsOn(a,day,i)?1:0,h),grayAt=(a,h)=>between(i=>snowsOn(a,day,i)||overcast(a,day,i)?1:0,h); // how far to flatten sun and shade to gray
  const oct=z=>Math.round(z[1]/45)%8,short=o=>["N","NE","E","SE","S","SW","W","NW"][o];
  const sides=()=>all.filter(a=>title(a.z)===st.zone);
  const cur=()=>sides().find(a=>a.z[0]===st.pick)||sides()[0];

  // ---------- the real mountain ----------
  const mapped=()=>window.Terrain&&Terrain.get(MT),real=()=>st.simple?null:mapped();
  const TILT=rad(24),LOW=rad(10),HIGH=rad(84),view=()=>({v:st.v,t:st.cam.t,x:CX,y:Hh*.6,k:st.cam.k,cam:st.cam.p});
  const zones=()=>MTS[MT].zones,areaOf=r=>r.area<0?null:all.find(a=>a.z===zones()[r.area]||a.z[0]===zones()[r.area][0]);
  const runsIn=(m,names)=>m.runs.filter(r=>{const z=r.area>=0&&zones()[r.area];return z&&(!names||names(z))});
  // where the camera should go to fit these runs
  function fit(runs){let a=9,b=-9,c=9,d=-9,u=0,n=0;for(const r of runs)for(const p of r.q){a=Math.min(a,p[0]);b=Math.max(b,p[0]);c=Math.min(c,p[1]);d=Math.max(d,p[1]);u+=p[2];n++}
    return n?{p:[(a+b)/2,(c+d)/2,u/n],k:Math.min(W*.9,Hh*1.15)/Math.max(.5,Math.hypot(b-a,d-c))}:{p:[0,0,1],k:60}}
  function frame(whole){const m=real();if(!m||!W)return;st.fling=null;st.whole=whole;const one=st.found&&!whole?m.runs.filter(r=>r.name&&r.name.toLowerCase()===st.found):[],to=fit(one.length?one:runsIn(m,whole?null:z=>title(z)===st.zone));if(one.length)to.k=Math.min(to.k*.55,fit(runsIn(m,z=>title(z)===st.zone)).k*2.2);to.t=TILT;st.camTo=to;if(!st.cam||st.cam.mt!==MT||still.matches){st.cam={...to,mt:MT}}zoomed()}
  const all0=()=>fit(runsIn(real())).k;
  function zoom(by){const m=real();if(!m)return;const t=st.camTo||st.cam;st.camTo={p:t.p,t:t.t,k:clamp(t.k*by,least(),1400)};zoomed();wake()}
  const least=()=>all0()*.9;
  // moving the map by hand: slide it by pixels, or keep a spot on the ground under a finger while zooming, turning and tilting
  function slide(dx,dy){const m=real(),c=st.cam,f=Math.PI-st.v,a=-dx/c.k,d=dy/c.k/Math.sin(c.t),e=c.p[0]+a*Math.cos(f)-d*Math.sin(f),n=c.p[1]+a*Math.sin(f)+d*Math.cos(f);c.p=[clamp(e,-m.X,m.X),clamp(n,-m.Y,m.Y),c.p[2]]}
  function hold(g,x,y){const q=Terrain.point(view(),g);slide(x-q.x,y-q.y)}
  function byHand(){st.quick=performance.now()+300;st.touched=st.free=true;st.vTo=st.camTo=null;st.fling=null;if(st.whole){st.whole=false;zoomed()}}
  // turning goes around the middle of what's framed, as long as that's still near the middle of the screen
  function pivot(){const m=real(),v=view(),p=fit(runsIn(m,far()?null:z=>title(z)===st.zone)).p,q=Terrain.point(v,p);
    return Math.abs(q.x-W/2)<W*.35&&Math.abs(q.y-v.y)<Hh*.35?{g:p,x:q.x,y:q.y}:{g:Terrain.pick(m,v,W/2,v.y),x:W/2,y:v.y}}
  const far=()=>st.cam&&st.cam.k<all0()*1.4;
  function zoomed(){if(el.whole)el.whole.setAttribute("aria-pressed",!!st.whole)}
  const SNOW={soft:[.23,.62,1],mid:[.1,.78,.62],hard:[.93,.96,1],wet:[1,.45,.27]};
  const PAL=n=>SNOW[pill(n)]||SNOW.mid;
  const snowOf=(a,r,h)=>runSurf(a,day,r.name).at(h).n;
  function ways(m){
    const h=hourIx(),c=cur(),z=st.zone,key=[MT,day,h,c.z[0],z,st.found].join();if(st.waysKey===key&&st.waysAll===all)return st.ways;
    const back=[],mid=[],top=[];
    for(const r of m.runs){const a=areaOf(r);
      if(st.found&&r.name&&r.name.toLowerCase()===st.found){const p=a?PAL(snowOf(a,r,h)):[.75,.85,.95];top.push([r,[.02,.07,.16,.6],24,1],[r,[.03,.1,.22,1],12.5],[r,[1,1,1,1],9],[r,[...p,1],5]);continue}
      if(!a){back.push([r,[.8,.87,.95,.28],1]);continue}
      if(a===c){const p=PAL(snowOf(a,r,h));top.push([r,[.02,.07,.16,.45],16,1],[r,[.03,.1,.22,.95],7.5],[r,[...p,1],5])}
      else if(title(a.z)===z)mid.push([r,[.04,.13,.27,.8],3],[r,[1,1,1,.95],1.5]);else back.push([r,[.05,.16,.32,.6],1.5])}
    const L=c.z[4];for(const l of m.lifts)(l.name===L?top:back).push(...(l.name===L?[[l,[1,1,1,1],5],[l,[.85,.12,.25,1],2.4]]:[[l,[.12,.16,.24,.75],1.3]]));
    st.waysKey=key;st.waysAll=all;return st.ways=[...back,...mid,...top.filter(x=>x[3]),...top.filter(x=>!x[3]&&x[2]>4.5),...top.filter(x=>x[2]<=4.5)];
  }
  // the ground sits on its own layer between the sky and everything else, and is only drawn again when the view, the light or the runs change
  let drawnKey="",drawnWays=null,skyWas="",skyAt=0;
  function drawReal(m){
    const h=hourIx(),a=cur(),w=view(),lines=ways(m),moving=st.play||drag||st.fling||performance.now()<st.quick,ratio=Math.min(moving?1.25:2,devicePixelRatio||1), // a little softer while moving, sharp once it rests
      o={sun:sunAt(st.h),dim:1-.75*cloudAt(a,st.h),snow:grayAt(a,st.h),falling:snowAt(a,st.h),lines};
    const key=[st.waysKey,W,Hh,ratio,o.dim,o.snow,o.falling,...o.sun.map(x=>x.toFixed(4)),w.v.toFixed(4),w.t.toFixed(4),w.k.toFixed(2),...w.cam.map(x=>x.toFixed(4))].join();
    if(key===drawnKey&&drawnWays===lines)return;
    const cv=Terrain.draw(m,w,W,Hh,ratio,o);if(!cv.parentNode){cv.className="layer";el.back.after(cv)}drawnKey=key;drawnWays=lines;
  }
  const spot=(r,t)=>{let i=1;const d=r.len*t;while(i<r.at.length-1&&r.at[i]<d)i++;const s=r.at[i]-r.at[i-1]||1,k=clamp((d-r.at[i-1])/s,0,1);return r.q[i].map((v,j)=>r.q[i-1][j]+(v-r.q[i-1][j])*k)};
  const longest=l=>l.reduce((b,r)=>!b||r.len>b.len?r:b,null);
  const pinSpot=(m,a)=>{const l=runsIn(m,z=>z[0]===a.z[0]),r=longest(l.filter(r=>!r.closed))||longest(l);return r&&spot(r,.5)};
  const MARK={novice:"●",easy:"●",intermediate:"■",advanced:"◆",expert:"◆◆",extreme:"◆◆",freeride:"◆◆"},TINT={"●":"#59d98c","■":"#7cc0ff"};
  function drawLabels(m,look){
    const w=view(),used=[],font=(s,b=700)=>`${b} ${s}px system-ui`;ctx.textAlign="center";ctx.textBaseline="middle";ctx.lineJoin="round";
    const free=(x,y,hw)=>!used.some(u=>Math.abs(u[0]-x)<u[2]+hw+5&&Math.abs(u[1]-y)<17);
    const say=(t,p,size,mark)=>{const q=Terrain.point(w,p);ctx.font=font(size);const mw=mark?ctx.measureText(mark+" ").width:0,hw=(ctx.measureText(t).width+mw)/2,x=clamp(q.x,hw+6,W-hw-6),y=q.y;
      if(Math.abs(x-q.x)>50||y<44||y>Hh-14||!free(x,y,hw)||!Terrain.seen(m,w,p))return false;used.push([x,y,hw]);ctx.lineWidth=4;ctx.strokeStyle="rgba(8,28,58,.92)";ctx.textAlign="left";ctx.strokeText((mark?mark+" ":"")+t,x-hw,y);
      if(mark){ctx.fillStyle=TINT[mark]||"#fff";ctx.fillText(mark,x-hw,y)}ctx.fillStyle="#fff";ctx.fillText(t,x-hw+mw,y);ctx.textAlign="center";return true};
    st.tags=[];
    if(far()){ // the whole mountain: name the areas
      for(const n of names()){const f=fit(runsIn(m,z=>title(z)===n)),p=[f.p[0],f.p[1],m.h(f.p[0],f.p[1])+.02],k=used.length;if(say(n.split(/ & |, /)[0],p,n===st.zone?14:12))st.tags.push({n,x:used[k][0],y:used[k][1],w:used[k][2]})}
    }else{
      const c=cur();
      for(const a of [...sides()].sort((p,q)=>(q===c)-(p===c))){const o=oct(a.z),p=pinSpot(m,a);if(!p||!look[o])continue;const q=Terrain.point(w,p);if(q.x<16||q.x>W-16||q.y<20||q.y>Hh-16)continue;
        if(!free(q.x,q.y,13)||a!==c&&!Terrain.seen(m,w,p))continue;used.push([q.x,q.y,15]);st.tags.push({o,x:q.x,y:q.y,w:20});pin(q,o,a===c,look[o].lit)}
      const best=runsAt(c,day,[hourIx()],4).split(", ").filter(Boolean);
      for(const n of best){const r=longest(runsIn(m,z=>z[0]===c.z[0]).filter(r=>r.name.toLowerCase()===n.toLowerCase()));if(r)[.3,.65,.15,.85,.5].some(t=>say(n,spot(r,t),12,MARK[r.level]))}
      const l=m.lifts.find(l=>l.name===c.z[4]);if(l)[1,.7,.4,.15].some(t=>say(liftName(l.name),l.q[Math.round((l.q.length-1)*t)],11));
    }
    // north arrow
    const f=Math.PI-st.v,x=W-26,y=28,ax=Math.sin(f),ay=-Math.cos(f);ctx.fillStyle="rgba(8,28,58,.55)";ctx.beginPath();ctx.arc(x,y,16,0,TAU);ctx.fill();
    ctx.fillStyle="#ff5a4e";ctx.beginPath();ctx.moveTo(x+ax*13,y+ay*13);ctx.lineTo(x-ay*4.5,y+ax*4.5);ctx.lineTo(x+ay*4.5,y-ax*4.5);ctx.fill();ctx.fillStyle="#fff";ctx.font=font(10);ctx.fillText("N",x-ax*6,y-ay*6);
  }
  // tapping the map: a side's marker or an area's name first, then the nearest run
  function tapReal(m,x,y){
    if(Math.hypot(x-(W-26),y-28)<24){st.free=true;st.vTo=Math.PI;wake();return} // the compass: face north
    const gap=t=>Math.max(0,Math.abs(t.x-x)-t.w)+Math.abs(t.y-y),t=(st.tags||[]).filter(t=>Math.abs(t.x-x)<Math.max(22,t.w)&&Math.abs(t.y-y)<20).sort((a,b)=>gap(a)-gap(b))[0];if(t){if(t.n){pickZone(t.n)}else choose(t.o);return}
    const w=view();let best=null,near=20;for(const r of m.runs){const a=areaOf(r);if(!a)continue;for(let i=1;i<r.q.length;i++){const p=Terrain.point(w,r.q[i-1]),q=Terrain.point(w,r.q[i]),dx=q.x-p.x,dy=q.y-p.y,u=clamp(((x-p.x)*dx+(y-p.y)*dy)/(dx*dx+dy*dy||1),0,1),d=Math.hypot(p.x+dx*u-x,p.y+dy*u-y);if(d<near&&Terrain.seen(m,w,r.q[i])){near=d;best=a}}}
    if(!best)return;if(title(best.z)!==st.zone)pickZone(title(best.z),best.z[0]);else choose(oct(best.z));
  }
  // the skier takes the best suggested run that is drawn as a line
  function skiRun(m){const a=cur(),key=[MT,day,a.z[0],hourIx()].join();if(st.skiKey===key)return st.ski;const l=runsIn(m,z=>z[0]===a.z[0]).filter(r=>!r.closed);
    let r=null;for(const n of runsAt(a,day,[hourIx()],9).split(", ")){r=longest(l.filter(r=>r.name.toLowerCase()===n.toLowerCase()));if(r)break}r=r||longest(l);
    if(r!==st.ski){st.run=0;spray=[]}st.skiKey=key;return st.ski=r}

  // world (east, north, up) -> screen; d is distance away from the viewer
  function rot(e,n){const f=Math.PI-st.v,c=Math.cos(f),s=Math.sin(f);return[e*c+n*s,n*c-e*s]}
  function at3(e,n,u){const[x,d]=rot(e,n);return{x:CX+x*K,y:CY-(d*SP+u*CP)*K,d}}
  const polar=(az,r,u)=>[r*Math.sin(az),r*Math.cos(az),u];
  function rise(r){let i=1;while(i<RING.length-1&&RING[i]<r)i++;const t=(r-RING[i-1])/(RING[i]-RING[i-1]);return(RISE[i-1]+(RISE[i]-RISE[i-1])*t)*TOPZ}

  // same sun position the page's sun() uses
  function sunAt(h){
    const d=new Date(day+"T12:00"),n=Math.round((d-new Date(d.getFullYear(),0,0))/864e5);
    const dec=-23.44*Math.cos(R*360/365*(n+10))*R,A=(h+.5-noonOn(day))*15*R,p=LAT*R;
    return[-Math.cos(dec)*Math.sin(A),Math.sin(dec)*Math.cos(p)-Math.cos(dec)*Math.sin(p)*Math.cos(A),Math.sin(dec)*Math.sin(p)+Math.cos(dec)*Math.cos(p)*Math.cos(A)];
  }

  // a different mountain for each zone, but always the same one for the same zone
  function build(){
    let s=7;for(const c of st.zone)s=s*31+c.charCodeAt(0)|0;const r=rnd(s),P=[];
    for(let i=0;i<RING.length;i++){P.push([]);for(let j=0;j<SEG;j++){
      const az=(j*15-22.5)*Math.PI/180,ridge=j%3===0&&i>0&&i<4; // ridges between directions, bowls inside them
      const k=i?1+(r()-.5)*.13+(ridge?.1:-.04):0,up=i&&i<4?(r()-.5)*.1+(ridge?.09+(i===1?r()*.07:0):-.035):0;
      P[i].push(polar(az+(i?(r()-.5)*.05:0),RING[i]*k,(RISE[i]+up)*TOPZ))}}
    const tri=[],add=(a,b,c,o,kind)=>{const u=b.map((x,i)=>x-a[i]),v=c.map((x,i)=>x-a[i]);let n=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]];
      const m=[0,1,2].map(i=>(a[i]+b[i]+c[i])/3),out=kind==="rock"?m[0]*n[0]+m[1]*n[1]:n[2];if(out<0)n=n.map(x=>-x);const L=Math.hypot(...n)||1;
      tri.push({p:[a,b,c],n:n.map(x=>x/L),m,o,kind,j:r()})};
    for(let j=0;j<SEG;j++){const q=(j+1)%SEG,o=Math.floor(j/3)%8;
      add(P[0][0],P[1][j],P[1][q],o,"snow");
      for(let i=1;i<5;i++){const kd=i===4?"rim":"snow";if((i+j)%2){add(P[i][j],P[i+1][j],P[i+1][q],o,kd);add(P[i][j],P[i+1][q],P[i][q],o,kd)}else{add(P[i][j],P[i+1][j],P[i][q],o,kd);add(P[i][q],P[i+1][j],P[i+1][q],o,kd)}}}
    // the floating rock underneath
    const U=[];for(let j=0;j<12;j++){const az=(j*30-22.5)*Math.PI/180;U.push(polar(az,.62+(r()-.5)*.22,-.36-r()*.14))}
    const tip=[(r()-.5)*.2,(r()-.5)*.2,-.86];
    for(let j=0;j<12;j++){const q=(j+1)%12,a=P[5][j*2],m=P[5][j*2+1],b=P[5][(j*2+2)%SEG];add(a,m,U[j],0,"rock");add(m,b,U[j],0,"rock");add(b,U[q],U[j],0,"rock");add(U[j],U[q],tip,0,"rock")}
    const has=new Set(sides().map(a=>oct(a.z))),trees=[];
    for(let i=0;i<150&&trees.length<64;i++){const az=r()*TAU,o=Math.round(az/(TAU/8))%8,x=has.has(o)?.93+r()*.18:.55+r()*.55;trees.push({p:polar(az,x,rise(x)),s:.075+r()*.05,g:r()})}
    mesh={tri,trees};spray=[];st.run=0;
  }

  // color means one thing only: gold = sun, deep blue = shade. Same cut-offs as the cards (.15 weak, .45 strong)
  const ease=(x,a,b)=>{const t=clamp((x-a)/(b-a),0,1);return t*t*(3-2*t)};
  const strength=(a,h)=>(1-grayAt(a,h))*sun(day,h,a.z[1],a.z[3])*(1-.75*cloudAt(a,h));
  function sideLook(){const m={};for(const a of sides()){const s=strength(a,st.h);m[oct(a.z)]={a,s,gray:grayAt(a,st.h),falling:snowAt(a,st.h),lit:s>.15,q:ease(s,.07,.23)*.62+ease(s,.3,.6)*.38}}return m}

  function sky(cloud){
    const k=[[9,"#1d3f6e","#e9a27c"],[11,"#1f66a6","#9fd0ea"],[13,"#2273b5","#a9d8ee"],[15,"#33407c","#f0976a"]];
    let i=0;while(i<k.length-2&&k[i+1][0]<st.h)i++;const t=clamp((st.h-k[i][0])/(k[i+1][0]-k[i][0]),0,1);
    const g=ctx.createLinearGradient(0,0,0,Hh),gray=[hex("#4b6076"),hex("#a5b4c1")];
    [1,2].forEach(q=>g.addColorStop(q-1,css(mix(mix(hex(k[i][q]),hex(k[i+1][q]),t),gray[q-1],Math.max(cloud*.4,grayAt(cur(),st.h)*.9)))));
    ctx.fillStyle=g;ctx.fillRect(0,0,W,Hh);
  }
  // where the sun is drawn: its true compass direction, and higher when it's truly higher, but lifted above the peak
  // so it always reads as sky. The light on the slopes uses the true position (sunAt), not this one.
  // the mountain follows the sun part of the way round, so the lit sides stay toward you: how far to turn from hour a to b.
  // Not once someone has turned it by hand (st.free), until they press play or pick a side
  const follow=(a,b)=>{if(still.matches||st.free)return 0;const p=sunAt(a),q=sunAt(b),d=Math.atan2(q[0],q[1])-Math.atan2(p[0],p[1]);return(d>Math.PI?d-TAU:d<-Math.PI?d+TAU:d)*.45};
  const sunPt=h=>{const s=sunAt(h),[x,d]=rot(s[0]*ORBIT,s[1]*ORBIT);return{x:CX+x*K,y:CY-(1.34+s[2]*ORBIT*.8+d*.09)*K,d}};
  function drawTrack(){
    const path=(a,b)=>{ctx.beginPath();for(let h=a;h<b+.001;h+=.1){const p=sunPt(Math.min(h,b));h===a?ctx.moveTo(p.x,p.y):ctx.lineTo(p.x,p.y)}ctx.stroke()};
    ctx.lineCap="round";ctx.lineWidth=2.5;ctx.strokeStyle="rgba(255,255,255,.4)";path(9,15);
    if(st.h>9.05){ctx.strokeStyle="rgba(255,207,87,.95)";path(9,st.h)}  // the part of the day already gone
    const now=sunPt(st.h),put=[];ctx.textAlign="center";ctx.textBaseline="middle";ctx.font="700 11px system-ui";
    for(const[h,t]of[[12,"noon"],[9,"9 am"],[15,"3 pm"]]){const p=sunPt(h);ctx.fillStyle="#fff";ctx.beginPath();ctx.arc(p.x,p.y,3.5,0,TAU);ctx.fill();
      const x=clamp(p.x,20,W-20),y=p.y+15;if(Math.hypot(now.x-x,now.y-y)<34||put.some(q=>Math.abs(q[0]-x)<34&&Math.abs(q[1]-y)<13))continue;
      put.push([x,y]);ctx.strokeStyle="rgba(20,40,70,.55)";ctx.lineWidth=3;ctx.strokeText(t,x,y);ctx.fillText(t,x,y)}
  }
  // what the sky is doing now: the sun, or a cloud where it would be, or that cloud snowing. They trade places as the day moves
  function drawSky(cloud,a){
    const gray=ease(grayAt(a,st.h),.25,.75),fall=ease(snowAt(a,st.h),.25,.75);
    if(gray<1){ctx.save();ctx.globalAlpha=1-gray;drawSun(cloud);ctx.restore()}
    if(!gray)return;
    const p=sunPt(st.h),s=1.05,c=mix(hex("#c3cedb"),hex("#eef4fb"),fall),heavy=snowsOn(a,day,hourIx())>1;
    ctx.save();ctx.globalAlpha=gray;
    const puff=(dy,k,col)=>{ctx.fillStyle=col;ctx.beginPath();for(const[x,y,r]of[[-15,3,9],[-4,-4,13],[10,-1,10.5],[18,4,7.5]]){ctx.moveTo(p.x+x*s+r*s+k,p.y+y*s+dy);ctx.arc(p.x+x*s,p.y+y*s+dy,r*s+k,0,TAU)}ctx.rect(p.x-15*s,p.y+dy,33*s,12*s+k);ctx.fill()};
    puff(1.5,1.8,"rgba(12,32,62,.5)");puff(0,0,css(c));
    if(fall){ctx.globalAlpha=gray*fall;ctx.fillStyle="#fff";ctx.strokeStyle="rgba(12,32,62,.45)";ctx.lineWidth=1;const n=heavy?7:4;
      for(let i=0;i<n;i++){const t=(st.t*(heavy?.75:.5)+i*.37)%1;ctx.globalAlpha=gray*fall*Math.min(1,t*5,(1-t)*3);ctx.beginPath();ctx.arc(p.x-14*s+i*(30*s/(n-1))+Math.sin(st.t*2+i*2)*1.5,p.y+15*s+t*17,2.1,0,TAU);ctx.fill();ctx.stroke()}}
    ctx.restore();
  }
  function drawSun(cloud){
    const p=sunPt(st.h),r=14+Math.sin(st.t*2)*.8;
    const g=ctx.createRadialGradient(p.x,p.y,4,p.x,p.y,46);g.addColorStop(0,`rgba(255,214,110,${.75-cloud*.4})`);g.addColorStop(1,"rgba(255,214,110,0)");
    ctx.fillStyle=g;ctx.beginPath();ctx.arc(p.x,p.y,46,0,TAU);ctx.fill();
    ctx.strokeStyle="#ffc23d";ctx.lineWidth=3;ctx.lineCap="round";
    for(let i=0;i<8;i++){const a=i*TAU/8+st.t*.25;ctx.beginPath();ctx.moveTo(p.x+Math.cos(a)*(r+4),p.y+Math.sin(a)*(r+4));ctx.lineTo(p.x+Math.cos(a)*(r+8),p.y+Math.sin(a)*(r+8));ctx.stroke()}
    ctx.fillStyle="#ffcf57";ctx.beginPath();ctx.arc(p.x,p.y,r,0,TAU);ctx.fill();
    // a small face: smiling in clear sky, flat when it's cloudy
    ctx.fillStyle="#7a4b00";ctx.beginPath();ctx.arc(p.x-4.5,p.y-2,1.6,0,TAU);ctx.arc(p.x+4.5,p.y-2,1.6,0,TAU);ctx.fill();
    ctx.strokeStyle="#7a4b00";ctx.lineWidth=1.6;ctx.beginPath();if(cloud<.6)ctx.arc(p.x,p.y+1.5,4.5,.25,Math.PI-.25);else{ctx.moveTo(p.x-3.5,p.y+5);ctx.lineTo(p.x+3.5,p.y+5)}ctx.stroke();
  }
  function drawClouds(cloud,wx){
    const n=cloud*6;
    for(let i=0;i<n;i++){const thin=Math.min(1,n-i);const span=W+160,x=(((i*137+40+st.t*wx*(5+i%3*2))%span)+span)%span-80,y=26+i*29%62,s=.7+i%3*.22;
      ctx.fillStyle=`rgba(255,255,255,${(.32+i%3*.1)*thin})`;ctx.beginPath();for(const[a,b,c]of[[-24,4,13],[-8,-4,18],[12,-1,15],[28,5,11]]){ctx.moveTo(x+a*s+c*s,y+b*s);ctx.arc(x+a*s,y+b*s,c*s,0,TAU)}ctx.fill()}
  }
  function drawMountain(look){
    const S=sunAt(st.h),items=[],sel=cur()&&oct(cur().z);
    for(const t of mesh.tri){
      const[,nd]=rot(t.n[0],t.n[1]);if(t.n[2]*SP-nd*CP<=0)continue;
      const p=t.p.map(q=>at3(...q)),L=Math.max(0,t.n[0]*S[0]+t.n[1]*S[1]+t.n[2]*S[2]);let c;
      const[nx]=rot(t.n[0],t.n[1]),tex=(t.j-.5)*.1-nx*.07;
      if(t.kind==="rock")c=mix(mix(hex("#4d5b70"),hex("#8b9ab0"),clamp(.35+t.n[2]*.4-nx*.35+(t.j-.5)*.3,0,1)),hex("#ffb27a"),L*.25);
      else{const k=look[t.o];
        if(k&&t.kind==="snow"){const w=mix(hex("#ffdf8e"),hex("#ffc640"),clamp((k.q-.62)/.38,0,1));c=mix(hex("#38568f"),w,clamp(k.q/.62,0,1));if(k.gray)c=mix(c,mix(hex("#97a6b8"),hex("#c3d0e0"),k.falling),k.gray)}
        else c=mix(hex("#7d8c99"),hex("#a3afb8"),clamp(L,0,1));
        c=c.map(x=>x*(1+tex))}
      items.push({d:(p[0].d+p[1].d+p[2].d)/3-(t.kind==="rock"?-.4:0),p,c:css(c.map(x=>clamp(x,0,255))),on:look[t.o]&&t.o===sel&&t.kind==="snow"})}
    for(const t of mesh.trees){const p=at3(...t.p);items.push({d:p.d-.05,tree:t,q:p})}
    items.sort((a,b)=>b.d-a.d);
    for(const i of items){
      if(i.tree){const{q}=i,s=i.tree.s*K*1.5;ctx.fillStyle=css(mix(hex("#1f4a45"),hex("#3c7a63"),i.tree.g));
        for(const[a,b,w]of[[0,.62,.42],[.36,1,.3]]){ctx.beginPath();ctx.moveTo(q.x-s*w,q.y-s*a);ctx.lineTo(q.x+s*w,q.y-s*a);ctx.lineTo(q.x,q.y-s*b-s*.12);ctx.fill()}
        ctx.fillStyle="rgba(255,255,255,.85)";ctx.beginPath();ctx.moveTo(q.x-s*.11,q.y-s*.86);ctx.lineTo(q.x+s*.11,q.y-s*.86);ctx.lineTo(q.x,q.y-s*1.12);ctx.fill();continue}
      ctx.fillStyle=ctx.strokeStyle=i.c;ctx.lineWidth=.8;ctx.beginPath();i.p.forEach((q,n)=>n?ctx.lineTo(q.x,q.y):ctx.moveTo(q.x,q.y));ctx.closePath();ctx.fill();ctx.stroke()}
  }
  function drawFlag(wx){
    const a=at3(0,0,TOPZ),b=at3(0,0,TOPZ+.24),dir=wx<0?-1:1,w=Math.sin(st.t*7)*2.5;
    ctx.strokeStyle="#33465c";ctx.lineWidth=2;ctx.beginPath();ctx.moveTo(a.x,a.y);ctx.lineTo(b.x,b.y);ctx.stroke();
    ctx.fillStyle="#ff5a4e";ctx.beginPath();ctx.moveTo(b.x,b.y);ctx.quadraticCurveTo(b.x+dir*9,b.y+w,b.x+dir*18,b.y+6-w);ctx.lineTo(b.x,b.y+11);ctx.fill();
  }
  const front=o=>rot(...polar(o*Math.PI/4,1,0))[1]<.12;
  // one run takes RUN seconds. Everything about the skier comes from one smooth curve, so nothing snaps:
  // the path is a sine wave down the slope, skis point along it, and the body leans into the bend.
  const RUN=9.5,TURNS=4;
  const glide=r=>(rise(Math.max(.02,r-.08))+rise(r)+rise(Math.min(1.1,r+.08)))/3; // soften the kinks between rings
  const pace=u=>u-Math.sin(u*TAU)*.09; // ease off the top, flow through the middle, ease to a stop
  function skierAt(o,u){const m=real();
    // on the real map the turns are laid out on the ground, so moving the map doesn't change them
    if(m){const r=st.ski,t=pace(clamp(u,0,1)),p=spot(r,t),a=spot(r,Math.max(0,t-.04)),b=spot(r,Math.min(1,t+.04)),n=clamp(Math.round(r.len*5),3,16),L=Math.hypot(b[0]-a[0],b[1]-a[1])||1;
      const s=Math.sin(t*TAU*n)*Math.min(.032,r.len/(n*5))*ease(t,0,.1),x=p[0]-(b[1]-a[1])/L*s,y=p[1]+(b[0]-a[0])/L*s;return Terrain.point(view(),[x,y,m.h(x,y)+.006])}
    const t=pace(clamp(u,0,1)),r=.1+t*.94,wide=.27*ease(t,0,.18)*(.55+t*.45);
    return at3(...polar(o*Math.PI/4+Math.sin(t*TAU*TURNS)*wide,r,glide(r)+.03))}
  function drawSkier(dt){
    const a=cur(),board=st.ride==='board';if(!a||st.ride==='off'){spray=[];return}const o=oct(a.z),m=real();if(m?far()||!skiRun(m):!front(o)){spray=[];return}
    // fades behind a ridge and back out again. Snow spray waits until the map is still
    const seenNow=!m||Terrain.seen(m,view(),spot(st.ski,pace(clamp(st.run/RUN,0,1)))),eye=m?[st.v,st.cam.t,st.cam.k,...st.cam.p].map(x=>x.toFixed(3)).join():"";
    st.show=still.matches?+seenNow:clamp((st.show??1)+(seenNow?dt:-dt)*4,0,1);const moved=eye!==st.eye;st.eye=eye;if(moved)spray=[];
    if(!st.show){st.run=(st.run+dt)%(RUN+.7);spray=[];return}
    st.run=still.matches?RUN*.5:(st.run+dt)%(RUN+.7);
    const u=st.run/RUN,D=.012,p=skierAt(o,u),b=skierAt(o,u-D),f=skierAt(o,u+D),fade=ease(u,0,.05)*(1-ease(u,.95,1.04))*st.show;
    // the track: thin and faint at the far end, fresh behind the skis
    ctx.lineCap="butt";let q=skierAt(o,Math.max(0,u-.36));
    for(let k=1;k<=60;k++){const w=u-.36*(1-k/60);if(w<=0||w>1)continue;const n=skierAt(o,w);
      if(w>.36/60){ctx.strokeStyle=`rgba(40,66,112,${(.5*k/60*(1-ease(u,1,1.07))*st.show).toFixed(3)})`;ctx.lineWidth=(board?1.3:.8)+(board?2.2:1.6)*k/60;ctx.beginPath();ctx.moveTo(q.x,q.y);ctx.lineTo(n.x,n.y);ctx.stroke()}q=n}
    const vx=(f.x-b.x)/2,vy=(f.y-b.y)/2,bend=u>D&&u<1-D?clamp((f.x-2*p.x+b.x)*(120/K)*.95,-1,1):0,hard=Math.abs(bend);
    st.lean+=(bend-st.lean)*(still.matches?1:Math.min(1,dt*6.5));const L=st.lean,k=clamp(K/115,.85,1.35);
    // snow thrown to the outside of each turn, more of it when the snow is soft
    const soft=["Powder","Soft, chopped","Softened","Slush"].includes(a.sf.at(hourIx()).n);
    if(!still.matches&&!moved&&fade>.6&&hard>.25&&Math.random()<dt*(soft?70:16)*hard)spray.push({x:p.x-CX,y:p.y-CY+2,vx:-Math.sign(bend)*(14+Math.random()*26),vy:-8-Math.random()*(soft?26:10),l:1,r:1+Math.random()*(soft?1.7:.7)});
    spray=spray.filter(s=>{s.l-=dt*1.7;s.x+=s.vx*dt;s.y+=s.vy*dt;s.vy+=70*dt;if(s.l<=0)return false;ctx.fillStyle=`rgba(255,255,255,${s.l*.9})`;ctx.beginPath();ctx.arc(CX+s.x,CY+s.y,s.r*(.5+s.l*.6),0,TAU);ctx.fill();return true});
    ctx.lineCap="round";if(fade<=0)return;
    const len=Math.hypot(vx,vy)||1,hx=vx/len,hy=vy/len,tuck=(1-Math.abs(L))*1.6; // legs flex between turns, extend through them
    const hip=[L*4.5,-7.2+tuck],sh=[L*6.2+hx*.8,-13.4+tuck*1.4],head=[L*6.6+hx*1.5,-17.8+tuck*1.5];
    const line=(c,w,...pts)=>{ctx.strokeStyle=c;ctx.lineWidth=w;ctx.beginPath();pts.forEach((z,i)=>i?ctx.lineTo(z[0],z[1]):ctx.moveTo(z[0],z[1]));ctx.stroke()};
    ctx.save();ctx.globalAlpha=fade;ctx.translate(p.x,p.y);ctx.scale(k,k);ctx.lineJoin="round";
    ctx.fillStyle="rgba(20,34,66,.22)";ctx.beginPath();ctx.ellipse(-L*3,2.5,8,2.4,0,0,TAU);ctx.fill();
    if(board){
      // sideways stance: both feet across the board, arms out along it, deeper lean than on skis
      const bl=L*1.35,nose=[hx*10,1+hy*10],tail=[-hx*9,1-hy*9],h2=[bl*5,-6.4+tuck],s2=[bl*7.2,-12.6+tuck*1.5],hd=[bl*7.8+hx*.8,-17+tuck*1.6];
      line("#0c7f86",4.2,tail,nose);line("#25d0c4",2.4,tail,nose);
      for(const s of[-1,1]){const x=hx*s*4,y=hy*s*4;line("#22344f",2.8,[x,y],[x*.95+bl*3.6,-3.6+y*.5+tuck*.5],[h2[0]+hx*s*1.2,h2[1]])}
      line("#7a4dff",5.8,h2,s2);
      for(const s of[-1,1]){const el=[s2[0]+hx*s*4.6-bl*.6,s2[1]+1.8+hy*s*2-Math.abs(L)*.8];line("#6237e0",2.5,[s2[0]+hx*s*1.4,s2[1]+.8],el,[el[0]+hx*s*3-bl*1.2,el[1]+1.2-s*L*2])}
      ctx.fillStyle="#ff7a45";ctx.beginPath();ctx.arc(hd[0],hd[1],3.5,0,TAU);ctx.fill();
      line("#17263a",1.8,[hd[0]+hx*1.4,hd[1]-.2],[hd[0]+hx*3.2,hd[1]-.2]);
    }else{
    for(const s of[-1,1]){const x=s*2.1,y=s*L*-.9;line("#17263a",1.9,[x-hx*6.5,y+1-hy*6.5],[x+hx*7.5,y+1+hy*7.5]);
      line("#22344f",2.6,[x,y],[x*.7+L*3.4+hx*1.2,-3.8+tuck*.6],[hip[0]+s*.8,hip[1]])}
    line("#ff3d6e",5.6,hip,sh);
    for(const s of[-1,1]){const hand=[sh[0]+s*5.4+hx*1.6,sh[1]+4.2-s*L*1.8];line("#6b7a90",1,hand,[hand[0]-hx*2.5+s*1.5,hand[1]+8.5]);line("#e02558",2.4,[sh[0]+s*1.6,sh[1]+.6],hand)}
    ctx.fillStyle="#ffcf57";ctx.beginPath();ctx.arc(head[0],head[1],3.5,0,TAU);ctx.fill();
    line("#17263a",1.8,[head[0]+hx*1.6-1.6,head[1]-.2],[head[0]+hx*1.6+1.6,head[1]-.2]);
    }
    ctx.restore();
  }
  // snow or rain only while it's coming down. In dry hours these are thin streaks that blow sideways with the wind
  function drawWind(mph,from,dt,wet,rain){
    const to=rad(from+180),v=mph*.045,e=Math.sin(to)*v,n=Math.cos(to)*v,fall=(rain?2.2:.22)*wet,want=Math.round(8+mph*1.2+wet*(20+mph));
    while(flakes.length<want)flakes.push([Math.random()*3.4-1.7,Math.random()*3.4-1.7,Math.random()*1.7-.2]);flakes.length=want;
    const wrap=(x,a,b)=>x<a?x+b-a:x>b?x-(b-a):x,tail=.05+.13*(1-wet);
    ctx.lineCap="round";ctx.strokeStyle=rain?"rgba(160,205,255,.75)":`rgba(255,255,255,${(.3+.55*wet).toFixed(2)})`;
    flakes.forEach((f,i)=>{f[0]=wrap(f[0]+e*dt,-1.7,1.7);f[1]=wrap(f[1]+n*dt,-1.7,1.7);f[2]=wrap(f[2]-fall*dt,-.2,1.5);
      const a=at3(...f),b=at3(f[0]-e*tail,f[1]-n*tail,f[2]+fall*tail);ctx.lineWidth=rain?1.2:1+i%3*.6*wet;ctx.beginPath();ctx.moveTo(a.x,a.y);ctx.lineTo(b.x+.1,b.y);ctx.stroke()});
  }
  function pin(p,o,on,lit){const r=on?15:12;
    if(lit){ctx.lineCap="round";for(const c of["#fff","#f08c00"]){ctx.strokeStyle=c;ctx.lineWidth=c==="#fff"?5:2.6;for(let i=0;i<8;i++){const g=i*TAU/8;ctx.beginPath();ctx.moveTo(p.x+Math.cos(g)*(r+3),p.y+Math.sin(g)*(r+3));ctx.lineTo(p.x+Math.cos(g)*(r+6),p.y+Math.sin(g)*(r+6));ctx.stroke()}}}
    ctx.fillStyle=lit?"#ffb01f":"#14264d";ctx.strokeStyle=on?"#ff3d6e":"#fff";ctx.lineWidth=on?3.5:1.5;ctx.beginPath();ctx.arc(p.x,p.y,r,0,TAU);ctx.fill();ctx.stroke();
    ctx.fillStyle=lit?"#3a2400":"#fff";ctx.font=`700 ${on?12:10}px system-ui`;ctx.textAlign="center";ctx.fillText(short(o),p.x,p.y+.5)}
  const pinAt=o=>at3(...polar(o*Math.PI/4,.7,rise(.7)+.1));
  function drawPins(look){
    ctx.textAlign="center";ctx.textBaseline="middle";
    const n=at3(...polar(0,1.34,0));ctx.font="600 11px system-ui";ctx.fillStyle="rgba(255,255,255,.9)";if(!Object.keys(look).some(o=>front(+o)&&Math.hypot(pinAt(+o).x-n.x,pinAt(+o).y-n.y)<44))ctx.fillText("North",n.x,n.y);
    const sel=cur()&&oct(cur().z);
    for(const o of Object.keys(look).map(Number).sort((a,b)=>(a===sel)-(b===sel))){if(!front(o))continue;const p=pinAt(o),on=o===sel,r=on?17:14;
      const lit=look[o].lit;
      if(lit){ctx.strokeStyle="#fff";ctx.lineWidth=5;ctx.lineCap="round";for(const c of["#fff","#f08c00"]){ctx.strokeStyle=c;ctx.lineWidth=c==="#fff"?5:2.6;for(let i=0;i<8;i++){const g=i*TAU/8;ctx.beginPath();ctx.moveTo(p.x+Math.cos(g)*(r+3),p.y+Math.sin(g)*(r+3));ctx.lineTo(p.x+Math.cos(g)*(r+6.5),p.y+Math.sin(g)*(r+6.5));ctx.stroke()}}}
      ctx.fillStyle=lit?"#ffb01f":"#14264d";ctx.strokeStyle=on?"#ff3d6e":"#fff";ctx.lineWidth=on?4:1.5;ctx.beginPath();ctx.arc(p.x,p.y,r,0,TAU);ctx.fill();ctx.stroke();
      if(!lit&&look[o].gray<.5){const x=p.x+r*.8,y=p.y-r*.85;ctx.fillStyle="#fff";ctx.beginPath();ctx.arc(x,y,7.5,0,TAU);ctx.fill();ctx.fillStyle="#38568f";ctx.beginPath();ctx.arc(x,y,5,-.9,2.5);ctx.arc(x-2.1,y-2.1,4.3,2,-.4,true);ctx.fill()}
      ctx.fillStyle=lit?"#3a2400":"#fff";ctx.font=`700 ${on?13:11}px system-ui`;ctx.fillText(short(o),p.x,p.y+.5)}
  }
  function windNow(){const a=cur(),hw=hourlyWind(day,a.w);return hw?hw[hourIx()-9]:[a.w.wind,a.w.dir]}
  function render(dt=0){
    if(!W||!mesh||!cur())return;
    const look=sideLook(),a=cur(),cloud=cloudAt(a,st.h),[mph,from]=windNow(),wx=rot(-Math.sin(rad(from)),-Math.cos(rad(from)))[0]*mph/10;
    const m=real();
    if(!!m!==el.pic.classList.contains("map")){el.pic.classList.toggle("map",!!m);drawnKey=skyWas=""}
    if(m){const k=[W,Hh,cloud,st.h.toFixed(2)].join(),t=performance.now();if(k!==skyWas||t-skyAt>100||still.matches){skyWas=k;skyAt=t;const over=ctx;ctx=el.back.getContext("2d");sky(cloud);drawClouds(cloud,wx);ctx=over}ctx.clearRect(0,0,W,Hh)}else{sky(cloud);drawClouds(cloud,wx)}
    if(m){if(!st.cam||st.cam.mt!==MT)frame(false);drawReal(m);drawTrack();drawSky(cloud,a);drawSkier(dt);drawLabels(m,look)}
    else{drawTrack();drawSky(cloud,a);drawMountain(look);drawFlag(wx);drawPins(look);drawSkier(dt)}
    {const rain=a.sf.at(hourIx()).rain;drawWind(mph,from,dt,rain?1:snowAt(a,st.h),rain)}
  }
  function turn(a,b){const d=follow(a,b);st.v+=d;if(st.vTo!==null)st.vTo+=d}
  function step(now){
    raf=0;
    // nothing but snow and the skier moving: half the frames are enough, and the rest of the page stays quick
    const c=st.cam,to=st.camTo,busy=drag||st.play||st.fling||st.vTo!==null||Math.abs(st.hTo-st.h)>.005||now<st.quick||c&&to&&real()&&(Math.abs(to.k/c.k-1)>.002||Math.hypot(...to.p.map((x,i)=>x-c.p[i]))*c.k>.3);
    if(!busy&&now-last<29){raf=requestAnimationFrame(step);return}
    const dt=Math.min(.05,(now-last)/1000||0);last=now;st.t+=dt;
    if(st.play){st.hTo=Math.min(15,st.hTo+dt*.85);if(st.hTo>=15)play(false)}
    const h0=hourIx(),was=st.h;st.h+=(st.hTo-st.h)*Math.min(1,dt*9);turn(was,st.h);thumb();if(hourIx()!==h0)info();
    if(st.vTo!==null){let d=((st.vTo-st.v)%TAU+TAU*1.5)%TAU-Math.PI;st.v+=d*Math.min(1,dt*6);if(Math.abs(d)<.004)st.vTo=null}
    if(st.cam&&st.camTo){const f=Math.min(1,dt*5),a=st.cam,b=st.camTo;a.p=a.p.map((x,i)=>x+(b.p[i]-x)*f);a.k*=Math.pow(b.k/a.k,f);a.t+=(b.t-a.t)*f}
    if(st.fling&&real()){const v=st.fling,f=Math.pow(.92,dt*60);slide(v[0]*dt,v[1]*dt);v[0]*=f;v[1]*=f;if(Math.hypot(...v)<4)st.fling=null}
    render(dt);wake();
  }
  // the slider's knob rides along with the sun, except while a finger is on it
  function thumb(){if(!st.grab)el.hour.value=st.h}
  function wake(){if(!raf&&st.vis&&!still.matches)raf=requestAnimationFrame(step);else if(still.matches){st.h=st.hTo;thumb();if(st.vTo!==null)st.v=st.vTo;st.vTo=null;if(st.cam&&st.camTo)st.cam={...st.camTo,mt:st.cam.mt};render()}}

  function play(on){st.play=on;if(on&&st.hTo>=14.9){st.vTo=(st.vTo??st.v)+follow(st.h,9);st.hTo=st.h=9}if(on)st.free=false;if(on&&still.matches){st.play=false;st.hTo=st.hTo>=15?9:Math.floor(st.hTo)+1;info()}
    el.play.innerHTML=st.play?`<svg viewBox="0 0 24 24" width="24" height="24" aria-hidden="true"><rect x="6.5" y="5.5" width="4" height="13" rx="1.2" fill="currentColor"/><rect x="13.5" y="5.5" width="4" height="13" rx="1.2" fill="currentColor"/></svg>`:`<svg viewBox="0 0 24 24" width="26" height="26" aria-hidden="true"><path d="M8 5.5v13l11-6.5z" fill="currentColor"/></svg>`;el.play.setAttribute("aria-label",st.play?"Pause":"Play the day");wake()}
  const names=()=>[...new Set([...all].sort((a,b)=>b.z[2]-a.z[2]).map(a=>title(a.z)))]; // highest first
  const when=h=>`${wd(day)} ${fmt(h)}`;
  function info(){
    const a=cur();if(!a)return;icons();const h=hourIx(),f=a.sf.at(h),s=strength(a,h),[mph,from]=windNow(),off=diff(a.z[1],from);
    thumb();el.hour.style.setProperty("--sky",`linear-gradient(90deg,${skyFill(hoursOf(a,day))})`);el.out.textContent=fmt(h);el.dy.textContent=wd(day);el.hour.setAttribute("aria-valuetext",fmt(h));
    el.info.innerHTML=`<div class="facts">${skyIcon(a,day,h,24)}<b class="${pill(f.n)}">${f.n}</b><b>${Math.round(f.air)}°</b><b>${mph} mph</b></div><span class="m">${runsAt(a,day,[h])}</span><button type="button" class="go">Hour by hour</button>`;
    // the key: dots for the ground, lines for what's drawn on it
    const m=real(),dot=(c,n)=>`<span><i style="background:${c}"></i>${n}</span>`,line=(c,n)=>`<span><i class="l" style="background:${c}"></i>${n}</span>`;
    el.zm.hidden=!m;el.plain.hidden=!mapped();el.cv.style.touchAction=m?"none":"";
    const why=noSun(a,day,h);el.key.innerHTML=(why?`<b class="why0">${skyIcon(a,day,h,22)}${why}</b>`:dot("#ffc640","Sun")+dot("#ffe7a8","Weak sun")+dot("#4a72b8","Shade"))+(m?[...new Set(runsIn(m,z=>z[0]===a.z[0]).map(r=>snowOf(a,r,h)))].map(n=>line(`rgb(${PAL(n).map(x=>Math.round(x*255))})`,n)).join("")+line("#e8395a","Lift"):"");
    el.info.querySelector(".go").onclick=()=>openSide(a.z[0]);
  }
  function icons(){el.sides.querySelectorAll("button").forEach(b=>{const a=sides().find(x=>oct(x.z)==b.dataset.s),s=strength(a,hourIx()),t=b.textContent;
    b.innerHTML=skyIcon(a,day,hourIx(),18)+t;b.setAttribute("aria-label",`${t}, ${snowsOn(a,day,hourIx())?["","light snow","heavy snow"][snowsOn(a,day,hourIx())]:overcast(a,day,hourIx())?"cloudy":s>.45?"strong sun":s>.15?"weak sun":"shade"}`)})}
  function buttons(){
    el.sides.innerHTML=[...sides()].sort((a,b)=>a.z[1]-b.z[1]).map(a=>`<button type="button" data-s="${oct(a.z)}" aria-pressed="${a===cur()}" class="${a===cur()?"on":""}">${dirName(a.z[1])[0].toUpperCase()+dirName(a.z[1]).slice(1)}</button>`).join("");icons();
    el.zones.textContent=st.zone;
  }
  function choose(o){const a=sides().find(x=>oct(x.z)===o);if(!a)return;if(st.pick!==a.z[0]){st.run=0;spray=[]}st.pick=a.z[0];st.free=false;st.vTo=rad(o*45);if(real()&&st.whole)frame(false);buttons();info();wake()}
  function pickZone(name,side){st.zone=name;st.found=null;const s=sides();st.pick=side||s[0].z[0];build();frame(false);
    // start by looking at the middle of the sides this zone has
    showArea(name);
    let x=0,y=0;s.forEach(a=>{x+=Math.sin(rad(a.z[1]));y+=Math.cos(rad(a.z[1]))});st.free=false;st.vTo=Math.atan2(x,y);buttons();info();wake()}

  function size(){const w=el.cv.clientWidth;if(!w)return;const r=Math.min(2,devicePixelRatio||1);W=w;Hh=w>700?440:400;el.cv.style.height=Hh+"px";el.cv.width=el.back.width=W*r;el.cv.height=el.back.height=Hh*r;skyWas="";for(const c of[ctx,el.back.getContext("2d")])c.setTransform(r,0,0,r,0,0);
    K=Math.min(W*.285,Hh*.3);CX=W/2;CY=Hh*.63;if(real())frame(st.whole);render()}
  function setup(){
    const box=document.getElementById("scene");
    box.innerHTML=`<div class="zp"><button type="button" class="drop" aria-haspopup="dialog"></button></div><div class="pic"><canvas class="layer"></canvas><canvas class="main" role="img" aria-label="Spinning model of the zone. Gold sides are in sun, blue sides in shade. The buttons and slider below do the same things."></canvas><button type="button" class="ride"></button><div class="plain" role="group" aria-label="Map style" hidden><button type="button" data-m="0">3D</button><button type="button" data-m="1">Simple</button></div><div class="zm" hidden><button type="button" aria-label="Zoom in">+</button><button type="button" class="whole" aria-pressed="false" aria-label="Whole mountain" title="Whole mountain"><svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/></svg></button><button type="button" aria-label="Zoom out">−</button></div></div><div class="key"></div><div class="ctl"><button type="button" class="play" aria-label="Play the day"><svg viewBox="0 0 24 24" width="26" height="26" aria-hidden="true"><path d="M8 5.5v13l11-6.5z" fill="currentColor"/></svg></button><div class="tl"><div class="tw"><span class="dy"></span><output></output></div><input type="range" min="9" max="15" step="any" aria-label="Hour"><div class="ticks" aria-hidden="true"><span style="--f:0">9 am</span><span style="--f:.5">noon</span><span style="--f:1">3 pm</span></div></div></div><div class="sd"></div><div class="info" aria-live="polite"></div>`;
    Object.assign(el,{zones:box.querySelector(".zp .drop"),cv:box.querySelector(".main"),back:box.querySelector(".layer"),pic:box.querySelector(".pic"),play:box.querySelector(".play"),hour:box.querySelector("input"),out:box.querySelector("output"),dy:box.querySelector(".dy"),sides:box.querySelector(".sd"),info:box.querySelector(".info"),zm:box.querySelector(".zm"),plain:box.querySelector(".plain"),whole:box.querySelector(".whole"),key:box.querySelector(".key")});
    // the simple diagram instead of the real map, remembered
    const mark=()=>{for(const b of el.plain.children)b.setAttribute("aria-pressed",(b.dataset.m==="1")===!!st.simple)};
    const plain=on=>{st.simple=on;st.fling=null;st.free=false;mark();if(!all||!all.length)return;const a=cur();spray=[];st.run=0;if(a)st.vTo=rad(oct(a.z)*45);if(!on)frame(false);info();wake()};
    try{st.simple=localStorage.getItem("simple")==="1"}catch(e){}mark();
    el.plain.onclick=e=>{const b=e.target.closest("button");if(!b||(b.dataset.m==="1")===!!st.simple)return;st.touched=true;plain(!st.simple);try{localStorage.setItem("simple",st.simple?"1":"0")}catch(_){}};
    {const[a,c,b]=el.zm.children;a.onclick=()=>{st.touched=true;st.whole=false;zoom(1.6)};b.onclick=()=>{st.touched=true;zoom(1/1.6)};c.onclick=()=>{st.touched=true;frame(!st.whole);wake()}}
    ctx=el.cv.getContext("2d");
    el.play.onclick=()=>{st.touched=true;play(!st.play)};el.hour.oninput=()=>{st.touched=true;play(false);st.hTo=+el.hour.value;wake();if(still.matches)info()};
    el.hour.onpointerdown=()=>{st.grab=true};
    // let go: glide to the nearest hour, since the facts are by the hour
    const drop=()=>{if(!st.grab)return;st.grab=false;st.hTo=Math.round(st.hTo);wake();if(still.matches)info()};
    el.hour.onpointerup=el.hour.onpointercancel=el.hour.onchange=drop;
    // keys move a full hour
    el.hour.onkeydown=e=>{const now=Math.round(st.hTo),to={ArrowRight:now+1,ArrowUp:now+1,ArrowLeft:now-1,ArrowDown:now-1,Home:9,End:15,PageUp:now+2,PageDown:now-2}[e.key];if(to===undefined)return;e.preventDefault();st.touched=true;play(false);st.hTo=clamp(to,9,15);wake();if(still.matches)info()};
    // small easter egg: swap the skier for a snowboarder, remembered on this device only
    // skier, snowboarder, off: remembered
    const rb=box.querySelector(".ride"),RIDES=["ski","board","off"],ride=r=>{st.ride=r;rb.textContent=r==="board"?"🏂":"⛷️";rb.classList.toggle("off",r==="off");rb.setAttribute("aria-label",{ski:"Skier on",board:"Snowboarder on",off:"Skier off"}[r]);wake();if(still.matches)render()};
    let saved;try{saved=localStorage.getItem("ride")}catch(e){}ride(RIDES.includes(saved)?saved:"ski");
    rb.onclick=()=>{ride(RIDES[(RIDES.indexOf(st.ride)+1)%3]);try{localStorage.setItem("ride",st.ride)}catch(_){}};
    el.sides.onclick=e=>{const b=e.target.closest("button");if(b)st.touched=true;if(b)choose(+b.dataset.s)};
    el.zones.onclick=()=>openSheet(MTS[MT].name,names().map(n=>[n,`<strong>${n}</strong><em>${all.filter(a=>title(a.z)===n).map(a=>dirTag(a.z)).join("")}</em>`]),st.zone,n=>{st.touched=true;pickZone(n)});
    const xy=e=>{const b=el.cv.getBoundingClientRect();return[e.clientX-b.left,e.clientY-b.top]};
    // a mouse drag turns and tilts the mountain, a right-drag or shift-drag slides it. One finger slides, two turn and tilt
    const fingers=new Map();let two=null;
    const pair=()=>{const[a,b]=[...fingers.values()];return{x:(a[0]+b[0])/2,y:(a[1]+b[1])/2,d:Math.hypot(a[0]-b[0],a[1]-b[1])||1,a:Math.atan2(b[1]-a[1],b[0]-a[0])}};
    el.cv.oncontextmenu=e=>{if(real())e.preventDefault()};
    // scroll wheel or trackpad: zoom to the pointer. Once it is zoomed all the way out the page scrolls again
    el.cv.addEventListener("wheel",e=>{const m=real();if(!m||e.deltaY>0&&st.cam.k<=least()*1.001)return;e.preventDefault();const[x,y]=xy(e),g=Terrain.pick(m,view(),x,y);byHand();
      st.cam.k=clamp(st.cam.k*Math.exp(-clamp(e.deltaY*(e.deltaMode===1?16:1),-60,60)*(e.ctrlKey?.01:.0025)),least(),1400);hold(g,x,y);wake();if(still.matches)render()},{passive:false});
    el.cv.onpointerdown=e=>{st.touched=true;fingers.set(e.pointerId,xy(e));st.fling=null;if(fingers.size>=2&&real()){two=pair();drag=null;try{el.cv.setPointerCapture(e.pointerId)}catch(_){}return}const[x,y]=xy(e),s=sunPt(st.h);drag={x,y,x0:x,y0:y,turn:e.pointerType==="mouse"&&!(e.button===2||e.ctrlKey||e.shiftKey||e.altKey||e.metaKey),v:[0,0],at:e.timeStamp,sun:Math.hypot(x-s.x,y-s.y)<32};try{el.cv.setPointerCapture(e.pointerId)}catch(_){}};
    el.cv.onpointermove=e=>{if(fingers.has(e.pointerId))fingers.set(e.pointerId,xy(e));
      const m=real();
      if(two&&fingers.size===2&&m){ // two fingers: pinch to zoom, twist to turn, both up or down to tilt
        const n=pair(),g=Terrain.pick(m,view(),two.x,two.y);byHand();st.cam.k=clamp(st.cam.k*n.d/two.d,least(),1400);
        {const da=Math.atan2(Math.sin(n.a-two.a),Math.cos(n.a-two.a));st.v-=da;n.turned=(two.turned||0)+Math.abs(da)}st.cam.t=clamp(st.cam.t+(n.y-two.y)*.0045,LOW,HIGH);hold(g,n.x,two.y);two=n;wake();return}
      if(!drag)return;const[x,y]=xy(e);
      if(drag.sun){play(false);let b=9,m=1e9;const v=st.v;for(let h=9;h<=15;h+=.1){st.v=v+follow(st.h,h);const p=sunPt(h),d=Math.hypot(p.x-x,p.y-y);if(d<m){m=d;b=h}}st.v=v;st.hTo=b;if(still.matches){st.h=b;info()}}
      else if(m){if(!drag.on&&Math.hypot(x-drag.x0,y-drag.y0)<6)return;
        if(!drag.on){drag.on=true;drag.g=pivot()}
        const dx=x-drag.x,dy=y-drag.y;byHand();
        if(drag.turn){st.v-=dx*.009;st.cam.t=clamp(st.cam.t+dy*.006,LOW,HIGH);const o=drag.g;o.x+=(W/2-o.x)*.06;o.y+=(view().y-o.y)*.06;hold(o.g,o.x,o.y)}
        else{slide(dx,dy);const s=Math.max(8,e.timeStamp-drag.at)/1000;drag.v=[drag.v[0]*.6+dx/s*.4,drag.v[1]*.6+dy/s*.4]}
        drag.at=e.timeStamp}
      else if(Math.abs(x-drag.x0)>5){st.free=true;st.vTo=null;st.v+=(x-drag.x)*.011}
      drag.x=x;drag.y=y;wake()};
    el.cv.onpointerup=e=>{fingers.delete(e.pointerId);if(two){if(two.turned>rad(8)&&fingers.size<2&&real()){const c=st.cam;st.camTo={p:pivot().g,t:c.t,k:c.k};st.quick=performance.now()+600;wake()}two=fingers.size>1?pair():null;if(fingers.size===1){const[x,y]=[...fingers.values()][0];drag={x,y,x0:x,y0:y,on:true,v:[0,0],at:e.timeStamp}}return}if(!drag)return;const[x,y]=xy(e),tap=Math.hypot(x-drag.x0,y-drag.y0)<6&&!drag.sun&&!drag.on;if(drag.on&&!drag.turn&&!still.matches&&e.timeStamp-drag.at<80){st.fling=drag.v;wake()}drag=null;if(!tap)return;
      if(real()){tapReal(real(),x,y);return}
      let best=null,m=46;for(const a of sides()){const o=oct(a.z);if(!front(o))continue;const p=pinAt(o),d=Math.hypot(p.x-x,p.y-y);if(d<m){m=d;best=o}}if(best!==null)choose(best)};
    el.cv.onpointercancel=e=>{fingers.delete(e.pointerId);two=null;drag=null};
    new ResizeObserver(()=>requestAnimationFrame(size)).observe(el.cv);
    new IntersectionObserver(x=>{st.vis=x[0].isIntersecting;last=performance.now();wake()}).observe(el.cv);
  }
  let mt=null;
  return{
    // a trail picked in search: drawn brighter until another area is picked
    find(name){st.found=name?name.toLowerCase():null;st.waysKey=null;drawnKey="";if(real())frame(false);wake()},
    // f = {key, hour}: the side and hour to open on
    set(list,d,f){
      if(!ctx)setup();all=list;const fresh=mt!==MT||day!==d;day=d;mt=MT;
      if(window.Terrain){const id=MT;Terrain.load(id).then(ok=>{if(ok&&id===MT){frame(false);info();wake();if(still.matches)render()}})}
      if(fresh)st.touched=false;
      if(fresh||!st.touched||!names().includes(st.zone))this.focus(f);
      else{if(!sides().some(a=>a.z[0]===st.pick))st.pick=sides()[0].z[0];buttons();info();wake()}
    },
    focus(f){
      const a=all.find(x=>x.z[0]===f.key)||all[0];play(false);st.hTo=f.hour;if(!mesh)st.h=f.hour;
      if(st.zone!==title(a.z)||!mesh)pickZone(title(a.z));
      frame(false);st.pick=a.z[0];st.free=false;st.vTo=rad(oct(a.z)*45)-follow(st.h,st.hTo);st.run=0;spray=[];buttons();info();wake();
    },
    // the same, but chosen by the person, so it stays put
    show(f){this.focus(f);st.touched=true},st,sunPt,sunAt,sideLook,skierAt};
})();
