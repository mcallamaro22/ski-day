// The picture on the Plan tab: one peak per stop. Gold = sun, blue = shade when you get there, same cut-offs as the cards.
// Tapping a stop slides the sun to that time and draws the ski track down its peak. Peak heights compare the three stops.
window.Plan=(()=>{
  const X=[62,180,298],BASE=168,NS="http://www.w3.org/2000/svg",still=matchMedia("(prefers-reduced-motion: reduce)");
  const FACE={strong:["#ffd873","#efb03a"],weak:["#fdebb5","#ecd189"],none:["#5878ba","#3a5592"]};
  let box,legs=[],tops=[],key="",pick=0,at=null,raf=0,card=null;
  const light=l=>sun(l.day,l.h,l.a.z[1],l.a.z[3])*(1-.75*l.a.w.hours[l.h-9].c),kind=s=>s>.45?"strong":s>.15?"weak":"none";
  // 9 am on the left, 4 pm on the right, highest around midday
  const sunAt=h=>{const t=(h-9)/7;return[34+t*292,50-Math.sin(Math.PI*(.12+t*.76))*30]};
  const track=i=>{const x=X[i],y=tops[i]+6,h=BASE-y-8;let d=`M${x} ${y}`;for(let k=1;k<=5;k++){const s=k%2?1:-1,w=3+k*2.4;d+=` Q${x+s*w*1.7} ${y+h*(k-.5)/5} ${x+(k===5?0:s*2)} ${y+h*k/5}`}return d};
  function art(day){
    const w=legs[0].a.w,c=w.hours.reduce((a,o)=>a+o.c,0)/w.hours.length,p=MTS[MT].days[day],snow=p&&p.S24>=1,dull=c>.65||snow;
    const e=legs.map(l=>l.a.z[2]),hi=Math.max(...e),lo=Math.min(...e);tops=e.map(v=>66+(hi-v)/Math.max(400,hi-lo)*30);
    const arc=Array.from({length:29},(_,i)=>sunAt(9+i/4).map(v=>v.toFixed(1)).join(" ")).join(" L");
    const trees=[8,20,118,128,240,250,344,353].map((x,i)=>`<path d="M${x} ${150+i%3*3}l6 16h-12z"/>`).join("");
    const clouds=Array.from({length:Math.round(c*4)},(_,i)=>`<g transform="translate(${40+i*88} ${28+i%2*16})" opacity=".55"><circle r="9"/><circle cx="12" cy="-4" r="12"/><circle cx="26" cy="1" r="9"/></g>`).join("");
    const flakes=snow?Array.from({length:16},(_,i)=>`<circle class="fl" cx="${(i*61)%360}" cy="-6" r="${1.3+i%3*.6}" style="animation-delay:-${(i*.83%6).toFixed(2)}s;animation-duration:${5+i%4}s"/>`).join(""):"";
    return `<svg viewBox="0 0 360 180" aria-hidden="true"><defs><linearGradient id="psky" x2="0" y2="1"><stop stop-color="${dull?"#3c5876":"#1f6fb2"}"/><stop offset="1" stop-color="${dull?"#a3b9cb":"#b6e0f2"}"/></linearGradient></defs>
      <rect width="360" height="180" fill="url(#psky)"/><path d="M0 128L40 96 92 132 122 92 176 130 238 88 290 126 330 98 360 120V180H0Z" fill="#fff" opacity=".2"/>
      <path d="M${arc}" fill="none" stroke="#fff" stroke-opacity=".45" stroke-width="1.5" stroke-dasharray="3 4"/><g class="psun"><circle r="20" fill="#ffd257" opacity=".25"/><circle r="11" fill="#ffd257"/></g><g fill="#fff">${clouds}</g>
      ${legs.map((l,i)=>{const [a,b]=FACE[kind(light(l))],x=X[i],y=tops[i];return `<g class="pk" data-p="${i}"><path d="M${x} ${y}L${x-62} ${BASE+4}H${x+8}L${x-6} ${y+44}Z" fill="${a}"/><path d="M${x} ${y}L${x-6} ${y+44} ${x+8} ${BASE+4}H${x+62}Z" fill="${b}"/><path class="trk" pathLength="1" d="${track(i)}"/><path class="ring" d="M${x-62} ${BASE+4}L${x} ${y} ${x+62} ${BASE+4}"/><g class="flag"><path d="M${x} ${y}v-20" stroke="#17324a" stroke-width="2"/><path d="M${x+1} ${y-20}l14 5-14 5z" fill="#d81b52"/></g></g>`}).join("")}
      <path d="M0 166Q90 160 180 166T360 164V180H0Z" fill="#eef5fa"/><g fill="#2f6153">${trees}</g><g fill="#fff">${flakes}</g></svg>`;
  }
  function place(h){const g=box.querySelector(".psun"),[x,y]=sunAt(h);g.setAttribute("transform",`translate(${x} ${y})`)}
  function slide(to){
    cancelAnimationFrame(raf);if(at===null||still.matches){at=to;place(at);return}
    const from=at,t0=performance.now();(function f(now){const t=Math.min(1,Math.max(0,(now-t0)/700)),e=t*t*(3-2*t);at=from+(to-from)*e;place(at);if(t<1)raf=requestAnimationFrame(f)})(t0);
  }
  function choose(i){
    pick=i;box.querySelectorAll("[data-p]").forEach(e=>{const on=+e.dataset.p===i;e.classList.toggle("on",on);if(e.tagName==="BUTTON")e.setAttribute("aria-pressed",on)});
    box.querySelector(".stop").innerHTML=card(legs[i]);slide(legs[i].h+1);
  }
  return{
    // stays on the stop you tapped until the day or mountain changes
    set(el,list,day,start,makeCard){
      box=el;legs=list.map(l=>({...l,day}));card=makeCard;const k=MT+day;if(k!==key){key=k;pick=start;at=null}
      box.innerHTML=`<div class="day">${art(day)}<div class="legs">${legs.map((l,i)=>{const n=l.a.sf.at(l.h).n;return `<button type="button" data-p="${i}"><small>${l.h%12||12}–${(l.h+2)%12||12}</small><strong>${title(l.a.z)}</strong><em>${dirName(l.a.z[1])[0].toUpperCase()+dirName(l.a.z[1]).slice(1)}</em><span class="${pill(n)}">${SHORT[n]}</span></button>`}).join("")}</div></div><div class="stop"></div>`;
      box.querySelector(".day").onclick=e=>{const b=e.target.closest("[data-p]");if(b)choose(+b.dataset.p)};choose(pick);
    },
    get legs(){return legs},get pick(){return pick},light,kind
  };
})();
