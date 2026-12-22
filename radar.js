// Radar on the Snow tab: the past hour around the mountain on screen. Plain images, no libraries, no account.
// Radar and state lines: Iowa Environmental Mesonet (public domain). Hills: USGS (public domain). US only.
window.Radar=(()=>{
  const IEM="https://mesonet.agron.iastate.edu/",AGES=[50,40,30,20,10,0],still=matchMedia("(prefers-reduced-motion: reduce)");
  let el=null,spot=null,z=7,at=5,on=false,timer=0,eye=null,stamp=0,drawn=0,run=0;
  const PLAY='<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><path d="M8 5.500v13l11-6.500z" fill="currentColor"/></svg>',STOP='<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><rect x="6.500" y="5.500" width="4" height="13" rx="1.200" fill="currentColor"/><rect x="13.500" y="5.500" width="4" height="13" rx="1.200" fill="currentColor"/></svg>';
  // the source's own color for each half step of strength from 7 dBZ up, repainted in the app's colors: pale blue, white, then pink when it's heavy. Anything weaker is speckle and left out
  const FROM="4f67a24b64a14761a0435e9f415b9e4361a24568a6486faa4a76ae4d7db24f84b6518bbb5699c3599fc75ba6cb5eadcf60b4d462bbd865c2dc67c9e06ad0e46fd6e868d6d759d6b352d6a24bd69043d67e3cd66d35d65b11d51811d11710cd1710c81610c4160fbc150fb7140eb3140eaf130eab130da6120da2120d9e110c99110c95100c91100b880f0b840e0a800e0a7c0d0a770d09730c096f0c096b0b08660b08620a095e09327308467d085b88076f9207849d0698a806adb205c1bd05d6c704ead204ffe200ffd800ffd300ffce00ffc900ffc400ffc000ffbb00ffb600ffb100ffac00ffa700ffa200ff9900ff9400ff8f00ff8a00ff8500ff8000ff0000f80000f10000ea0000e30000d50000cd0000c60000bf0000b80000b10000aa0000a300009b00009400008d00007f0000780000710000fffffffff5ffffeaffffdfffffd4ffffc9ffffbeffffb3ffff9dffff92ffff75fffc6bfdf960faf656f7f34bf4f040f1ed36efea2bece720e9e10be3b200ffac00fca400f7",RAMP=[[7,110,170,240,95],[16,147,208,255,190],[26,255,255,255,235],[36,255,176,208,240],[46,232,70,130,245],[60,160,20,90,250]],PAINT=new Map();
  for(let i=0;i<FROM.length/6;i++){const v=7+i/2,k=Math.max(1,RAMP.findIndex(p=>p[0]>=v)),b=RAMP[v>60?5:k],a=RAMP[v>60?5:k-1],f=b===a?0:(v-a[0])/(b[0]-a[0]),key=parseInt(FROM.substr(i*6,6),16);if(!PAINT.has(key))PAINT.set(key,[1,2,3,4].map(n=>Math.round(a[n]+(b[n]-a[n])*f)))}
  // one moment of radar, drawn once onto its own canvas
  function draw(cv,age){
    if(cv.ready)return cv.ready;const W=cv.width=cv.clientWidth,H=cv.height=cv.clientHeight,url=layer(age),[cx,cy]=world(spot.la,spot.lo,z),x0=Math.round(cx-W/2),y0=Math.round(cy-H/2),ctx=cv.getContext("2d",{willReadFrequently:true}),jobs=[],k=z;
    for(let x=Math.floor(x0/256);x*256<x0+W;x++)for(let y=Math.floor(y0/256);y*256<y0+H;y++)jobs.push(new Promise(done=>{const im=new Image();im.crossOrigin="anonymous";im.onerror=()=>done();im.onload=()=>{ctx.drawImage(im,x*256-x0,y*256-y0);done()};im.src=url(k,x,y)}));
    return cv.ready=Promise.all(jobs).then(()=>{const d=ctx.getImageData(0,0,W,H),p=d.data;for(let i=0;i<p.length;i+=4){if(!p[i+3])continue;const c=PAINT.get(p[i]<<16|p[i+1]<<8|p[i+2]);if(c){p[i]=c[0];p[i+1]=c[1];p[i+2]=c[2];p[i+3]=c[3]}else p[i+3]=0}ctx.putImageData(d,0,0)});
  }
  const world=(la,lo,k)=>{const n=256*2**k,s=Math.sin(la*Math.PI/180);return[(lo+180)/360*n,(.5-Math.log((1+s)/(1-s))/(4*Math.PI))*n]};
  const frames=()=>[...el.querySelectorAll(".rf")];
  // the tiles that cover the picture, for one layer
  function tiles(url,W,H){
    const [cx,cy]=world(spot.la,spot.lo,z),x0=cx-W/2,y0=cy-H/2;let out="";
    for(let x=Math.floor(x0/256);x*256<x0+W;x++)for(let y=Math.floor(y0/256);y*256<y0+H;y++)out+=`<img alt="" draggable="false" src="${url(z,x,y)}" style="left:${Math.round(x*256-x0)}px;top:${Math.round(y*256-y0)}px">`;
    return out;
  }
  const layer=age=>(k,x,y)=>`${IEM}cache/tile.py/1.0.0/nexrad-n0q-900913${age?`-m${age}m`:""}/${k}/${x}/${y}.png?t=${Math.floor(drawn/3e5)}`;
  function clockText(age){return stamp?new Date(stamp-age*6e4).toLocaleTimeString("en-US",{timeZone:spot.tz,hour:"numeric",minute:"2-digit"}):age?`${age} min ago`:"Latest"}
  function show(i){at=i;frames().forEach((f,k)=>f.classList.toggle("on",k===i));el.querySelector("output").textContent=clockText(AGES[i]);const r=el.querySelector("input");r.value=i;r.setAttribute("aria-valuetext",clockText(AGES[i]))}
  // the older pictures are only fetched once somebody plays or slides
  const fill=()=>Promise.race([Promise.all(frames().map((f,i)=>draw(f,AGES[i]))),new Promise(r=>setTimeout(r,6000))]);
  function stop(){on=false;clearTimeout(timer);const b=el&&el.querySelector(".play");if(b){b.innerHTML=PLAY;b.setAttribute("aria-label","Play the past hour")}}
  async function play(){
    const mine=++run;on=true;const b=el.querySelector(".play");b.innerHTML=STOP;b.setAttribute("aria-label","Pause");await fill();
    const step=()=>{if(!on||mine!==run)return;show((at+1)%AGES.length);timer=setTimeout(step,at===AGES.length-1?1500:still.matches?900:450)};if(on&&mine===run)step();
  }
  async function paint(){
    if(!el||!spot)return;const m=el.querySelector(".rm"),W=m.clientWidth,H=m.clientHeight;if(!W)return;
    stop();drawn=Date.now();const who=spot;
    const pins=spot.others.map(o=>{const a=world(spot.la,spot.lo,z),b=world(o.la,o.lo,z);return[b[0]-a[0]+W/2,b[1]-a[1]+H/2,o.name]}).filter(p=>p[0]>20&&p[0]<W-20&&p[1]>20&&p[1]<H-20);
    m.innerHTML=`<div class="rb">${tiles((k,x,y)=>`https://basemap.nationalmap.gov/arcgis/rest/services/USGSShadedReliefOnly/MapServer/tile/${k}/${y}/${x}`,W,H)}</div>${AGES.map(()=>'<canvas class="rf"></canvas>').join("")}<div class="rs">${tiles((k,x,y)=>`${IEM}c/tile.py/1.0.0/usstates/${k}/${x}/${y}.png`,W,H)}</div>
      ${pins.map(p=>`<i class="rp" style="left:${p[0]}px;top:${p[1]}px" title="${p[2]}"></i>`).join("")}<b class="rh" style="left:50%;top:50%"><span>${spot.name}</span></b><div class="zm"><button type="button" data-z="1" aria-label="Closer">+</button><button type="button" data-z="-1" aria-label="Farther">−</button></div>`;
    draw(frames()[5],0);show(5);
    try{const j=await (await fetch(IEM+"data/gis/images/4326/USCOMP/n0q_0.json?t="+Math.floor(drawn/6e4))).json();if(who===spot){stamp=Date.parse(j.meta.valid);show(at)}}catch(e){}
  }
  function set(box,where){
    if(eye)eye.disconnect();if(el)stop();run++;el=box;spot=where;z=7;stamp=0;drawn=0;box.hidden=!where;if(!where){box.innerHTML="";return}
    box.innerHTML=`<div class="rm" role="img" aria-label="Radar around ${where.name}"></div><div class="rc"><button type="button" class="play" aria-label="Play the past hour">${PLAY}</button><input type="range" min="0" max="5" step="1" value="5" aria-label="Radar time"><output></output></div><div class="rk"><span>Light</span><i></i><span>Heavy</span></div><p class="rn">Mountains can hide snow from radar.<br>Radar: <a href="https://mesonet.agron.iastate.edu/">Iowa State University</a> · Map: <a href="https://www.usgs.gov/programs/national-geospatial-program/national-map">USGS</a></p>`;
    box.onclick=e=>{const b=e.target.closest("[data-z]");if(b){const n=Math.max(5,Math.min(8,z+ +b.dataset.z));if(n!==z){z=n;paint()}}else if(e.target.closest(".play"))on?stop():play()};
    box.querySelector("input").oninput=e=>{stop();fill();show(+e.target.value)};
    // nothing is fetched until the radar scrolls into view, and it refreshes when it is looked at again after five minutes
    eye=new IntersectionObserver(x=>{if(x[x.length-1].isIntersecting){if(Date.now()-drawn>3e5)paint()}else stop()},{rootMargin:"150px"});eye.observe(box);
  }
  return{set};
})();
