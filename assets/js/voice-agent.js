/* Voice Agent brain: speech recognition, intent detection, actions, summary */

const INTENTS = {
  pricing: { keys:["price","pricing","cost","how much","fee","plan","subscription","expensive","cheap","quote"],
    reply:"Great question! Our plans start at $29 per month, and the Pro plan with full automation is $99 per month. Would you like me to email you the full pricing sheet?",
    actions:["Information Provided"], summary:"inquired about pricing" },
  demo: { keys:["demo","book","appointment","schedule","meeting","call back","callback","reserve","sign up"],
    reply:"I'd be happy to book a demo for you. I have tomorrow at 10 AM or 2 PM available. Which time works best?",
    actions:["Demo Booked","Confirmation Sent"], summary:"requested a demo and booked a meeting for tomorrow", booked:true },
  support: { keys:["help","support","issue","problem","not working","error","broken","bug","stuck","refund","cancel"],
    reply:"I'm sorry you're facing this. I've logged a support ticket with priority and our team will reach out within 2 hours. Anything else I can help with?",
    actions:["Support Ticket Created","Confirmation Sent"], summary:"reported an issue and requested support" },
  general: { keys:[],
    reply:"Thanks for reaching out! I can help with pricing, booking a demo, or support. What would you like to do?",
    actions:["Information Provided"], summary:"asked a general question" }
};

let recognition = null, callStart = null, timerInt = null, inCall = false;
let callIntents = new Set(), callActions = new Set(), customerLines = [];

const $ = id => document.getElementById(id);

function setStatus(active){
  const el = $("agentStatus");
  el.className = "agent-status " + (active ? "active" : "idle");
  el.textContent = active ? "● Agent Active" : "● Agent Idle";
}

function addMsg(text, who){
  const t = $("transcript");
  if(t.querySelector(".hint")) t.innerHTML = "";
  const div = document.createElement("div");
  div.className = "msg " + who;
  div.innerHTML = text + (who==="agent" ? "<small>AI Agent</small>" : "<small>Customer</small>");
  t.appendChild(div); t.scrollTop = t.scrollHeight;
}

function speak(text){
  const u = new SpeechSynthesisUtterance(text);
  u.rate = 1; u.pitch = 1;
  speechSynthesis.speak(u);
}

function detectIntent(text){
  const t = text.toLowerCase();
  for(const name of ["pricing","demo","support"])
    if(INTENTS[name].keys.some(k => t.includes(k))) return name;
  return "general";
}

function handleCustomerText(text){
  addMsg(text, "customer");
  customerLines.push(text);
  const intent = detectIntent(text);
  const info = INTENTS[intent];
  callIntents.add(intent);
  info.actions.forEach(a => callActions.add(a));

  // simulate the agent "thinking" then reply
  setTimeout(() => { addMsg(info.reply, "agent"); speak(info.reply); }, 500);

  const D = window.Dashboard;
  D.state.intents[intent]++; D.saveState(D.state);
  D.renderIntents(); D.drawChart();
}

function startCall(){
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if(!SR){ alert("Sorry, your browser doesn't support speech recognition. Please use Chrome or Edge on a computer."); return; }

  recognition = new SR();
  recognition.continuous = true;
  recognition.interimResults = false;
  recognition.lang = "en-US";

  recognition.onresult = e => {
    const text = e.results[e.results.length-1][0].transcript.trim();
    if(text) handleCustomerText(text);
  };
  recognition.onerror = e => {
    if(e.error === "not-allowed") alert("Microphone blocked. Click the mic/lock icon in the browser address bar and allow microphone, then try again.");
    else if(e.error !== "no-speech") console.warn("Speech error:", e.error);
  };
  recognition.onend = () => { if(inCall) try{ recognition.start(); }catch(e){} };

  try { recognition.start(); } catch(e){}

  inCall = true; callStart = Date.now();
  callIntents = new Set(); callActions = new Set(); customerLines = [];
  $("transcript").innerHTML = "";
  addMsg("Hello! Thank you for calling. How can I help you today?", "agent");
  speak("Hello! Thank you for calling. How can I help you today?");

  $("startCallBtn").classList.add("hidden");
  $("endCallBtn").classList.remove("hidden");
  $("micNote").classList.remove("hidden");
  setStatus(true);
  window.Dashboard.startWave();

  timerInt = setInterval(() => {
    $("callTimer").textContent = window.Dashboard.fmtTime(Math.floor((Date.now()-callStart)/1000));
  }, 1000);
}

function endCall(){
  inCall = false;
  if(recognition) recognition.stop();
  clearInterval(timerInt);
  speechSynthesis.cancel();
  window.Dashboard.stopWave();
  setStatus(false);

  $("endCallBtn").classList.add("hidden");
  $("startCallBtn").classList.remove("hidden");
  $("micNote").classList.add("hidden");

  const duration = Math.floor((Date.now()-callStart)/1000);
  $("callTimer").textContent = "00:00";

  // save call
  const D = window.Dashboard;
  const primary = ["pricing","demo","support","general"].find(i => callIntents.has(i)) || "general";
  D.state.calls.push({ day: new Date().getDay()===0 ? 6 : new Date().getDay()-1,
    duration, resolved: true, booked: INTENTS[primary].booked === true });
  D.saveState(D.state); D.renderStats(); D.drawChart();

  // build summary
  const parts = [...callIntents].map(i => INTENTS[i].summary);
  const summary = parts.length
    ? "Customer " + parts.join(", ") + "."
    : "The customer ended the call before speaking.";
  $("summaryText").textContent = summary;
  const ul = $("actionList"); ul.innerHTML = "";
  [...callActions].forEach(a => { const li=document.createElement("li"); li.textContent=a; ul.appendChild(li); });
  if(!callActions.size){ const li=document.createElement("li"); li.textContent="Call logged to CRM"; ul.appendChild(li); }
  $("summaryPanel").classList.remove("hidden");
  $("summaryPanel").scrollIntoView({behavior:"smooth", block:"nearest"});
}

$("startCallBtn").addEventListener("click", startCall);
$("endCallBtn").addEventListener("click", endCall);
