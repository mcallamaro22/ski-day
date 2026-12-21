// The snowpack on the Snow tab: each day's snowfall lands as a layer. Plain canvas, no libraries.
// Layers are snowfall as it landed. Real snow settles, and the older snow underneath isn't measured.
window.Snow=(()=>{
  const still=matchMedia("(prefers-reduced-motion: reduce)"),TAU=Math.PI*2,H=290,BASE=48,COLS=48;
  const clamp=(x,a,b)=>Math.max(a,Math.min(b,x)),st={at:0,sel:0,vis:false,t:0};
  let eyes=[],box,cv,ctx,W=350,days=[],layers=[],wave=new Float32Array(COLS),vel=new Float32Array(COLS),flakes=[],puffs=[],raf=0,last=0;

  // one entry per day: measured days from the history, then today's and tomorrow's forecast
  function list(){
    const past=HIST[MT].map(([d,hi,lo,ref,n,c,rain=0])=>({d,hi,lo,ref,n,c,rain,guess:MT==="lo"})),end=past.length?past[past.length-1].d:"";
    const next=DAYS.filter(d=>d>end&&MTS[MT].days[d]&&MTS[MT].days[d].S24!=null).map(d=>{const p=MTS[MT].days[d];return{d,hi:p.T,lo:p.lo,ref:TOP,n:p.S24,c:p.C/100,rain:p.R24||0,soon:true}});
    return [...past,...next];
  }
  const wet=x=>x.rain>=.1&&x.hi>32,melt=x=>x.hi>=34||wet(x);
  const total=i=>days.slice(0,i+1).reduce((a,x)=>a+x.n,0);
  // snowfall layers, plus one thin crust for each run of warm days
  function build(){
    layers=[];days.forEach((x,i)=>{
      if(x.n>0)layers.push({i,to:i,x,n:x.n,kind:x.hi>=30?"heavy":"dry",h:0});
      if(melt(x)){const l=layers[layers.length-1];if(l&&l.kind==="crust"&&!!l.x.soon===!!x.soon)l.to=i;else layers.push({i,to:i,x,n:0,kind:"crust",h:0})}
    });
  }
  const scale=()=>Math.min(13,165/Math.max(1,total(days.length-1)));
  const want=l=>l.i>st.at?0:l.kind==="crust"?7:Math.max(5,l.n*scale());
  const layerAt=i=>layers.findIndex(l=>l.kind!=="crust"&&l.i===i)>=0?layers.findIndex(l=>l.kind!=="crust"&&l.i===i):layers.findIndex(l=>i>=l.i&&i<=l.to);

  const COLOR={dry:["#ffffff","#dcebf7"],heavy:["#cfe0ef","#adc6dc"],crust:["#ffcf70","#f0a63a"]};
  const bump=(x,k)=>Math.sin(x*.021+k*1.9)*2.4+Math.sin(x*.047+k*3.1)*1.3;
  const waveAt=x=>{const p=clamp(x/W*(COLS-1),0,COLS-1.001),i=p|0;return wave[i]+(wave[i+1]-wave[i])*(p-i)};
  function tops(){let y=H-BASE;const out=[y];for(const l of layers){y-=l.h;out.push(y)}return out}
  const edge=(y,k,x)=>{const deep=clamp((H-BASE-y)/60,0,1);return y+bump(x,k)*clamp(deep*3+.4,0,1)+waveAt(x)*deep};
  function trace(y,k,back){for(let i=0;i<=40;i++){const x=(back?40-i:i)/40*W;ctx.lineTo(x,edge(y,k,x))}}

  function sky(x){
    const cloud=x.c,g=ctx.createLinearGradient(0,0,0,H*.75),dull=x.n>=1||cloud>.65;
    g.addColorStop(0,dull?"#3c5876":"#1f6fb2");g.addColorStop(1,dull?"#9db6ca":"#b6e0f2");ctx.fillStyle=g;ctx.fillRect(0,0,W,H);
    ctx.globalAlpha=clamp(1.15-cloud,.12,1);ctx.fillStyle="#ffd257";ctx.beginPath();ctx.arc(W-56,52,21,0,TAU);ctx.fill();ctx.globalAlpha=1;
    // far mountains
    for(const[c,b,k]of[["rgba(255,255,255,.22)",150,.013],["rgba(255,255,255,.3)",180,.021]]){ctx.fillStyle=c;ctx.beginPath();ctx.moveTo(0,H);for(let i=0;i<=30;i++){const X=i/30*W;ctx.lineTo(X,b-Math.abs(Math.sin(X*k+b))*52)}ctx.lineTo(W,H);ctx.fill()}
    const n=Math.round(cloud*5);for(let i=0;i<n;i++){const X=((i*97+st.t*(5+i))%(W+120))-60,Y=26+(i*29)%58,s=.75+(i%3)*.18;ctx.fillStyle=x.n>=1||wet(x)?"rgba(214,224,234,.8)":"rgba(255,255,255,.75)";ctx.beginPath();for(const[a,b,r]of[[-22,4,11],[-6,-4,16],[13,0,13],[27,5,9]]){ctx.moveTo(X+(a+r)*s,Y+b*s);ctx.arc(X+a*s,Y+b*s,r*s,0,TAU)}ctx.fill()}
  }
  function pack(){
    const T=tops();ctx.fillStyle="#7f97ad";ctx.beginPath();trace(T[0],0);ctx.lineTo(W,H);ctx.lineTo(0,H);ctx.fill();
    ctx.font="600 11px system-ui";ctx.textBaseline="middle";ctx.fillStyle="#fff";ctx.textAlign="left";ctx.fillText("Older snow",12,H-BASE/2+3);
    layers.forEach((l,k)=>{
      if(l.h<.6)return;const a=T[k],b=T[k+1],[c1,c2]=COLOR[l.kind],soon=l.x.soon;
      ctx.beginPath();trace(b,k+1);trace(a,k,true);ctx.closePath();
      const g=ctx.createLinearGradient(0,b,0,a);g.addColorStop(0,c1);g.addColorStop(1,c2);ctx.globalAlpha=soon?.62:1;ctx.fillStyle=g;ctx.fill();ctx.globalAlpha=1;
      if(soon){ctx.setLineDash([5,4]);ctx.lineWidth=1.5;ctx.strokeStyle="#fff";ctx.stroke();ctx.setLineDash([])}
      if(k===st.hit){ctx.lineWidth=3;ctx.strokeStyle="#d81b52";ctx.stroke()}
      if(l.kind!=="crust"&&l.h>=14){const m=x=>(edge(a,k,x)+edge(b,k+1,x))/2;ctx.fillStyle="#17324a";ctx.textAlign="left";ctx.fillText(md(l.x.d)+(soon?", forecast":""),12,m(35));ctx.textAlign="right";ctx.fillText(l.n+'"',W-12,m(W-20))}
    });
  }
  function render(){
    if(!ctx||!days.length)return;const x=days[st.at];sky(x);pack();
    const rain=wet(x);ctx.lineCap="round";
    for(const f of flakes){if(rain){ctx.strokeStyle="rgba(190,220,255,.75)";ctx.lineWidth=1.4;ctx.beginPath();ctx.moveTo(f.x,f.y);ctx.lineTo(f.x-2,f.y-9);ctx.stroke()}else{ctx.fillStyle="rgba(255,255,255,.92)";ctx.beginPath();ctx.arc(f.x,f.y,f.r,0,TAU);ctx.fill()}}
    for(const p of puffs){ctx.fillStyle=`rgba(255,255,255,${clamp(p.a,0,1)})`;ctx.beginPath();ctx.arc(p.x,p.y,p.r,0,TAU);ctx.fill()}
  }
  function step(now){
    raf=0;const dt=clamp((now-last)/1000,0,.04);last=now;st.t+=dt;const x=days[st.at];
    for(const l of layers){const w=want(l);l.h+=(w-l.h)*Math.min(1,dt*4.2);if(Math.abs(w-l.h)<.15)l.h=w}
    // the surface ripples like jelly when poked
    for(let n=0;n<2;n++){for(let i=0;i<COLS;i++){const a=wave[Math.max(0,i-1)],b=wave[Math.min(COLS-1,i+1)];vel[i]+=((a+b-2*wave[i])*420-wave[i]*60)*dt/2;vel[i]*=1-dt*1.7}for(let i=0;i<COLS;i++)wave[i]=clamp(wave[i]+vel[i]*dt/2,-16,16)}
    const T=tops(),floor=T[T.length-1],rate=wet(x)?70:x.n>0?20+x.n*9:0;
    if(Math.random()<rate*dt)flakes.push({x:Math.random()*W,y:-6,r:1.2+Math.random()*2,v:wet(x)?330:55+Math.random()*50,p:Math.random()*9});
    for(const f of flakes){f.y+=f.v*dt;if(!wet(x))f.x+=Math.sin(st.t*1.6+f.p)*14*dt}
    flakes=flakes.filter(f=>f.y<edge(floor,layers.length,f.x));
    for(const p of puffs){p.vy+=300*dt;p.x+=p.vx*dt;p.y+=p.vy*dt;p.a-=dt*1.3}puffs=puffs.filter(p=>p.a>0);
    render();wake();
  }
  function wake(){if(still.matches){for(const l of layers)l.h=want(l);flakes=[];render();return}if(!raf&&st.vis&&!document.hidden)raf=requestAnimationFrame(step)}
  function poke(x,force,n){if(still.matches)return;const c=clamp(Math.round(x/W*(COLS-1)),0,COLS-1);for(let i=-4;i<=4;i++)if(c+i>=0&&c+i<COLS)vel[c+i]+=force*Math.exp(-i*i/5);
    const T=tops(),y=edge(T[T.length-1],layers.length,x);for(let i=0;i<n;i++)puffs.push({x,y,vx:(Math.random()-.5)*130,vy:-50-Math.random()*110,r:1.5+Math.random()*3,a:.95})}

  function info(){
    const l=layers[st.hit],x=days[st.sel],crust=l&&l.kind==="crust"&&x.n===0,span=l&&l.to>l.i&&crust?`${md(days[l.i].d)} to ${md(days[l.to].d)}`:`${wd(x.d)}, ${md(x.d)}`,hi=crust?Math.max(...days.slice(l.i,l.to+1).map(y=>y.hi)):x.hi;
    const will=x.soon,where=x.soon||x.guess?"at the summit":`at the ${x.ref.toLocaleString()} ft weather station`;
    const head=crust?(wet(x)?(will?"Rain in the forecast":"Rain"):will?"Warm enough to melt":"A melt"):x.n?`${x.n}" of ${x.hi>=30?"heavier":"light, dry"} snow`:"No new snow";
    const body=wet(x)?`Rain soaks the snow, and it turns to ice when it freezes again.`:melt(x)?`It ${will?"should get":"got"} above freezing, so the top can melt and freeze into a crust, mostly lower down and on sunny sides.`:x.n?(x.hi>=30?(will?"It should fall close to freezing, so expect it denser.":"It fell close to freezing, so it's denser and holds together more."):(will?"It should be cold, so it should land light.":"It was cold, so it landed light.")):will?"It should stay cold enough that the snow already there won't melt much.":"Cold enough that the snow already there didn't melt much.";
    const t=total(st.at),h=box.querySelector(".sum"),est=days.slice(0,st.at+1).some(y=>y.guess&&y.n);
    h.innerHTML=t?`<b>${t}"</b> ${days[st.at].soon?`by ${wd(days[st.at].d)} night`:`through ${md(days[st.at].d)}`}, counting from ${md(days[0].d)}${est?" (estimated)":""}.`:`<b>0"</b> since ${md(days[0].d)}.`;
    box.querySelector(".lay").innerHTML=`<strong>${span}${will?" · forecast":x.guess?" · estimate":""}</strong><b>${head}</b><p>${body}</p><span>High of ${Math.round(hi)}° ${where}</span>`;
    box.querySelectorAll("[data-i]").forEach(b=>{b.setAttribute("aria-pressed",+b.dataset.i===st.sel);b.classList.toggle("later",+b.dataset.i>st.at)});
  }
  function go(i){st.at=st.sel=i;st.hit=layerAt(i);flakes=flakes.slice(-20);info();wake()}
  function tap(e){
    const r=cv.getBoundingClientRect(),x=e.clientX-r.left,y=e.clientY-r.top,T=tops(),top=edge(T[T.length-1],layers.length,x);
    if(y<top-10){return}
    poke(x,170,16);
    // nearest visible layer to the finger, so thin ones can still be picked
    let best=-1,d=16;layers.forEach((l,k)=>{if(l.h<3)return;const a=edge(T[k],k,x),b=edge(T[k+1],k+1,x),q=y>a?y-a:y<b?b-y:l.kind==="crust"?-1:0;if(q<d){d=q;best=k}});
    if(best>=0){st.hit=best;st.sel=layers[best].i;info()}wake();
  }
  function setup(el){
    box=el;const max=Math.max(4,...days.map(x=>x.n));
    box.innerHTML=`<canvas role="img" aria-label="Snow layers from the past week. The day buttons below give the same facts."></canvas>
      <div class="key"><span><i style="background:#fff;border:1px solid #9db6ca"></i>Light</span><span><i style="background:#adc6dc"></i>Heavier</span><span><i style="background:#f5b54d"></i>Melted, then froze</span></div>
      <p class="sum" aria-live="polite"></p>
      <div class="wk">${days.map((x,i)=>`<button type="button" data-i="${i}" aria-label="${wd(x.d)} ${md(x.d)}, ${x.n} inches${x.soon?", forecast":""}"><span class="col"><em>${x.n?x.n+'"':""}</em><i class="${x.soon?"soon":""}" style="height:${x.n?Math.max(4,x.n/max*44):2}px"></i></span><small>${wd(x.d).slice(0,2)}<br>${at(x.d).getDate()}</small></button>`).join("")}</div>
      <div class="lay" aria-live="polite"></div>`;
    cv=box.querySelector("canvas");ctx=cv.getContext("2d");
    const size=()=>{const w=cv.clientWidth;if(!w)return;W=w;const k=Math.min(3,devicePixelRatio||1);cv.width=W*k;cv.height=H*k;ctx.setTransform(k,0,0,k,0,0);render()};
    // stop watching the last mountain's canvas, or its removal would pause this one
    eyes.forEach(e=>e.disconnect());
    const ro=new ResizeObserver(()=>requestAnimationFrame(size));ro.observe(cv);size();
    const io=new IntersectionObserver(x=>{st.vis=x[x.length-1].isIntersecting;last=performance.now();wake()});io.observe(cv);eyes=[ro,io];
    cv.onclick=tap;box.querySelector(".wk").onclick=e=>{const b=e.target.closest("[data-i]");if(b)go(+b.dataset.i)};
  }
  return{
    set(el){days=list();build();flakes=[];puffs=[];wave.fill(0);vel.fill(0);if(raf)cancelAnimationFrame(raf);raf=0;
      if(!days.length){el.innerHTML="";ctx=null;return}st.at=st.sel=days.length-1;setup(el);st.hit=layerAt(st.sel);info();wake()},
    pick(d){const i=days.findIndex(x=>x.d===d);if(i>=0&&ctx)go(i)},
    st,get days(){return days},get layers(){return layers},total,tops,wake
  };
})();
document.addEventListener("visibilitychange",()=>{if(!document.hidden&&window.Snow&&Snow.days.length)Snow.wake()});
