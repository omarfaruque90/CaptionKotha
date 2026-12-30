const $ = (id) => document.getElementById(id);
let templates = [];
let selectedTemplate = null;
let style = null;
let project = null;
let mediaFile = null;
let filter = "all";
let customFontFamily = "";

const demoCues = [
  {start:0,end:2.4,text:"আজকে আমরা বানাচ্ছি নিজের subtitle software",words:[["আজকে",0,.5],["আমরা",.5,.9],["বানাচ্ছি",.9,1.4],["নিজের",1.4,1.8],["subtitle",1.8,2.1],["software",2.1,2.4]].map(w=>({text:w[0],start:w[1],end:w[2]}))},
  {start:2.4,end:5,text:"নিজের font, নিজের template, সবার জন্য free",words:[["নিজের",2.4,2.9],["font,",2.9,3.4],["নিজের",3.4,3.9],["template,",3.9,4.4],["সবার",4.4,4.7],["জন্য",4.7,4.9],["free",4.9,5]].map(w=>({text:w[0],start:w[1],end:w[2]}))}
];

function setStatus(text){ $("status").textContent = text; }
async function api(path, options={}){
  const res = await fetch(path, options);
  const data = await res.json().catch(()=>({}));
  if(!res.ok) throw new Error(data.detail || "Kajta holo na");
  return data;
}
function escapeHtml(text){ return String(text).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c])); }

async function loadTemplates(){
  const data = await api("/api/templates");
  templates = data.templates;
  if(!selectedTemplate && templates.length) selectTemplate(templates[0], false);
  renderTemplates();
}
function renderTemplates(){
  const query = $("search").value.toLowerCase();
  const list = templates.filter(t => {
    const filterOk = filter==="all" || (filter==="official" && t.official) || t.visibility===filter;
    return filterOk && `${t.name} ${t.category} ${t.author}`.toLowerCase().includes(query);
  });
  $("templates").innerHTML = list.map(t => `
    <article class="template ${selectedTemplate?.id===t.id ? "selected":""}" data-id="${t.id}">
      <div class="templatePreview" style="font-family:'${escapeHtml(t.style.fontFamily)}';color:${t.style.primaryColor};font-size:${Math.min(30,t.style.fontSize*.55)}px">
        <span>আমার কথা <span style="color:${t.style.highlightColor}">subtitle</span> হয়ে যাবে</span>
      </div>
      <div class="templateMeta"><div><strong>${escapeHtml(t.name)}</strong><br><small>${escapeHtml(t.category)} · ${escapeHtml(t.author)}</small></div>
      <span class="pill">${t.official ? "Official" : t.visibility}</span></div>
    </article>`).join("") || "<p class='hint'>Template pawa jayni.</p>";
  document.querySelectorAll(".template").forEach(card => card.onclick = () => {
    selectTemplate(templates.find(t => t.id === card.dataset.id));
  });
  $("templateStrip").innerHTML = templates.map(t => `
    <button class="stripCard ${selectedTemplate?.id===t.id ? "selected":""}" data-strip="${t.id}">
      <span class="stripPreview" style="font-family:'${escapeHtml(t.style.fontFamily)}';color:${t.style.primaryColor}">আমার কথা <b style="color:${t.style.highlightColor}">subtitle</b></span>
      <small>${escapeHtml(t.name)}</small>
    </button>`).join("");
  document.querySelectorAll("[data-strip]").forEach(card => card.onclick = () => {
    selectTemplate(templates.find(t => t.id === card.dataset.strip));
    setStatus(`${selectedTemplate.name} template boshe geche.`);
  });
}
function selectTemplate(template, render=true){
  selectedTemplate = template;
  style = {...template.style};
  $("primaryColor").value = style.primaryColor;
  $("highlightColor").value = style.highlightColor;
  $("fontSize").value = style.fontSize;
  $("position").value = style.position;
  $("animation").value = style.animation;
  $("wordsPerCue").value = style.wordsPerCue;
  if(render) renderTemplates();
  updateSubtitle($("video").currentTime || 0);
}
function readStyleControls(){
  if(!style) return;
  style.primaryColor = $("primaryColor").value;
  style.highlightColor = $("highlightColor").value;
  style.fontSize = Number($("fontSize").value);
  style.position = $("position").value;
  style.animation = $("animation").value;
  style.wordsPerCue = Number($("wordsPerCue").value);
  updateSubtitle($("video").currentTime || 0);
}
["primaryColor","highlightColor","fontSize","position","animation","wordsPerCue"].forEach(id => $(id).addEventListener("input", readStyleControls));

function updateSubtitle(time){
  const box = $("subtitle");
  if(!style) return;
  const cues = project?.cues || demoCues;
  const cue = cues.find(c => time >= c.start && time <= c.end) || cues[0];
  if(!cue){ box.innerHTML=""; return; }
  box.className = `subtitle ${style.position}`;
  box.style.fontFamily = customFontFamily || style.fontFamily;
  box.style.fontSize = `${Math.max(22, style.fontSize * .72)}px`;
  box.style.color = style.primaryColor;
  const words = cue.words?.length ? cue.words : cue.text.split(/\s+/).map(text=>({text,start:cue.start,end:cue.end}));
  box.innerHTML = words.map(w => {
    const active = time >= w.start && time <= w.end && ["highlight","karaoke"].includes(style.animation);
    return `<span class="${active ? "active":""}" style="${active ? `color:${style.highlightColor}`:""}">${escapeHtml(w.text)}</span>`;
  }).join(" ");
}
$("video").addEventListener("timeupdate", e => updateSubtitle(e.target.currentTime));

$("mediaInput").addEventListener("change", e => {
  mediaFile = e.target.files[0];
  if(!mediaFile) return;
  const video = $("video");
  video.src = URL.createObjectURL(mediaFile);
  video.style.display = "block";
  $("empty").style.display = "none";
  video.muted = true;
  video.play().catch(()=>{});
  updateSubtitle(1);
  setStatus(`${mediaFile.name} preview cholche. Ebar Auto subtitle banau button chap dao.`);
});

$("startBtn").onclick = async () => {
  if(!mediaFile){ setStatus("Age video ba audio select koro."); return; }
  const form = new FormData();
  form.append("file", mediaFile);
  form.append("language", $("language").value);
  form.append("model", $("model").value);
  form.append("mode", $("mode").value);
  setStatus("Upload hochhe...");
  try{
    const data = await api("/api/projects", {method:"POST", body:form});
    project = data.project;
    pollProject();
  }catch(error){ setStatus(error.message); }
};
async function pollProject(){
  if(!project) return;
  try{
    const data = await api(`/api/projects/${project.id}`);
    project = data.project;
    setStatus(project.job?.message || project.status);
    if(project.status === "ready"){
      renderCues(); updateSubtitle(0);
      const langNames = {bn:"বাংলা", en:"English", hi:"Hindi"};
      setStatus(`Subtitle ready. Voice detect hoyeche: ${langNames[project.language] || project.language || "auto"}. Template choose kore export dao.`);
      return;
    }
    if(project.status === "error") return;
    setTimeout(pollProject, 2000);
  }catch(error){ setStatus(error.message); }
}
$("demoBtn").onclick = () => {
  project = {id:null,cues:demoCues,status:"demo"};
  renderCues(); updateSubtitle(1);
  setStatus("Demo subtitle dekhcho. Nijer video dile asol subtitle banbe.");
};
function renderCues(){
  const cues = project?.cues || [];
  $("cueList").innerHTML = cues.map((cue,i)=>`
    <div class="cue"><time>${cue.start.toFixed(1)}s - ${cue.end.toFixed(1)}s</time>
    <textarea data-cue="${i}" rows="2">${escapeHtml(cue.text)}</textarea></div>`).join("");
}
$("saveCues").onclick = async () => {
  if(!project?.cues) return;
  document.querySelectorAll("[data-cue]").forEach(area => {
    const cue = project.cues[Number(area.dataset.cue)];
    cue.text = area.value;
    cue.words = area.value.split(/\s+/).filter(Boolean).map((text,i,all)=>({
      text, start:cue.start + (cue.end-cue.start)*i/all.length,
      end:cue.start + (cue.end-cue.start)*(i+1)/all.length
    }));
  });
  if(project.id) await api(`/api/projects/${project.id}/cues`, {method:"PUT",headers:{"Content-Type":"application/json"},body:JSON.stringify({cues:project.cues})});
  updateSubtitle($("video").currentTime || 0);
  setStatus("Subtitle save hoyeche.");
};

$("fontInput").addEventListener("change", async e => {
  const file = e.target.files[0];
  if(!file) return;
  const form = new FormData(); form.append("file", file);
  try{
    const data = await api("/api/fonts", {method:"POST", body:form});
    await loadFonts();
    $("fontSelect").value = data.font.id;
    await applyFont(data.font);
    setStatus(`${data.font.family} font upload hoyeche, subtitle-e boshe geche.`);
  }catch(error){ setStatus(error.message); }
});
async function loadFonts(){
  const data = await api("/api/fonts");
  $("fontSelect").innerHTML = `<option value="">Template-er font</option>` +
    data.fonts.map(f=>`<option value="${f.id}">${escapeHtml(f.family)}</option>`).join("");
  $("fontSelect").dataset.fonts = JSON.stringify(data.fonts);
  for(const font of data.fonts){
    try{
      const face = new FontFace(font.family, `url(/api/fonts/${font.id}/file)`);
      await face.load(); document.fonts.add(face);
    }catch(error){ /* preview optional */ }
  }
  updateSubtitle($("video").currentTime || 1);
}
async function applyFont(font){
  if(!font){
    customFontFamily="";
    $("currentFont").textContent = `Ekhon use hochhe: ${style?.fontFamily || "Template-er font"}`;
    $("fontPreviewText").style.fontFamily = style?.fontFamily || "";
    updateSubtitle($("video").currentTime || 1);
    return;
  }
  const face = new FontFace(font.family, `url(/api/fonts/${font.id}/file)`);
  await face.load(); document.fonts.add(face);
  customFontFamily = font.family;
  $("currentFont").textContent = `Ekhon use hochhe: ${font.family}`;
  $("fontPreviewText").style.fontFamily = font.family;
  updateSubtitle($("video").currentTime || 1);
}
$("fontSelect").addEventListener("change", async e => {
  const fonts = JSON.parse(e.target.dataset.fonts || "[]");
  await applyFont(fonts.find(f=>f.id===e.target.value));
});

async function publishTemplate(visibility){
  readStyleControls();
  try{
    const data = await api("/api/templates", {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({
      name:$("templateName").value || "My Template",
      author:$("authorName").value || "Community",
      category:"Community", visibility, style
    })});
    await loadTemplates();
    selectTemplate(data.template);
    setStatus(data.message);
  }catch(error){ setStatus(error.message); }
}
$("publishBtn").onclick = () => publishTemplate("public");
$("privateBtn").onclick = () => publishTemplate("private");

document.querySelectorAll("[data-export]").forEach(button => button.onclick = async () => {
  if(!project?.id){ setStatus("Export-er jonno age nijer video diye subtitle banau."); return; }
  readStyleControls();
  setStatus("Export hochhe, video boro hole ektu somoy lagbe...");
  try{
    const data = await api(`/api/projects/${project.id}/export`, {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({
      templateId:selectedTemplate.id, fontId:$("fontSelect").value || null,
      format:button.dataset.export, style, musicVolume:Number($("musicVolume").value)/100
    })});
    const link = document.createElement("a");
    link.href = data.download; link.download = ""; link.click();
    setStatus("Export ready, download shuru hoyeche.");
  }catch(error){ setStatus(error.message); }
});

document.querySelectorAll("[data-filter]").forEach(button => button.onclick = () => {
  filter = button.dataset.filter;
  document.querySelectorAll("[data-filter]").forEach(b=>b.classList.toggle("active", b===button));
  renderTemplates();
});
$("search").addEventListener("input", renderTemplates);

let lipiFonts = [];
async function loadLipi(){
  try{
    const data = await api("/api/font-catalog");
    lipiFonts = data.fonts;
    renderLipi();
  }catch(error){ /* catalog optional */ }
}
function renderLipi(){
  const query = ($("lipiSearch").value || "").toLowerCase();
  const shown = lipiFonts.filter(f =>
    !query || f.name.toLowerCase().includes(query) || f.family.toLowerCase().includes(query) || f.designer.toLowerCase().includes(query)
  ).slice(0, 30);
  $("lipiList").innerHTML = shown.map(f => `
    <div class="lipiItem">
      <div><strong>${escapeHtml(f.name)}</strong><small>${escapeHtml(f.designer)}</small></div>
      <button class="small" data-lipi="${escapeHtml(f.downloadUrl)}" data-name="${escapeHtml(f.name)}">${f.installed ? "Install kora ache" : "Install"}</button>
    </div>`).join("") || "<small>Font paoa jayni.</small>";
  document.querySelectorAll("[data-lipi]").forEach(button => button.onclick = async () => {
    button.disabled = true; button.textContent = "Install hochhe...";
    try{
      const data = await api("/api/fonts/install", {method:"POST",headers:{"Content-Type":"application/json"},
        body:JSON.stringify({downloadUrl:button.dataset.lipi, name:button.dataset.name})});
      await loadFonts();
      $("fontSelect").value = data.font.id;
      await applyFont(data.font);
      button.textContent = "Install kora ache";
      setStatus(data.message);
    }catch(error){ button.disabled = false; button.textContent = "Install"; setStatus(error.message); }
  });
}
$("lipiSearch").addEventListener("input", renderLipi);

loadTemplates().then(()=>{ project={cues:demoCues}; renderCues(); updateSubtitle(1); });
loadFonts();
loadLipi();

$("musicVolume").addEventListener("input", event => {
  $("musicVolumeLabel").textContent = `${event.target.value}%`;
});
$("musicFile").addEventListener("change", async event => {
  const file = event.target.files[0];
  if(!file) return;
  if(!project?.id){ setStatus("Music add korte age video diye subtitle banau."); return; }
  const form = new FormData();
  form.append("file", file);
  try{
    const data = await api(`/api/projects/${project.id}/music`, {method:"POST", body:form});
    $("musicStatus").textContent = `${file.name} add hoyeche. MP4 export-e background music bajbe.`;
    setStatus(data.message);
  }catch(error){ setStatus(error.message); }
});
