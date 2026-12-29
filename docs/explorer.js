const byId = id => document.getElementById(id);
const classes = ["Safety", "Emergency", "Infotainment", "Telemetry"];
const number = n => n.toLocaleString("en-US");
const pct = ratio => (100 * ratio).toFixed(2) + "%";
const selected = id => byId(id).value;
const selectedGroup = id => [...byId(id).children].findIndex(b => b.getAttribute("aria-pressed")==="true");

function segments(id, initial, change) {
  const buttons = Array.from(byId(id).children);
  function update(i) {
    buttons.forEach((b,j) => b.setAttribute("aria-pressed", String(i === j)));
    change(i);
  }
  buttons.forEach((button,i) => button.onclick = () => update(i));
  update(initial);
}

function observe(ids, callback) {
  ids.forEach(id => byId(id).addEventListener("change",callback));
}

function size(canvas) {
  const ratio = devicePixelRatio || 1;
  const width = canvas.clientWidth, height = canvas.clientHeight;
  canvas.width = Math.round(width*ratio);
  canvas.height = Math.round(height*ratio);
  const context = canvas.getContext("2d");
  context.scale(ratio,ratio);
  return {context,width,height};
}

function captureRange(canvas,id,left=0,right=0) {
  const range = byId(id);
  function move(event) {
    const x = event.clientX - canvas.getBoundingClientRect().left - left;
    const t = x/(canvas.clientWidth-left-right);
    range.value = Math.round(Math.min(1,Math.max(0,t))*Number(range.max));
    range.dispatchEvent(new Event("input"));
  }
  canvas.onpointerdown = event => {
    canvas.setPointerCapture(event.pointerId);
    move(event);
  };
  canvas.onpointermove = event => {
    if (canvas.hasPointerCapture(event.pointerId)) move(event);
  };
}

const scene = routeScene(byId("road"));
const packet = byId("packet");
function currentVideo() {return study.videos[selectedGroup("path")];}

function showPacket() {
  const index = Number(packet.value);
  const v = currentVideo();
  const [outcome,i,time] = v.packets[index];
  const status = {received:"Received",queue:"Queue full",outage:"Retry limit · outage",corrupt:"Retry limit · bit errors"};
  byId("needle").style.left = (index/749*100)+"%";
  byId("event").textContent = "Packet " + index + " · " + status[outcome] + " · " +
    v.nodes[i]+" → "+v.nodes[i+1]+" ("+v.links[i]+") · "+time.toFixed(2)+" ms after injection";
  byId("prev").disabled = index === 0;
  byId("next").disabled = index === 749;
}

function strip() {
  const {context,width,height} = size(byId("strip"));
  const packets = currentVideo().packets;
  packets.forEach(([outcome],i) => {
    context.fillStyle = outcome==="received" ? "#008578" : outcome==="queue" ? "#e58032" : "#9d59ad";
    context.fillRect(width*i/packets.length,0,width/packets.length+.25,height);
  });
}

function showRoute(index) {
  const video = study.videos[index];
  scene.set(video);
  const m = video.totals;
  byId("travel").textContent = video.links.length+" hops · Schematic";
  byId("pathText").textContent = video.nodes.join(" → ");
  byId("stats").innerHTML = [
    ["Packet delivery",pct(m.rx/m.tx)],["Mean delay",(m.delay_sum_ms/m.rx).toFixed(2)+" ms"],
    ["Goodput",(m.window_rx*.008/m.duration).toFixed(2)+" Mbps"],["Queue drops",number(m.queue_drop)]
  ].map(([key,value])=>"<dl><dt>"+key+"</dt><dd>"+value+"</dd></dl>").join("");
  byId("seed").textContent = "Seed "+video.seed+" · 750 packets in injection order · IDs 0–749";
  strip();
  showPacket();
}
segments("path",1,showRoute);
// Compare the saved video cases. The original unconstrained route is a separate baseline.
const picks = document.querySelectorAll("[data-pick]");
for (const pick of picks) {
  pick.onclick = () => {
    for (const item of picks) item.setAttribute("aria-pressed", String(item === pick));
    const [ten, eight] = study.videos.slice(1).map(v => v.totals);
    const difference = eight.rx - ten.rx;
    const winner = difference === 0 ? 0 : difference > 0 ? 2 : 1;
    const right = Number(pick.dataset.pick) === winner;
    const result = byId("verdict");
    const outcome = winner ? (winner === 2 ? "Eight" : "Ten") + " hops won by " +
      number(Math.abs(difference)) + " packets." : "The routes tied.";
    result.textContent = (right ? "You called it! " : "Here's what happened. ") + outcome +
      " The detour delivered " + number(eight.rx) + " of " + number(eight.tx) +
      " packets with " + number(eight.queue_drop) + " queue drops. The ten-hop path delivered " +
      number(ten.rx) + " with " + number(ten.queue_drop) + " queue drops. ";
    const trace = document.createElement("a");
    trace.href = "#packets";
    trace.textContent = "Inspect the packet trace ↓";
    result.append(trace);
    byId("path").children[winner || 1].click();
  };
}
byId("nextDrop").onclick = () => {
  const trace = currentVideo().packets;
  const start = Number(packet.value);
  for (let offset = 1; offset <= trace.length; offset++) {
    const index = (start + offset) % trace.length;
    if (trace[index][0] === "queue") {
      packet.value = index;
      showPacket();
      return;
    }
  }
};
packet.oninput = showPacket;
byId("next").onclick = () => {packet.stepUp();showPacket();};
byId("prev").onclick = () => {packet.stepDown();showPacket();};
captureRange(byId("strip"),"packet");
new ResizeObserver(strip).observe(byId("strip"));

// Sum numerators before dividing so a video flow retains its full packet count.
function aggregate(rows) {
  const sum = key => rows.reduce((value,row)=>value+row[key],0);
  const tx = sum("tx"), rx = sum("rx");
  return {
    name:rows[0].label, method:rows[0].method, tx, rx,
    pdr:100*rx/tx, ontime:100*(rx-sum("late"))/tx,
    delay:sum("delay_sum_ms")/rx, goodput:.008*sum("window_rx")/sum("duration"),
    attempts:sum("attempts"), optical:sum("vlc_attempts"),
    lost:[rx-sum("late"),sum("late"),sum("queue_drop"),sum("retry_drop"),sum("no_route")]
  };
}

function detail(row) {
  byId("selected").textContent=row.name+" · "+number(row.tx)+" packets";
  const colors=["#008578","#8facc4","#e58032","#9d59ad","#455374"];
  const names=["On time","Late","Queue full","Retry limit","No route"];
  byId("loss").innerHTML=row.lost.map((n,i)=>
    '<div style="background:'+colors[i]+';width:'+100*n/row.tx+'%" title="'+names[i]+' '+pct(n/row.tx)+'"></div>').join("");
  byId("lossList").innerHTML=row.lost.map((n,i)=>
    '<span><i style="background:'+colors[i]+'"></i>'+names[i]+' <strong>'+number(n)+'</strong></span>').join("");
  byId("loss").setAttribute("aria-label",names.map((name,i)=>name+" "+number(row.lost[i])).join(", "));
  const optical=pct(row.optical/row.attempts);
  byId("ring").style.background="conic-gradient(#008578 "+optical+",#f4ab5f 0)";
  byId("ring").firstElementChild.textContent=optical+" VLC";
  byId("mixText").textContent=number(row.optical)+" VLC · "+number(row.attempts-row.optical)+" RF";
}

let chosen;
function compare() {
  const rf=selectedGroup("mode")===1;
  for(const id of ["service","load"]) byId(id).parentNode.hidden=rf;
  byId("distance").parentNode.hidden=!rf;
  const subset = (id,value) => selected(id)==="All" || selected(id)===value;
  const rows=rf ? study.rf.filter(r=>subset("distance",r.band)) :
    study.services.filter(r=>["PF","ML","AHP","CB","CLGR"].includes(r.method)
      && subset("service",r.intent) && subset("load",r.scenario));
  const methods = Array.from(new Set(rows.map(r=>r.method)));
  const metric=selected("metric");
  const results=methods.map(m=>aggregate(rows.filter(r=>r.method===m)));
  results.sort((a,b)=>metric==="delay"?a.delay-b.delay:b[metric]-a[metric]);
  const max=metric==="pdr"||metric==="ontime"?100:Math.max(...results.map(r=>r[metric]));
  byId("basis").textContent=number(results[0].tx)+" packets per method · 20 seeds · "+
    (metric==="delay"?"Lower is better":"Higher is better")+" · Static protocol adaptations";
  byId("bars").replaceChildren();
  const active=results.find(r=>r.method===chosen) || results.find(r=>r.name==="Proposed Framework");
  for (const row of results) {
    const b=document.createElement("button");
    b.className="bar";
    b.setAttribute("aria-pressed",String(row===active));
    b.innerHTML='<span>'+row.name+'</span><span class="track"><i style="width:'+
      100*row[metric]/max+'%"></i></span><strong>'+row[metric].toFixed(2)+'</strong>';
    b.onclick=()=>{
      chosen=row.method;
      for(const item of byId("bars").children) item.setAttribute("aria-pressed",String(item===b));
      detail(row);
    };
    byId("bars").append(b);
  }
  detail(active);
}
for (const name of ["All",...classes]) byId("service").add(new Option(name));
for (const name of classes) byId("traffic").add(new Option(name));
observe(["service","load","metric","distance"],compare);
segments("mode",0,()=>{chosen=null;compare();});

const step=byId("step");
const left=49,right=24;
function plotSweep() {
  const threshold=selectedGroup("experiment")===1;
  const xs=threshold?[.01,.02,.04,.10,.20,.35,.50,.70,1]:[0,.15,.30,.45,.60,.75,.90];
  const focus=selected("traffic");
  const weight={Safety:"Delay",Emergency:"Delay",Infotainment:"Throughput",Telemetry:"BER"};
  const lines = threshold ? [["TG",focus]] :
    [["WG","Gated AHP"],["WA","AHP only"],["ML","ML only"]];
  const colors=["#00796e","#c16323","#7660ab"];
  const points=lines.map(([prefix])=>xs.map((x,i)=>{
    const method=prefix==="ML"?"ML":prefix+i;
    const rows=study.services.filter(r=>r.method===method && r.intent===focus);
    return aggregate(rows).ontime;
  }));
  const active=Number(step.value);
  const {context:ctx,width:w,height:h}=size(byId("curve"));
  const low=Math.max(0,Math.floor(Math.min(...points.flat())-1));
  const high=Math.min(100,Math.ceil(Math.max(...points.flat())+1));
  const x=i=>left+(w-left-right)*i/(xs.length-1);
  const y=v=>h-35-(h-54)*(v-low)/(high-low);
  ctx.font=w<350 ? "10px Segoe UI, sans-serif" : "12px Segoe UI, sans-serif";
  ctx.textAlign="right";
  for(let i=0;i<=4;i++){
    const value=low+i*(high-low)/4;
    ctx.fillStyle="#526575";
    ctx.fillText(value.toFixed(1)+"%",left-6,y(value)+4);
    ctx.fillStyle="#e3e9ed";
    ctx.fillRect(left,y(value),w-left-right,1);
  }
  ctx.textAlign="center";
  ctx.fillStyle="#526575";
  xs.forEach((v,i)=>{
    if(w>400 || i%2===0) ctx.fillText(v.toFixed(2),x(i),h-10);
  });
  ctx.fillStyle="#c7d9dd";
  ctx.fillRect(x(active),10,2,h-44);
  points.forEach((series,j)=>{
    ctx.strokeStyle=ctx.fillStyle=colors[j];
    ctx.lineWidth=2.5;
    ctx.beginPath();
    series.forEach((v,i)=>ctx.lineTo(x(i),y(v)));
    ctx.stroke();
    series.forEach((v,i)=>{
      ctx.beginPath();
      ctx.arc(x(i),y(v),i===active ? 6:3,0,2*Math.PI);
      ctx.fill();
    });
  });
  byId("param").textContent=(threshold?"Blockage limit":weight[focus]+" weight")+" "+xs[active].toFixed(2);
  byId("values").innerHTML=lines.map(([,name],j)=>'<span><i style="background:'+colors[j]+
    '"></i>'+name+' '+points[j][active].toFixed(2)+'%</span>').join("");
  byId("sweepNote").textContent=threshold?
    "High congestion only. Each point is a simulated VLC eligibility threshold. Horizontal spacing follows the nine tested settings.":
    "On-time delivery across all three loads. The remaining AHP weights scale proportionally. This sweep isolates the scoring stage before constrained retry.";
}
segments("experiment",0,i=>{step.max=i?8:6;step.value=3;plotSweep();});
observe(["traffic"],plotSweep);
step.oninput=plotSweep;
captureRange(byId("curve"),"step",left,right);
new ResizeObserver(plotSweep).observe(byId("curve"));

let matches=[], cursor=0;
function sample() {
  const row=matches[cursor];
  byId("match").textContent=row.intent+" → "+row[selected("classifier")].replace("Unknown","Defer");
  byId("example").textContent="“"+row.text+"”";
  byId("judgement").textContent="Full app outcome · "+row.failure;
  byId("pos").textContent=(cursor+1)+" / "+matches.length;
  byId("older").disabled=byId("newer").disabled=matches.length===1;
}
function matrix(){
  const classifier=selected("classifier");
  const rows=study.prompts.filter(r=>selected("kind")==="All" || r.kind===selected("kind"));
  const hits=rows.filter(r=>r.intent===r[classifier]).length;
  byId("score").textContent=pct(hits/rows.length)+" correct · "+hits+" / "+rows.length;
  const m=byId("matrix");
  m.innerHTML="<span></span><span>Safety</span><span>Emerg.</span><span>Info.</span><span>Telem.</span><span>Defer</span>";
  for(const intent of classes){
    const label=document.createElement("span");
    label.textContent=intent;
    m.append(label);
    const group=rows.filter(r=>r.intent===intent);
    for(const prediction of [...classes,"Unknown"]){
      const examples=group.filter(r=>r[classifier]===prediction);
      const fraction=examples.length/group.length;
      const button=document.createElement("button");
      button.disabled=!examples.length;
      button.textContent=examples.length;
      button.setAttribute("aria-label",intent+" predicted as "+prediction+", "+examples.length);
      button.style.background=examples.length?"rgba(0,117,105,"+(.12+.88*fraction)+")":"#f1f5f6";
      if(fraction>.55)button.style.color="white";
      button.onclick=()=>{
        for(const other of m.querySelectorAll("button")) other.setAttribute("aria-pressed",String(button===other));
        matches=examples;
        cursor=0;
        sample();
      };
      m.append(button);
    }
  }
  m.querySelector("button:enabled").click();
}
byId("older").onclick=()=>{cursor=(cursor+matches.length-1)%matches.length;sample();};
byId("newer").onclick=()=>{cursor=(cursor+1)%matches.length;sample();};
observe(["classifier","kind"],matrix);
matrix();


// Keep the same pair and service selected when comparing methods and congestion.
const compactGrid = matchMedia("(max-width: 920px)");
let selectedPair = 19;
let selectedClass = "Infotainment";

function cellInfo(cell, intent, id, button) {
  selectedPair = id;
  selectedClass = intent;
  byId("heat").querySelector('[aria-pressed="true"]')?.setAttribute("aria-pressed","false");
  button.setAttribute("aria-pressed","true");
  const rate = pct((cell.received-cell.late)/cell.sent);
  byId("pairSummary").textContent = "Pair "+id+" · "+study.grid.pairs[id-1]+" · "+intent+" · "+rate+" on time";
  const path = byId("hops");
  path.replaceChildren();
  if (!cell.path) {
    path.textContent = cell.status==="search_limit" ? "Search limit reached" : "No confirmed route";
  } else {
    const technologies = cell.links.split(">");
    cell.path.split(">").forEach((node,i)=>{
      if (i) {
        const label = document.createElement("small");
        label.textContent = technologies[i-1]+" →";
        if (technologies[i-1]==="RF") label.className="radio";
        path.append(label);
      }
      path.append(document.createTextNode(node));
    });
  }
  byId("counts").textContent = number(cell.sent)+" sent · "+number(cell.received-cell.late)+
    " on time · "+number(cell.late)+" late · "+number(cell.sent-cell.received)+" undelivered";
}
function heatmap() {
  const container = byId("heat");
  container.replaceChildren();
  const size = compactGrid.matches ? 10 : 20;
  for(let start=1;start<=40;start+=size) {
    const block=document.createElement("div");
    block.className="heatblock";
    block.append(document.createElement("span"));
    for(let id=start;id<start+size;id++){
      const label=document.createElement("span");
      label.textContent=id;
      block.append(label);
    }
    container.append(block);
    for(const intent of classes) {
      const name=document.createElement("span");
      name.textContent=compactGrid.matches && intent==="Infotainment" ? "Video" : intent;
      name.className="serv";
      block.append(name);
      for(let id=start;id<start+size;id++) {
        const cell=study.grid.cells[[selected("policy"), selected("level"),intent,id].join("|")];
        const fraction=(cell.received-cell.late)/cell.sent;
        const b=document.createElement("button");
        b.className="square";
        const rgb=[246-238*fraction,226-101*fraction,203-89*fraction].map(Math.round);
        b.style.background="rgb("+rgb.join(",")+")";
        b.title="Pair "+id+" · "+study.grid.pairs[id-1]+" · "+intent+" · "+pct(fraction)+" on time";
        b.setAttribute("aria-label",b.title);
        b.setAttribute("aria-pressed","false");
        if (!cell.path) b.textContent="×";
        b.onclick=()=>cellInfo(cell,intent,id,b);
        block.append(b);
        if (id===selectedPair && intent===selectedClass) b.click();
      }
    }
  }
}
compactGrid.addEventListener("change",heatmap);
observe(["policy","level"],heatmap);
heatmap();

// The animated and illustrated covers have the same aspect ratio.
const switchCover = byId("switchCover");
const [motionCover, stillCover] = document.querySelectorAll(".cover img");
const reduced = matchMedia("(prefers-reduced-motion: reduce)");
function showCover(still) {
  motionCover.hidden = still;
  stillCover.hidden = !still;
  switchCover.textContent = still ? (reduced.matches ? "Title card" : "Play intro") : "Cover art";
}
switchCover.hidden = false;
switchCover.onclick = () => showCover(!motionCover.hidden);
reduced.addEventListener("change", () => showCover(reduced.matches));
showCover(reduced.matches);

