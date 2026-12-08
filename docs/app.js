const COLORS=["#8bd17c","#f2b84b","#6cb6ff","#e07a9a","#b39cf0","#5fd3c6","#ff8a5c","#c9d36b"];
const MIN_N=30;
const pct=(x,d=1)=>x==null?"–":(100*x).toFixed(d)+"%";
const usd=x=>x==null?"–":"$"+Math.round(x).toLocaleString("en-US");
let REP=null;

async function load(){
  const q=new URLSearchParams(location.search);
  const file=q.get("data")||"data/latest.json";
  let r=await fetch(file).catch(()=>null);
  if(!r||!r.ok) r=await fetch("data/sample.json");
  REP=await r.json();
  const t=new Date(REP.generated_at);
  document.getElementById("meta").textContent=`Snapshot ${t.toUTCString().replace("GMT","UTC")} · ${REP.tokens_sampled.toLocaleString()} tokens sampled across ${REP.launchpads.length} launchpads`+(REP.mode==="mock"?" · offline sample":"");
  document.getElementById("note").textContent=REP.note||"";
  document.getElementById("measure").onchange=draw;
  draw(); grid(); mints(); coverage();
  fetch("data/tracking.json").then(r=>r.ok?r.json():null).then(tracking).catch(()=>{});
}

function series(){
  const s=REP.launchpads.map((lp,i)=>({...lp,color:COLORS[i%COLORS.length],w:2,cells:REP.ages.map(a=>REP.cells[lp.id]?.[a])}));
  s.push({id:"all",label:"All launchpads",color:"#ffffff",w:3.5,cells:REP.ages.map(a=>REP.all[a])});
  return s;
}

function draw(){
  const m=document.getElementById("measure").value;
  const W=960,H=380,L=56,R=20,T=16,B=40;
  const xs=REP.ages, xmax=Math.max(...xs), xmin=Math.min(...xs);
  const ok=c=>c&&c.n>=MIN_N&&!c.survivor_biased;
  const S=series().filter(s=>s.cells.some(c=>ok(c)&&c[m].p!=null));
  let ymax=0; S.forEach(s=>s.cells.forEach(c=>{if(ok(c)&&c[m].hi!=null) ymax=Math.max(ymax,c[m].hi)}));
  ymax=Math.max(0.05,Math.ceil(ymax*20)/20);
  const X=a=>L+(a-xmin)/(xmax-xmin||1)*(W-L-R), Y=p=>T+(1-p/ymax)*(H-T-B);
  let g=`<svg viewBox="0 0 ${W} ${H}" xmlns="http://www.w3.org/2000/svg" font-size="12" fill="#97a0af">`;
  for(let k=0;k<=5;k++){const p=ymax*k/5;g+=`<line x1="${L}" x2="${W-R}" y1="${Y(p)}" y2="${Y(p)}" stroke="#2a2f3a"/><text x="${L-8}" y="${Y(p)+4}" text-anchor="end">${pct(p,0)}</text>`}
  xs.forEach(a=>g+=`<text x="${X(a)}" y="${H-14}" text-anchor="middle">day ${a}</text>`);
  S.forEach((s,i)=>{
    const off=(i-(S.length-1)/2)*5;
    const pts=s.cells.map((c,j)=>ok(c)&&c[m].p!=null?[X(xs[j])+off,Y(c[m].p),c]:null).filter(Boolean);
    g+=`<polyline fill="none" stroke="${s.color}" stroke-width="${s.w}" points="${pts.map(p=>p[0]+","+p[1]).join(" ")}"/>`;
    pts.forEach(([x,y,c])=>{g+=`<line x1="${x}" x2="${x}" y1="${Y(c[m].lo)}" y2="${Y(c[m].hi)}" stroke="${s.color}" stroke-opacity=".45" stroke-width="2"/><circle cx="${x}" cy="${y}" r="4" fill="${s.color}"><title>${s.label}: ${pct(c[m].p)} of ${c[m].n} (95% range ${pct(c[m].lo)}–${pct(c[m].hi)})</title></circle>`});
  });
  g+="</svg>";
  const leg=S.map(s=>`<span><i style="background:${s.color}"></i>${s.label}</span>`).join("");
  document.getElementById("chart").innerHTML=g+`<div class="legend">${leg||"Not enough data for this measure."}</div>`;
}

function cell(c,k){
  if(!c||!c.n) return `<td class="thin">–</td>`;
  const v=c[k]; const cls=(c.n<MIN_N||c.survivor_biased)?' class="thin"':"";
  const tip=c.survivor_biased?"Likely survivors only (dead pools delisted); left out of comparisons. ":"";
  return `<td${cls} title="${tip}95% range ${pct(v.lo)}–${pct(v.hi)}">${pct(v.p)}${c.survivor_biased?"*":""} <small>[${v.n}]</small></td>`;
}

function grid(){
  const meas=[["traded","Still trading"],["liquid","Liquidity ≥ $10k"],["graduated","Graduated"]];
  let h=`<tr><th>Launchpad</th><th>Measure</th>${REP.ages.map(a=>`<th>day ${a}</th>`).join("")}</tr>`;
  const rows=[...REP.launchpads.map(l=>[l.label,REP.cells[l.id]]),["All launchpads",REP.all]];
  rows.forEach(([label,by])=>meas.forEach(([k,name],i)=>{
    h+=`<tr><td>${i?"":"<b>"+label+"</b>"}</td><td>${name}</td>${REP.ages.map(a=>cell(by?.[a],k)).join("")}</tr>`;
  }));
  document.getElementById("grid").innerHTML=h;
}

function mints(){
  const keys=[["mint_authority_revoked","Mint authority revoked"],["freeze_authority_revoked","Freeze authority revoked"],["token_2022","Token-2022 program"]];
  let h=`<tr><th>Launchpad</th><th>Mints read</th>${keys.map(k=>`<th>${k[1]}</th>`).join("")}<th>Median liquidity, day 1</th><th>Median minutes to graduate</th></tr>`;
  REP.launchpads.forEach(l=>{
    const cs=Object.values(REP.cells[l.id]||{}); const n=cs.reduce((s,c)=>s+(c.mint_checked||0),0);
    const avg=k=>{let w=0,s=0;cs.forEach(c=>{if(c[k]!=null){s+=c[k]*c.mint_checked;w+=c.mint_checked}});return w?s/w:null};
    const d1=(REP.cells[l.id]||{})[REP.ages[0]];
    h+=`<tr><td>${l.label}</td><td>${n}</td>${keys.map(k=>`<td>${pct(avg(k[0]))}</td>`).join("")}<td>${usd(d1?.median_reserve_usd)}</td><td>${(()=>{const v=cs.map(c=>c.median_grad_minutes).filter(x=>x!=null).sort((a,b)=>a-b);return v.length?Math.round(v[Math.floor(v.length/2)]).toLocaleString():"–"})()}</td></tr>`;
  });
  document.getElementById("mints").innerHTML=h;
}

function coverage(){
  let h=`<tr><th>Data coverage: one-hour slices that hit the 20-pool page limit</th>${REP.ages.map(a=>`<th>day ${a}</th>`).join("")}</tr>`;
  REP.launchpads.forEach(l=>{h+=`<tr><td>${l.label}</td>${REP.ages.map(a=>{const c=REP.completeness[l.id]?.[a];return `<td>${c?c.full_slices+"/"+c.slices:"–"}</td>`}).join("")}</tr>`});
  document.getElementById("coverage").innerHTML=h;
}

function tracking(hist){
  if(!hist||!hist.length) return;
  document.getElementById("trackCard").hidden=false;
  let h=`<tr><th>Checked</th><th>Launchpad</th><th>Cohort age at snapshot</th><th>Age now (median days)</th><th>Still trading</th><th>Liquidity ≥ $10k</th></tr>`;
  hist.slice(-6).forEach(r=>Object.entries(r.cells).forEach(([dex,by])=>Object.entries(by).forEach(([a,c])=>{
    const lab=(REP.launchpads.find(l=>l.id===dex)||{label:dex}).label;
    h+=`<tr><td>${r.checked_at.slice(0,10)}</td><td>${lab}</td><td>day ${a}</td><td>${c.median_age_now_days}</td>${cell(c,"traded")}${cell(c,"liquid")}</tr>`;
  })));
  document.getElementById("track").innerHTML=h;
}
load();
