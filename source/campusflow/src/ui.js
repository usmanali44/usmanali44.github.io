"use strict";
const $=id=>document.getElementById(id);
const html=(id,s)=>$(id).innerHTML=s;
const opts=a=>a.map(x=>`<option>${x}</option>`).join("");
const esc=s=>String(s).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;");
const notes=["One direct prompt. The final check blocks invalid bookings.",
"Check the request, compare room constraints and prompt for the best fit.",
"Add three worked examples to the same structured checks.",
"Sample five independent decisions, then vote on the room ID.",
"Explore all five branches and score feasible bookings by spare seats.",
"Inspect the model’s choice. Exclude rejected rooms and retry up to five times.",
"Inspect a proposal, audit the feedback and revise it using the best verified fit."];
let data,req,run,timer,index=0,roomIndex,recorded=false,latest=[],running=false;
const names=["Scheduler","Resource","Evaluator"];
const icons=['<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M7 2v6m10-6v6M3 11h18m-12 5h6"/>',
'<path d="M3 21h18M5 21V5l7-3 7 3v16M9 8h1m4 0h1M9 12h1m4 0h1m-5 9v-5h4v5"/>',
'<path d="M12 2 3 6v6q0 6 9 10 9-4 9-10V6zM8 12l3 3 5-6"/>'];
async function api(path,payload={}){
  const res=await fetch("/"+path,{method:"POST",headers:{"X-Session":KEY,"Content-Type":"application/json"},body:JSON.stringify(payload)});
  const obj=await res.json();if(!res.ok) throw Error(obj.error);return obj;
}
function warn(s){$("notice").hidden=!s;$("notice").textContent=s}
window.onunhandledrejection=e=>warn(e.reason.message);
function tab(i){
  document.querySelectorAll("nav button").forEach((b,j)=>b.classList.toggle("selected",i===j));
  document.querySelectorAll("section").forEach((s,j)=>s.hidden=i!==j);
  if(i===1) memory();if(i===2) statusCheck();window.scrollTo(0,0);
}
function controls(){
  $("type").selectedIndex=req.lab?0:1;$("size").value=req.size;
  $("close").value=req.close;$("hint").textContent=notes[$("method").selectedIndex];
}
function restore(){
  req=structuredClone(data.cases[$("scenario").selectedIndex]);
  controls();reset();
}
function reset(){
  pause();run=null;recorded=false;index=0;warn("");draw();
}
function renderRooms(ev){
  const rejected=ev.at(-1)?.excluded||[];
  html("rooms",req.rooms.map((r,i)=>{
    const closed=ev.some(e=>e.kind==="Change"&&e.room===r.id);
    const booked=ev.some(e=>e.kind==="Book"&&e.room===r.id);
    const bad=rejected.includes(r.id);
    const style=booked?"hit":closed||bad?"bad":r.open?"":"busy";
    const label=booked?"Reserved":closed?"Closed":bad?"Rejected":r.open?"Free":"Busy";
    return `<button class="room ${style}" data-room="${i}" ${running?"disabled":""}><strong><em>${r.id}</em> ${r.name}</strong><span>${r.seats} seats</span><span>${r.pcs} working PCs</span><b>● ${label}</b></button>`
  }).join(""));
  document.querySelectorAll(".room").forEach(b=>b.onclick=()=>{
    pause();roomIndex=+b.dataset.room;let r=req.rooms[roomIndex];
    $("roomTitle").textContent="Edit "+r.name;$("available").selectedIndex=r.open?0:1;
    $("pcs").value=r.pcs;$("pcs").max=r.seats;$("roomDialog").showModal();
  })
}
function diagram(e){
  const from=e?.sender,to=e?.to;
  const node=i=>`<div class="agent ${[from,to].includes(names[i])||to==="All"?"on":""}"><svg viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.9" fill="none" stroke-linecap="round" stroke-linejoin="round">${icons[i]}</svg><div><b>${names[i]}</b><span>${["Proposes a room","Checks inventory","Reviews the fit"][i]}</span></div></div>`;
  const edge=(n,s)=>`<div class="arrow ${from===names[n]&&to===names[n+1]?"on":""}">${s}<b>⟶</b></div>`;
  html("network",nodeWrap());
  function nodeWrap(){return `<div class="flow">${node(0)}${edge(0,"Request")}${node(1)}${edge(1,"Evidence")}${node(2)}</div><div class="feedback ${to==="Scheduler"?"on":""}"><span>← &nbsp; Feedback &amp; revision</span></div>`}
}
function draw(){
  let ev=run?run.events.slice(0,index):[], e=ev.at(-1), n=run?.events.length||0;
  renderRooms(ev);diagram(e);
  $("mode").textContent=running?"Computing":!run?"Ready":recorded?"Recorded replay":index===n?"Complete":"Run playback";
  html("focus",e?`<strong>${e.sender} → ${e.to} &nbsp; / &nbsp; ${e.kind}</strong>${esc(e.text)}`:
       running?"Running Qwen and checking the room inventory locally…":"Run a simulation to follow each handoff.");
  $("scrub").max=n;$("scrub").value=index;$("count").textContent=index+" / "+n;
  ["play","step","scrub","end","export"].forEach(id=>$(id).disabled=!run);
  $("play").textContent=timer?"Pause":run&&index===n?"Replay":"Play";
  html("log",ev.slice().reverse().map((v,i)=>`<div class="row ${v.kind}"><small>${index-i}</small><b>${v.kind}</b><div><strong>${v.sender} → ${v.to}</strong><br>${esc(v.text)}</div></div>`).join("")||'<p class="muted">Messages will appear here, newest first.</p>');
  html("prompts",run&&index===n?run.calls.map((x,i)=>`<pre>Call ${i+1} / seed ${x.seed} / ${x.tokens} tokens\n${esc(x.prompt)}\nAllowed: ${x.allowed.join(", ")}\nAnswer: ${x.answer}</pre>`).join("")||"No model call was required.":"Available at the end of playback.");
  if(run&&index===n){
    let hit=run.valid&&run.choice===run.target;
    html("outcome",`<h2>Decision <span class="tag">${hit?"Best fit":run.valid?"Feasible":"Blocked"}</span></h2><h3 class="${hit?"success":"warning"}">${run.result}</h3><p>Choice <b>${run.choice}</b> &nbsp; / &nbsp; Reference <b>${run.target}</b></p><p class="muted">${run.seconds.toFixed(2)} s · ${n} steps · ${run.tokens} tokens<br>${run.calls.length} model calls · N means no fit</p>`)
  }else html("outcome",`<h2>Allocation rule</h2><p class="muted">Pick the free room with the fewest unused seats. Each lab student needs a working PC. Never commit a failed proposal.</p>`);
}
function pause(){clearInterval(timer);timer=null}
function go(i){pause();index=i;draw()}
function play(){
  if(!run)return;
  if(index>=run.events.length)index=0;
  pause();timer=setInterval(()=>{index++;if(index>=run.events.length)pause();draw()},1250);draw()
}
function busy(value){
  running=value;document.querySelectorAll("#settings input,#settings select,#settings button,#replay,#clear").forEach(el=>el.disabled=value);
  $("run").textContent=value?"Running locally…":"▶   Run simulation";draw()
}
function memory(){
  const events=run?.events.slice(0,index)||[], flags=events.filter(e=>e.kind==="Reject"||e.kind==="Recall"||e.kind==="Adapt");
  html("working",`<p class="muted">${recorded?"Recorded trial":"Current simulation"} · ${events.length} logged steps shown</p>`+
    (flags.map(e=>`<div class="record"><b>${e.kind}</b>${esc(e.text)}</div>`).join("")||"<p>No exclusions yet.</p>"));
  html("episodes",data.memory.map(e=>`<div class="record"><b>${e.lab?"Lab":"Lecture"} / ${e.size} students</b><span class="tag">${e.method}</span><p>${e.result}</p><p class="muted">${Object.entries(e.flags).map(([k,v])=>k+" · "+esc(v.join(", "))).join(" / ")||"No warnings stored"}</p></div>`).join("")||"No episodes saved. Complete a simulation first.");
}
function results(){
  const rows=$("dataset").selectedIndex?latest:data.summary;
  const table=(heads,body)=>`<table><thead><tr>${heads.map(t=>"<th>"+t+"</th>").join("")}</tr></thead><tbody>${body}</tbody></table>`;
  html("results",table(["Method","Correct","Accuracy","Agreement","Time (s)","Steps","Calls","Tokens"],rows.map(r=>
    `<tr><td>${r.method}</td><td>${r.correct}/${r.count}</td><td><span class="bar"><i style="width:${r.accuracy}%"></i></span>${r.accuracy}%</td><td>${r.consistency}%</td><td>${r.seconds}</td><td>${r.steps}</td><td>${r.calls}</td><td>${r.tokens}</td></tr>`).join("")));
  html("heatmap",table(["Method",...data.cases.map((c,i)=>"C"+(i+1))],rows.map(r=>
    `<tr><td>${r.method}</td>${r.hits.map((x,i)=>`<td title="${data.cases[i].title}" style="background:${['#fae4dd','#fcf0ce','#c8efe8','#13826f'][x]};color:${x===3?'white':'#283350'}">${x}/3</td>`).join("")}</tr>`).join(""))+`<p class="muted">${data.cases.map((c,i)=>"C"+(i+1)+" "+c.title).join(" &nbsp; / &nbsp; ")}</p>`);
}
let poll;
async function statusCheck(){
  clearTimeout(poll);let s=await api("status");$("batch").disabled=s.running;
  $("status").textContent=s.error|| (s.running?`Running ${s.done} / 126. Keep this window open.`:"126 trials per comparison");
  if(s.running) poll=setTimeout(statusCheck,1800);
  else if(s.latest.length){latest=s.latest;$("dataset").options[1].disabled=false;results()}
}
async function init(){
  data=await api("init");
  document.querySelectorAll("nav button").forEach((b,i)=>b.onclick=()=>tab(i));
  ["scenario","reCase"].forEach(id=>{html(id,opts(data.cases.map((r,i)=>"0"+(i+1)+"   "+r.title)));$(id).selectedIndex=3});
  ["method","reMethod"].forEach(id=>{html(id,opts(data.methods));$(id).selectedIndex=6});
  html("close",'<option value="">None</option>'+data.cases[0].rooms.map(r=>`<option value="${r.id}">${r.name}</option>`).join(""));
  $("scenario").onchange=$("reset").onclick=restore;
  ["size","type","method","close","seed"].forEach(id=>$(id).oninput=()=>{
    req.size=+$("size").value;req.close=$("close").value;req.lab=!$("type").selectedIndex;
    $("hint").textContent=notes[$("method").selectedIndex];reset();
  });
  $("cancel").onclick=()=>$("roomDialog").close();
  $("roomForm").onsubmit=e=>{e.preventDefault();Object.assign(req.rooms[roomIndex],{pcs:+$("pcs").value,open:!$("available").selectedIndex});$("roomDialog").close();reset()};
  $("run").onclick=async()=>{
    reset();busy(true);
    try{
      if(JSON.stringify(req)!==JSON.stringify(data.cases[$("scenario").selectedIndex])) req.title="Custom request";
      run=await api("run",{request:req,method:$("method").value,seed:$("seed").value});
      data.memory=run.memory;index=1;play()
    }finally{busy(false)}
  };
  $("play").onclick=()=>timer?go(index):play();
  $("step").onclick=()=>go(Math.min(index+1,run.events.length));
  $("end").onclick=()=>go(run.events.length);
  $("scrub").oninput=e=>go(+e.target.value);
  $("clear").onclick=async()=>{if(confirm("Clear saved demo episodes? This cannot be undone. Submitted evidence is preserved.")){data.memory=await api("clear");memory()}};
  $("export").onclick=()=>{
    const link=document.createElement("a");let {memory:ignored,...trace}=run;
    link.href=URL.createObjectURL(new Blob([JSON.stringify(trace,null,2)],{type:"application/json"}));
    link.download="campusflow-trace.json";link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1000)
  };
  $("replay").onclick=async()=>{
    reset();let i=$("reCase").selectedIndex;
    run=await api("replay",{case:i,method:$("reMethod").value,seed:+$("reSeed").value});
    $("scenario").selectedIndex=i;$("method").value=run.method;$("seed").value=run.seed;
    req=structuredClone(run.request);recorded=true;index=1;controls();tab(0);play()
  };
  $("dataset").onchange=results;
  $("batch").onclick=async()=>{
    if(confirm("Run the full local benchmark? It takes several minutes and replaces only the latest rerun.")){
      await api("batch");warn("");statusCheck()
    }
  };
  restore();results()
}
init();
