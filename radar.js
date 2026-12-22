// Radar on the Snow tab: the past hour around the mountain on screen, then what NOAA's HRRR model expects over about the next day and a half.
// Plain images, no libraries, no account. Radar, forecast and state lines come from the Iowa Environmental Mesonet (public domain),
// the hills from USGS (public domain). US only.
window.Radar=(()=>{
  const IEM="https://mesonet.agron.iastate.edu/",HOUR=36e5,still=matchMedia("(prefers-reduced-motion: reduce)");
  let el=null,spot=null,z=7,at=5,on=false,timer=0,eye=null,drawn=0,run=0,shots=[];
  const PLAY='<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path d="M8 5.500v13l11-6.500z" fill="currentColor"/></svg>',STOP='<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><rect x="6.500" y="5.500" width="4" height="13" rx="1.200" fill="currentColor"/><rect x="13.500" y="5.500" width="4" height="13" rx="1.200" fill="currentColor"/></svg>';
  // the source's own color for each half step of strength from 7 dBZ up, repainted in the app's colors: pale blue, white, then pink when it's heavy. Anything weaker is speckle and left out
  const FROM="4f67a24b64a14761a0435e9f415b9e4361a24568a6486faa4a76ae4d7db24f84b6518bbb5699c3599fc75ba6cb5eadcf60b4d462bbd865c2dc67c9e06ad0e46fd6e868d6d759d6b352d6a24bd69043d67e3cd66d35d65b11d51811d11710cd1710c81610c4160fbc150fb7140eb3140eaf130eab130da6120da2120d9e110c99110c95100c91100b880f0b840e0a800e0a7c0d0a770d09730c096f0c096b0b08660b08620a095e09327308467d085b88076f9207849d0698a806adb205c1bd05d6c704ead204ffe200ffd800ffd300ffce00ffc900ffc400ffc000ffbb00ffb600ffb100ffac00ffa700ffa200ff9900ff9400ff8f00ff8a00ff8500ff8000ff0000f80000f10000ea0000e30000d50000cd0000c60000bf0000b80000b10000aa0000a300009b00009400008d00007f0000780000710000fffffffff5ffffeaffffdfffffd4ffffc9ffffbeffffb3ffff9dffff92ffff75fffc6bfdf960faf656f7f34bf4f040f1ed36efea2bece720e9e10be3b200ffac00fca400f7",RAMP=[[7,110,170,240,95],[16,147,208,255,190],[26,255,255,255,235],[36,255,176,208,240],[46,232,70,130,245],[60,160,20,90,250]],PAINT=new Map();
  for(let i=0;i<FROM.length/6;i++){const v=7+i/2,k=Math.max(1,RAMP.findIndex(p=>p[0]>=v)),b=RAMP[v>60?5:k],a=RAMP[v>60?5:k-1],f=b===a?0:(v-a[0])/(b[0]-a[0]),key=parseInt(FROM.substr(i*6,6),16);if(!PAINT.has(key))PAINT.set(key,[1,2,3,4].map(n=>Math.round(a[n]+(b[n]-a[n])*f)))}
  const world=(la,lo,k)=>{const n=256*2**k,s=Math.sin(la*Math.PI/180);return[(lo+180)/360*n,(.5-Math.log((1+s)/(1-s))/(4*Math.PI))*n]};
  const tile=(name,k,x,y)=>`${IEM}cache/tile.py/1.0.0/${name}/${k}/${x}/${y}.png?t=${Math.floor(drawn/3e5)}`,json=async u=>(await fetch(`${IEM}data/gis/images/4326/${u}?t=${Math.floor(drawn/6e4)}`)).json();
  // the past hour, ten minutes apart. The real time of the newest picture is filled in once known
  const past=()=>[50,40,30,20,10,0].map(age=>({age,name:"nexrad-n0q-900913"+(age?`-m${age}m`:""),when:null}));
  // every hour from the newest forecast, which reaches 18 hours, then every two hours from the last long one, which reaches 48
  const stampOf=t=>new Date(t).toISOString().replace(/\D/g,"").slice(0,12),ahead=(t,from)=>({when:t,soon:true,name:`hrrr::REFD-F${String(Math.round((t-from)/6e4)).padStart(4,"0")}-${stampOf(from)}`});
  const works=(from)=>new Promise(r=>{const i=new Image();i.onload=()=>r(true);i.onerror=()=>r(false);i.src=tile(ahead(from+48*HOUR,from).name,6,12,23)});
  async function forecast(){
    const out=[],next=(Math.floor(Date.now()/HOUR)+1)*HOUR;let last=next-HOUR;
    try{const a=Date.parse((await json("hrrr/refd_1080.json")).model_init_utc);for(let t=next;t<=a+18*HOUR;t+=HOUR){out.push(ahead(t,a));last=t}}catch(e){}
    let b=Math.floor((Date.now()-2*HOUR)/(6*HOUR))*6*HOUR;for(let n=0;n<4;n++,b-=6*HOUR)if(await works(b)){for(let t=last+2*HOUR;t<=b+48*HOUR;t+=2*HOUR)out.push(ahead(t,b));break}
    return out;
  }
  const views=()=>[...el.querySelectorAll(".rf")];
  // the tiles that cover the picture, for the map underneath
  function tiles(url,W,H){
    const [cx,cy]=world(spot.la,spot.lo,z),x0=cx-W/2,y0=cy-H/2;let out="";
    for(let x=Math.floor(x0/256);x*256<x0+W;x++)for(let y=Math.floor(y0/256);y*256<y0+H;y++)out+=`<img alt="" draggable="false" src="${url(z,x,y)}" style="left:${Math.round(x*256-x0)}px;top:${Math.round(y*256-y0)}px">`;
    return out;
  }
  // one moment, drawn once onto its own canvas
  function draw(i){
    const cv=views()[i],s=shots[i];if(!cv||!s)return Promise.resolve();if(cv.ready)return cv.ready;
    const m=el.querySelector(".rm"),W=cv.width=m.clientWidth,H=cv.height=m.clientHeight,[cx,cy]=world(spot.la,spot.lo,z),x0=Math.round(cx-W/2),y0=Math.round(cy-H/2),ctx=cv.getContext("2d",{willReadFrequently:true}),jobs=[],k=z;let missed=0;
    for(let x=Math.floor(x0/256);x*256<x0+W;x++)for(let y=Math.floor(y0/256);y*256<y0+H;y++)jobs.push(new Promise(done=>{const im=new Image();im.crossOrigin="anonymous";im.onerror=()=>{missed++;done()};im.onload=()=>{ctx.drawImage(im,x*256-x0,y*256-y0);done()};im.src=tile(s.name,k,x,y)}));
    return cv.ready=Promise.all(jobs).then(()=>{s.lost=missed===jobs.length;const d=ctx.getImageData(0,0,W,H),p=d.data;for(let i=0;i<p.length;i+=4){if(!p[i+3])continue;const c=PAINT.get(p[i]<<16|p[i+1]<<8|p[i+2]);if(c){p[i]=c[0];p[i+1]=c[1];p[i+2]=c[2];p[i+3]=c[3]}else p[i+3]=0}ctx.putImageData(d,0,0)});
  }
  const say=(t,o)=>new Date(t).toLocaleString("en-US",{timeZone:spot.tz,...o});
  function label(s){if(!s.when)return s.age?`${s.age} min ago`:"Latest";const day=say(s.when,{weekday:"short"}),time=say(s.when,s.soon?{hour:"numeric"}:{hour:"numeric",minute:"2-digit"});return day===say(Date.now(),{weekday:"short"})?time:`${day} ${time}`}
  function show(i){
    at=Math.max(0,Math.min(shots.length-1,i));const s=shots[at],r=el.querySelector("input"),b=el.querySelector(".rt");
    views().forEach((f,k)=>f.classList.toggle("on",k===at));b.classList.toggle("soon",!!s.soon);b.innerHTML=`<small>${s.lost?"Not available":s.soon?"Forecast":"Radar"}</small>${label(s)}`;
    const w=el.querySelector(".rw"),kind=s.when||!s.age?spot.falls(s.when||Date.now()):"";w.hidden=!kind;w.lastElementChild.textContent=kind;
    r.max=shots.length-1;r.value=at;r.setAttribute("aria-valuetext",`${s.soon?"Forecast":"Radar"}, ${label(s)}`);
  }
  // a few moments at a time, so the free service isn't flooded. Fetched only once somebody plays or slides
  let filling=null;
  function fill(first=0){if(filling)return;const mine=drawn,q=shots.map((_,i)=>(i+first)%shots.length);filling=Promise.all([0,1,2,3].map(async()=>{while(q.length&&mine===drawn)await draw(q.shift())})).then(()=>{if(mine===drawn)show(at)})}
  function stop(){on=false;clearTimeout(timer);const b=el&&el.querySelector(".play");if(b){b.innerHTML=PLAY;b.setAttribute("aria-label","Play")}}
  function play(){
    const mine=++run,b=el.querySelector(".play");on=true;b.innerHTML=STOP;b.setAttribute("aria-label","Pause");const first=at===shots.length-1?0:at;fill(first);if(first!==at)show(0);
    const step=async()=>{if(!on||mine!==run)return;const n=(at+1)%shots.length;await Promise.race([draw(n),new Promise(r=>setTimeout(r,5000))]);if(!on||mine!==run)return;show(n);timer=setTimeout(step,n===shots.length-1?1800:shots[n].age===0?1000:still.matches?900:380)};timer=setTimeout(step,300);
  }
  // where the past ends on the slider
  function mark(){const k=5/(shots.length-1)*100,a=el.querySelector(".ra");el.querySelector("input").style.setProperty("--now",k+"%");a.innerHTML=shots.length>6?`<span style="left:calc(13px + (100% - 26px)*${k/100})">Now</span><span class="end">${label(shots[shots.length-1])}</span>`:'<span class="end">Now</span>'}
  async function paint(){
    if(!el||!spot)return;const m=el.querySelector(".rm"),W=m.clientWidth,H=m.clientHeight;if(!W)return;
    stop();run++;filling=null;const keep=shots.length&&Date.now()-drawn<3e5?shots.map(s=>({...s,lost:false})):null;if(!keep)drawn=Date.now();else drawn+=1;const who=spot,mine=drawn;shots=keep||past();
    const pins=spot.others.map(o=>{const a=world(spot.la,spot.lo,z),b=world(o.la,o.lo,z);return[b[0]-a[0]+W/2,b[1]-a[1]+H/2,o.name]}).filter(p=>p[0]>20&&p[0]<W-20&&p[1]>20&&p[1]<H-20);
    m.innerHTML=`<div class="rb">${tiles((k,x,y)=>`https://basemap.nationalmap.gov/arcgis/rest/services/USGSShadedReliefOnly/MapServer/tile/${k}/${y}/${x}`,W,H)}</div><div class="rl">${shots.map(()=>'<canvas class="rf"></canvas>').join("")}</div><div class="rs">${tiles((k,x,y)=>`${IEM}c/tile.py/1.0.0/usstates/${k}/${x}/${y}.png`,W,H)}</div>
      ${pins.map(p=>`<i class="rp" style="left:${p[0]}px;top:${p[1]}px" title="${p[2]}"></i>`).join("")}<b class="rh" style="left:50%;top:50%"><span>${spot.name}</span></b><output class="rt"></output><div class="zm"><button type="button" data-z="1" aria-label="Closer">+</button><button type="button" data-z="-1" aria-label="Farther">−</button></div>`;
    if(keep){draw(at);show(at);mark();return}
    at=5;draw(5);show(5);mark();
    const [now,more]=await Promise.all([json("USCOMP/n0q_0.json").then(j=>Date.parse(j.meta.valid)).catch(()=>null),forecast()]);if(who!==spot||mine!==drawn&&Math.abs(mine-drawn)>1e3)return;
    if(now)shots.forEach(s=>{if(s.age!=null)s.when=now-s.age*6e4});
    if(shots.length===6){shots.push(...more);el.querySelector(".rl").insertAdjacentHTML("beforeend",more.map(()=>'<canvas class="rf"></canvas>').join(""))}
    show(at);mark();
  }
  function set(box,where){
    if(eye)eye.disconnect();if(el)stop();run++;el=box;spot=where;z=7;drawn=0;shots=[];filling=null;
    box.innerHTML=`<div class="rm" role="img" aria-label="Radar around ${where.name}"></div><div class="rc"><button type="button" class="play" aria-label="Play">${PLAY}</button><div><input type="range" min="0" max="5" step="1" value="5" aria-label="Radar time"><div class="ra"></div></div></div><div class="rk"><b>How hard it's falling</b><ul><li><i></i>None</li><li><i></i>Light</li><li><i></i>Steady</li><li><i></i>Heavy</li></ul><div class="rw" hidden><b>Snow or rain at ${where.name}</b><span></span></div></div><p class="rn">Mountains can hide snow from radar.<br>Radar: <a href="https://mesonet.agron.iastate.edu/">Iowa State University</a> · Forecast: <a href="https://rapidrefresh.noaa.gov/hrrr/">NOAA HRRR</a> · Map: <a href="https://www.usgs.gov/programs/national-geospatial-program/national-map">USGS</a></p>`;
    box.onclick=e=>{const b=e.target.closest("[data-z]");if(b){const n=Math.max(5,Math.min(8,z+ +b.dataset.z));if(n!==z){z=n;paint()}}else if(e.target.closest(".play")&&shots.length)on?stop():play()};
    box.querySelector("input").oninput=e=>{stop();run++;const i=+e.target.value;show(i);draw(i).then(()=>{if(at===i)show(i);fill(i)})};
    // nothing is fetched until the radar scrolls into view, and it refreshes when it is looked at again after five minutes
    eye=new IntersectionObserver(x=>{if(x[x.length-1].isIntersecting){if(Date.now()-drawn>3e5)paint()}else stop()},{rootMargin:"150px"});eye.observe(box);
  }
  return{set,get shots(){return shots}};
})();
