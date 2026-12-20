"use strict";
const $ = id => document.getElementById(id);
const ns = "http://www.w3.org/2000/svg";
let workspace = null;
let currentChart = null;
let view = "overview";
let settings = {provider:"nvidia", model:"", key:"", context:""};
let providerSettings = {};
const fmt = n => Number(n).toLocaleString("en-US", {maximumFractionDigits:2});
const compact = n => new Intl.NumberFormat("en", {notation:"compact", maximumFractionDigits:1}).format(n);
function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined && text !== null) node.textContent = String(text);
  if (cls) node.className = cls;
  return node;
}
function svg(tag, attrs = {}, text) {
  const node = document.createElementNS(ns, tag);
  Object.entries(attrs).forEach(([k,v]) => node.setAttribute(k, String(v)));
  if (text !== undefined) node.textContent = text;
  return node;
}
function notice(message = "") {
  $("notice").textContent = message;
  $("notice").hidden = !message;
}
async function api(path, options = {}) {
  const res = await fetch(path, {credentials:"same-origin", ...options});
  let body;
  try { body = await res.json(); } catch { throw new Error("The local server did not return a valid response."); }
  if (!res.ok) throw new Error(typeof body.detail === "string" ? body.detail : "Request failed. Check the input.");
  return body;
}
const post = (path, body) => api(path, {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(body)});
function navigate(next) {
  if (!["overview","analyst","sql","evaluation"].includes(next)) next = "overview";
  view = next;
  document.querySelectorAll(".view").forEach(n => n.hidden = n.id !== next);
  document.querySelectorAll("[data-view]").forEach(n => {
    n.classList.toggle("active", n.dataset.view === next);
    if (n.dataset.view === next) n.setAttribute("aria-current","page"); else n.removeAttribute("aria-current");
  });
  if (location.hash !== "#" + next) history.replaceState(null,"","#" + next);
  notice();
  if (next === "overview") requestAnimationFrame(() => { drawArt(); if (currentChart) drawChart(currentChart); });
}
document.querySelectorAll("[data-view]").forEach(n => n.addEventListener("click", () => navigate(n.dataset.view)));
document.querySelector(".brand").addEventListener("click", e => { e.preventDefault(); navigate("overview"); });
$("go-analyst").onclick = () => navigate("analyst");
window.addEventListener("hashchange", () => navigate(location.hash.slice(1)));

function drawArt() {
  const canvas = $("signal-art");
  const w = canvas.clientWidth, h = canvas.clientHeight;
  if (!w || !h) return;
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  canvas.width = Math.round(w*dpr); canvas.height = Math.round(h*dpr);
  const ctx = canvas.getContext("2d"); ctx.scale(dpr,dpr);
  const cellX = 7, cellY = 11, cols = Math.floor(w/cellX), rows = Math.floor(h/cellY);
  const grid = Array.from({length:rows}, () => Array(cols).fill(null));
  const scale = Math.min(w/5.5, h/3.4);
  function project(u,v) {
    let x = (1.25 + .42*Math.cos(v))*Math.cos(u);
    let y = (1.25 + .42*Math.cos(v))*Math.sin(u);
    let z = .42*Math.sin(v);
    let y1 = y*Math.cos(.92)-z*Math.sin(.92), z1 = y*Math.sin(.92)+z*Math.cos(.92);
    let x2 = x*Math.cos(-.27)-y1*Math.sin(-.27), y2 = x*Math.sin(-.27)+y1*Math.cos(-.27);
    const p = 4/(4-z1);
    return [w/2+x2*scale*p, h/2+y2*scale*p, z1];
  }
  function dot(u,v) {
    const [x,y,z] = project(u,v);
    const c = Math.floor(x/cellX), r = Math.floor(y/cellY);
    if (r<0 || r>=rows || c<0 || c>=cols) return;
    if (!grid[r][c] || grid[r][c].z < z) grid[r][c] = {z};
  }
  for (let u=0; u<Math.PI*2; u+=Math.PI/24)
    for (let v=0; v<Math.PI*2; v+=.018) dot(u,v);
  for (let v=0; v<Math.PI*2; v+=Math.PI/9)
    for (let u=0; u<Math.PI*2; u+=.018) dot(u,v);
  ctx.font = "bold 10px Consolas, monospace"; ctx.textBaseline = "top";
  const chars = [".",":","+","*","#"];
  const colors = ["#526e44","#708c53","#96bd67","#b8e780","#d3f79b"];
  grid.forEach((row,r) => row.forEach((p,c) => {
    if (!p) return;
    const k = Math.max(0,Math.min(4,Math.floor((p.z+1.5)*1.6)));
    ctx.fillStyle=colors[k]; ctx.fillText(chars[k],c*cellX,r*cellY);
  }));
}

function drawChart(data) {
  currentChart = data;
  const root = $("chart"); root.replaceChildren();
  $("chart-title").textContent = data.title;
  $("chart-sub").textContent = data.subtitle;
  if (!data.values.length) { root.append(el("p","No nonmissing values to display.","sub")); return; }
  const w = Math.max(300,root.clientWidth || 800), h = 248;
  const l = 57, r = 18, t = 18, b = 36, pw = w-l-r, ph = h-t-b;
  const max = Math.max(...data.values,1);
  const step = Math.pow(10,Math.floor(Math.log10(max)));
  const ceiling = Math.ceil(max/step*2)/2*step;
  const rootSvg = svg("svg",{viewBox:`0 0 ${w} ${h}`, role:"img", "aria-label":data.title});
  const defs = svg("defs"), gradient = svg("linearGradient",{id:"signal-fill",x1:"0",x2:"0",y1:"0",y2:"1"});
  gradient.append(svg("stop",{offset:"0%","stop-color":"#a8e777","stop-opacity":".35"}),
                  svg("stop",{offset:"100%","stop-color":"#a8e777","stop-opacity":".015"}));
  defs.append(gradient); rootSvg.append(defs);
  const y = v => t+ph-(v/ceiling)*ph;
  const x = i => data.kind === "bar" ? l+pw*(i+.5)/data.values.length :
    l+(data.values.length===1 ? pw/2 : pw*i/(data.values.length-1));
  for (let i=0;i<=4;i++) {
    const value=ceiling*i/4, py=y(value);
    rootSvg.append(svg("line",{x1:l,x2:w-r,y1:py,y2:py,stroke:"#344a38","stroke-dasharray":"3 5"}));
    rootSvg.append(svg("text",{x:l-9,y:py+4,fill:"#91a58b","font-size":10,"text-anchor":"end","font-family":"Consolas, monospace"},compact(value)));
  }
  if (data.kind === "bar") {
    const bw = Math.min(48,pw/data.values.length*.65);
    data.values.forEach((v,i) => rootSvg.append(svg("rect",{x:x(i)-bw/2,y:y(v),width:bw,height:Math.max(0,t+ph-y(v)),rx:2,fill:"#92c965"})));
  } else {
    const line = data.values.map((v,i) => `${i ? "L":"M"}${x(i)},${y(v)}`).join(" ");
    rootSvg.append(svg("path",{d:line+` L${x(data.values.length-1)},${t+ph} L${x(0)},${t+ph} Z`,fill:"url(#signal-fill)"}));
    rootSvg.append(svg("path",{d:line,fill:"none",stroke:"#c8f18b","stroke-width":2.5,"stroke-linejoin":"round","stroke-linecap":"round"}));
  }
  const tickCount = Math.min(data.labels.length, w<520 ? 4:7);
  const ticks = new Set(Array.from({length:tickCount},(_,i) => Math.round(i*(data.labels.length-1)/Math.max(1,tickCount-1))));
  ticks.forEach(i => {
    let label=String(data.labels[i]); if (label.length>13) label=label.slice(0,12)+"…";
    rootSvg.append(svg("text",{x:x(i),y:h-11,fill:"#91a58b","font-size":10,"text-anchor":i===0?"start":i===data.labels.length-1?"end":"middle","font-family":"Consolas, monospace"},label));
  });
  const marker=svg("line",{y1:t,y2:t+ph,stroke:"#c8f18b","stroke-dasharray":"3 3",visibility:"hidden"});
  rootSvg.append(marker); root.append(rootSvg);
  const tip=el("div",null,"chart-tip"); tip.hidden=true; root.append(tip);
  rootSvg.addEventListener("pointermove",e => {
    const rect=rootSvg.getBoundingClientRect(), px=(e.clientX-rect.left)*w/rect.width;
    let best=0; for(let i=1;i<data.values.length;i++) if(Math.abs(x(i)-px)<Math.abs(x(best)-px)) best=i;
    marker.setAttribute("x1",x(best)); marker.setAttribute("x2",x(best)); marker.setAttribute("visibility","visible");
    tip.textContent=String(data.labels[best])+" · "+fmt(data.values[best]);
    tip.hidden=false; tip.style.left=Math.max(0,Math.min(root.clientWidth-tip.offsetWidth,x(best)-tip.offsetWidth/2))+"px"; tip.style.top="4px";
  });
  rootSvg.addEventListener("pointerleave",() => { marker.setAttribute("visibility","hidden"); tip.hidden=true; });
}

function renderTable(target, columns, rows) {
  target.replaceChildren();
  const table=el("table"), head=el("thead"), tr=el("tr");
  columns.forEach(c => tr.append(el("th",c))); head.append(tr); table.append(head);
  const body=el("tbody");
  rows.forEach(row => {
    const line=el("tr");
    row.forEach(v => line.append(el("td",v === null || v === undefined ? "—" : typeof v === "number" ? fmt(v) : v)));
    body.append(line);
  });
  table.append(body); target.append(table);
}
function metric(label,value,detail) {
  const item=el("div",null,"metric");
  item.append(el("div",label,"metric-label"),el("div",value,"metric-value"),el("div",detail,"metric-detail"));
  return item;
}
function renderWorkspace(data) {
  workspace=data;
  $("session-status").textContent="SESSION / "+data.digest.slice(0,8).toUpperCase();
  $("dataset-name").textContent=data.name+" · "+data.digest.slice(0,8);
  $("reset-demo").hidden=data.demo;
  const complete=100*(1-data.missing/Math.max(1,data.rows*data.columns));
  $("metrics").replaceChildren(
    metric("Records",fmt(data.rows),"ROW COUNT"),
    metric("Fields",fmt(data.columns),"SCHEMA WIDTH"),
    metric("Completeness",complete.toFixed(1)+"%","NONMISSING CELLS"),
    metric("Source",data.demo?"Demo":"CSV",data.demo?"SYNTHETIC DATA":"LOCAL UPLOAD")
  );
  $("field-count").textContent=data.columns+" FIELDS";
  const body=$("schema-body"); body.replaceChildren();
  data.profile.forEach(field => {
    const tr=el("tr"); [field.Column,field.Type,fmt(field.Missing)].forEach(v => tr.append(el("td",v))); body.append(tr);
  });
  renderTable($("preview-head"),[],[]);
  $("preview-head").replaceChildren();
  const header=el("tr"); data.preview.columns.forEach(c => header.append(el("th",c))); $("preview-head").append(header);
  const preview=$("preview-body"); preview.replaceChildren();
  data.preview.data.forEach(row => {
    const tr=el("tr"); row.forEach(v => tr.append(el("td",v === null ? "—" : typeof v === "number" ? fmt(v) : v))); preview.append(tr);
  });
  const select=$("chart-field"); select.replaceChildren(new Option("Default signal",""));
  data.profile.forEach(f => select.add(new Option(f.Column,f.Column)));
  drawChart(data.chart);
  renderHistory(data.history);
  $("sql-result").replaceChildren(); $("eval-result").replaceChildren(); $("ask-consent").checked=false;
  $("suggestions").replaceChildren();
  const examples=data.demo ? ["What is total revenue?","Which products have the highest profit?","Show monthly revenue."] :
    ["How many rows are there?","Which values are most common?"];
  examples.forEach(q => {
    const b=el("button",q,"secondary small"); b.type="button";
    b.onclick=() => { $("question").value=q; $("question").focus(); };
    $("suggestions").append(b);
  });
  if (!Object.keys(providerSettings).length) {
    Object.entries(data.providers).forEach(([name,cfg]) => {
      $("provider").add(new Option(name[0].toUpperCase()+name.slice(1),name));
      providerSettings[name]={model:cfg.model,key:""};
    });
    settings.model=providerSettings.nvidia.model;
  }
  navigate(view);
}
function showError(err) { notice(err.message || String(err)); window.scrollTo({top:0,behavior:"smooth"}); }
async function load() {
  try {
    const data=await api("/api/workspace");
    view=["overview","analyst","sql","evaluation"].includes(location.hash.slice(1)) ? location.hash.slice(1) : "overview";
    renderWorkspace(data); $("loading").hidden=true;
    requestAnimationFrame(drawArt);
  } catch(e) { $("loading").textContent="Unable to initialize. Refresh to retry."; showError(e); }
}
$("load-csv").onclick=() => $("csv-file").click();
$("reset-demo").onclick=async () => {
  try { renderWorkspace(await post("/api/demo",{})); } catch(err) { showError(err); }
};
$("csv-file").onchange=async e => {
  const file=e.target.files[0]; if (!file) return;
  if (file.size>50*1024*1024) { notice("CSV exceeds 50 MB."); e.target.value=""; return; }
  notice("Loading CSV…");
  try {
    const data=await api("/api/upload",{method:"POST",headers:{"Content-Type":"text/csv","X-Filename":encodeURIComponent(file.name)},body:file});
    view="overview"; renderWorkspace(data);
  } catch(err) { showError(err); }
  finally { e.target.value=""; }
};
$("chart-field").onchange=async e => {
  const field=e.target.value, digest=workspace.digest;
  if (!field) { drawChart(workspace.chart); return; }
  try {
    const chart=await api("/api/distribution?column="+encodeURIComponent(field));
    if (workspace.digest===digest && $("chart-field").value===field) drawChart(chart);
  } catch(err) { showError(err); }
};
$("settings-open").onclick=() => {
  $("provider").value=settings.provider; $("model").value=settings.model; $("api-key").value=settings.key;
  $("business-context").value=settings.context; updateHint(); $("settings").showModal();
};
function updateHint() {
  const cfg=workspace && workspace.providers[$("provider").value];
  $("key-hint").textContent=cfg ? "Environment variable fallback · "+cfg.env : "";
}
$("provider").onchange=() => {
  const p=providerSettings[$("provider").value] || {model:"",key:""};
  $("model").value=p.model; $("api-key").value=p.key; updateHint();
};
$("settings-close").onclick=() => $("settings").close();
$("settings-form").onsubmit=e => {
  e.preventDefault();
  settings={provider:$("provider").value,model:$("model").value.trim(),key:$("api-key").value.trim(),context:$("business-context").value.trim()};
  providerSettings[settings.provider]={model:settings.model,key:settings.key};
  $("settings").close(); $("ask-consent").checked=false;
};
function resultBlock(result, autoChart=false) {
  const block=el("div",null,"result-block");
  if (result.truncated) block.append(el("p","Result truncated to the first 200 rows.","sub"));
  const scroll=el("div",null,"table-scroll");
  renderTable(scroll,result.columns,result.rows); block.append(scroll);
  const save=el("button","↓ Result JSON","secondary small");
  save.type="button"; save.onclick=() => download("query-result.json",result);
  block.append(save);
  const nums=result.columns.map((c,i) => i).filter(i => result.rows.some(r => typeof r[i]==="number") &&
      result.rows.every(r => r[i]===null || typeof r[i]==="number"));
  const labels=result.columns.map((c,i) => i).filter(i => !nums.includes(i));
  if (nums.length && labels.length && result.rows.length>1) {
    const details=el("details"); if (autoChart) details.open=true;
    details.append(el("summary","Chart result"));
    const x=labels[0], y=nums[0], values=result.rows.map(r => r[y] || 0);
    const max=Math.max(1,...values.map(Math.abs));
    const bars=el("div",null,"mini-bars");
    result.rows.slice(0,30).forEach((r,i) => {
      const line=el("div",null,"mini-row"), track=el("div",null,"mini-track"), bar=el("div",null,"mini-fill");
      bar.style.width=(Math.abs(values[i])/max*100)+"%";
      if (values[i]<0) bar.classList.add("negative");
      track.append(bar); line.append(el("span",r[x] ?? "—"),track,el("span",fmt(values[i]))); bars.append(line);
    });
    details.append(el("p",result.columns[y]+" by "+result.columns[x]+" · magnitude, first 30 rows","sub"),bars);
    block.append(details);
  }
  return block;
}
function evidenceBlock(evidence, autoChart) {
  const details=el("details"); details.append(el("summary","SQL evidence"));
  details.append(el("pre",evidence.sql),resultBlock(evidence,autoChart)); return details;
}
function renderHistory(history) {
  const root=$("history"); root.replaceChildren();
  if (!history.length) root.append(el("p","No analyses yet. Choose a question below or enter your own.","sub"));
  history.forEach(item => {
    const entry=el("article",null,"entry");
    entry.append(el("div","QUERY","eyebrow"),el("h3",item.question),el("p",item.answer));
    const check=item.verification || {};
    if (check.status==="review") entry.append(el("p","Numbers requiring review: "+check.unmatched.join(", "),"sub"));
    if (item.scope_status==="out_of_scope") entry.append(el("p","Request outside the analyst's scope.","sub"));
    else if (!item.evidence.length) entry.append(el("p","No dataset evidence was available.","sub"));
    entry.append(el("p",fmt(item.elapsed_ms/1000)+"s · "+item.sql_attempts+" SQL attempts · "+item.sql_failures+" failed","micro"));
    item.evidence.forEach(ev => entry.append(evidenceBlock(ev,/visualiz|chart|plot|graph/i.test(item.question))));
    root.append(entry);
  });
}
async function busy(form, work) {
  const buttons=[...form.querySelectorAll('button[type="submit"]')];
  buttons.forEach(b => b.disabled=true); notice();
  try { await work(); } catch(err) { showError(err); }
  finally { buttons.forEach(b => b.disabled=false); }
}
$("ask-form").onsubmit=e => {
  e.preventDefault();
  busy(e.currentTarget,async () => {
    const item=await post("/api/ask",{...settings,question:$("question").value,consent:$("ask-consent").checked});
    workspace.history.push(item); renderHistory(workspace.history); $("question").value="";
  });
};
$("clear-history").onclick=async () => {
  try { await post("/api/history/clear",{}); workspace.history=[]; renderHistory([]); } catch(err) { showError(err); }
};
$("sql-form").onsubmit=e => {
  e.preventDefault();
  busy(e.currentTarget,async () => {
    const result=await post("/api/sql",{sql:$("sql-input").value});
    const root=$("sql-result"); root.replaceChildren(el("p",result.rows.length+" rows · "+result.elapsed_ms+" ms","sub"),resultBlock(result));
  });
};
function download(name,data) {
  const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:"application/json"}));
  const a=el("a"); a.href=url; a.download=name; a.click(); setTimeout(() => URL.revokeObjectURL(url),1000);
}
$("template-download").onclick=() => download("benchmark-template.json",workspace.benchmark);
$("eval-mode").onchange=() => { $("eval-consent-wrap").hidden=$("eval-mode").value!=="live"; $("price-fields").hidden=$("eval-mode").value!=="live"; };
$("eval-form").onsubmit=e => {
  e.preventDefault();
  busy(e.currentTarget,async () => {
    const file=$("benchmark-file").files[0]; if (!file) throw new Error("Choose a benchmark JSON file.");
    if (file.size>2_000_000) throw new Error("Benchmark exceeds 2 MB.");
    let benchmark; try { benchmark=JSON.parse(await file.text()); } catch { throw new Error("Invalid benchmark JSON."); }
    const report=await post("/api/evaluate",{...settings,benchmark,table:$("eval-table").value,
      split:$("eval-split").value,count:Number($("eval-count").value),live:$("eval-mode").value==="live",
      consent:$("eval-consent").checked,
      input_price:$("input-price").value === "" ? null : Number($("input-price").value),
      output_price:$("output-price").value === "" ? null : Number($("output-price").value)});
    const root=$("eval-result"); root.replaceChildren();
    const metrics=el("div",null,"metrics");
    const pct=v => v===null ? "—" : (100*v).toFixed(1)+"%";
    metrics.append(metric("Result accuracy",pct(report.result_accuracy),"SQL RESULT MATCH"),
      metric("SQL success",pct(report.sql_request_success_rate),"TOOL REQUESTS"),
      metric("Mean latency",fmt(report.mean_latency_ms)+"ms","PER CASE"),
      metric("Chart accuracy",pct(report.chart_accuracy),"SUGGESTIONS"));
    const scroll=el("div",null,"table-scroll");
    renderTable(scroll,["ID","Correct","Latency (ms)","Error"],report.records.map(r => [r.id,r.result_correct,r.latency_ms,r.error]));
    const save=el("button","↓ Download report","secondary small"); save.onclick=() => download("evaluation-report.json",report);
    root.append(el("h2",report.mode==="reference_check"?"Reference report":"Live report"),metrics);
    if (report.estimated_total_cost_usd !== null) root.append(el("p","Estimated cost · $"+report.estimated_total_cost_usd.toFixed(4),"sub"));
    root.append(scroll,save);
  });
};
let resizeTimer;
window.addEventListener("resize",() => {
  clearTimeout(resizeTimer); resizeTimer=setTimeout(() => {
    if (view==="overview") { drawArt(); if (currentChart) drawChart(currentChart); }
  },100);
});
load();
