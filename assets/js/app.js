/* Dashboard rendering: stats, analytics chart, waveform, persisted data */

const BASE = { total: 1248, resolved: 1016, booked: 328, avgSec: 222,
  week: [180, 290, 310, 470, 330, 390, 520],
  intents: { pricing: 42, demo: 28, support: 16, general: 14 } };

function loadState(){
  try { return JSON.parse(localStorage.getItem("voiceAgentState")) || {calls:[], intents:{...BASE.intents}}; }
  catch(e){ return {calls:[], intents:{...BASE.intents}}; }
}
function saveState(s){ localStorage.setItem("voiceAgentState", JSON.stringify(s)); }
let state = loadState();

const fmt = n => n.toLocaleString("en-US");
const fmtTime = s => String(Math.floor(s/60)).padStart(2,"0") + ":" + String(s%60).padStart(2,"0");

function renderStats(){
  const calls = state.calls;
  const total = BASE.total + calls.length;
  const resolved = BASE.resolved + calls.filter(c => c.resolved).length;
  const booked = BASE.booked + calls.filter(c => c.booked).length;
  const totalSec = BASE.avgSec * BASE.total + calls.reduce((a,c)=>a+c.duration,0);
  const avg = Math.round(totalSec / total);

  animateNum("statTotal", total);
  animateNum("statResolved", resolved);
  animateNum("statBooked", booked);
  document.getElementById("statAvg").textContent = fmtTime(avg);
}

function animateNum(id, target){
  const el = document.getElementById(id);
  const start = parseInt(el.textContent.replace(/,/g,"")) || 0;
  const t0 = performance.now(), dur = 700;
  (function step(t){
    const p = Math.min((t - t0)/dur, 1);
    el.textContent = fmt(Math.round(start + (target-start)*p));
    if(p < 1) requestAnimationFrame(step);
  })(t0);
}

function renderIntents(){
  const counts = {...state.intents};
  const sum = Object.values(counts).reduce((a,b)=>a+b,0) || 1;
  const map = { pricing:["barPricing","pctPricing"], demo:["barDemo","pctDemo"],
                support:["barSupport","pctSupport"], general:["barGeneral","pctGeneral"] };
  for(const k in map){
    const pct = Math.round(counts[k]/sum*100);
    document.getElementById(map[k][0]).style.width = pct + "%";
    document.getElementById(map[k][1]).textContent = pct + "%";
  }
}

function drawChart(){
  const c = document.getElementById("analyticsChart"), ctx = c.getContext("2d");
  const W = c.width, H = c.height, pad = 24;
  const extra = state.calls.reduce((a,cl)=>{ a[cl.day] = (a[cl.day]||0)+1; return a; },{});
  const data = BASE.week.map((v,i)=> v + (extra[i]||0)*40);
  const max = Math.max(...data)*1.15;

  ctx.clearRect(0,0,W,H);
  ctx.strokeStyle = "#eeedfb"; ctx.fillStyle = "#8a86a8"; ctx.font = "11px Segoe UI";
  for(let i=0;i<=3;i++){
    const y = pad + (H-2*pad)*(1 - i/3);
    ctx.beginPath(); ctx.moveTo(pad,y); ctx.lineTo(W-pad,y); ctx.stroke();
    ctx.fillText(Math.round(max*i/3), 2, y+4);
  }
  const px = i => pad + (W-2*pad)*(i/(data.length-1));
  const py = v => pad + (H-2*pad)*(1 - v/max);

  // area fill
  const grad = ctx.createLinearGradient(0,0,0,H);
  grad.addColorStop(0,"rgba(91,75,255,.35)"); grad.addColorStop(1,"rgba(91,75,255,0)");
  ctx.beginPath(); ctx.moveTo(px(0), py(data[0]));
  data.forEach((v,i)=> ctx.lineTo(px(i), py(v)));
  ctx.lineTo(px(data.length-1), H-pad); ctx.lineTo(px(0), H-pad); ctx.closePath();
  ctx.fillStyle = grad; ctx.fill();

  // line + dots
  ctx.beginPath();
  data.forEach((v,i)=> i===0 ? ctx.moveTo(px(i),py(v)) : ctx.lineTo(px(i),py(v)));
  ctx.strokeStyle = "#3b2fe0"; ctx.lineWidth = 2.5; ctx.stroke();
  data.forEach((v,i)=>{ ctx.beginPath(); ctx.arc(px(i),py(v),4,0,7); ctx.fillStyle="#3b2fe0"; ctx.fill(); });
}

/* ---------- waveform (live) ---------- */
let waveRAF = null;
function startWave(){
  const c = document.getElementById("waveCanvas"), ctx = c.getContext("2d");
  cancelAnimationFrame(waveRAF);
  (function draw(){
    const W=c.width, H=c.height;
    ctx.clearRect(0,0,W,H);
    const bars = 42, bw = W/bars;
    for(let i=0;i<bars;i++){
      const amp = (Math.sin(Date.now()/180 + i*.55)*.5+.5) * (H*.85) * (0.35 + Math.random()*.65);
      ctx.fillStyle = "#3b2fe0";
      ctx.fillRect(i*bw+2, (H-amp)/2, bw-4, amp);
    }
    waveRAF = requestAnimationFrame(draw);
  })();
}
function stopWave(){
  cancelAnimationFrame(waveRAF);
  const c = document.getElementById("waveCanvas"), ctx = c.getContext("2d");
  ctx.clearRect(0,0,c.width,c.height);
}

window.Dashboard = { state, saveState, renderStats, renderIntents, drawChart, startWave, stopWave, fmtTime, BASE };
renderStats(); renderIntents(); drawChart();
