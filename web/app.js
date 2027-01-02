"use strict";
const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];
// Each model is mapped to its provider's actual identifying mark.
const library=[
["deepseek","DeepSeek","深度求索","#294e9b","#dbe5f3","DeepSeek 鲸鱼标志","deepseek-color.svg"],
["doubao","豆包","Doubao","#755e76","#e4dced","豆包官方女孩头像","doubao-avatar.png"],
["qwen","千问","Qwen","#5437a7","#e4dff4","Qwen 品牌标志","qwen-color.svg"],
["seed","Seed","豆包 Seed Pro","#735d8f","#e8e0f0","豆包官方女孩头像","doubao-avatar.png"],
["minimax","MiniMax","MiniMax","#a13f58","#f1dce2","MiniMax 波形标志","minimax-color.svg"],
["kimi","Kimi","Moonshot","#243f5d","#dce5ed","Kimi K 字标志","kimi-color.svg"],
["glm","GLM","智谱 Z.ai","#273747","#d8e0e6","智谱 Z 形标志","zai.svg"],
["ernie","文心","ERNIE","#294a91","#dce7ed","文心品牌标志","wenxin-color.svg"],
["groq","Groq","极速推理","#af3e30","#f2dbcf","Groq 品牌标志","groq.svg"],
["openrouter","Gemini","OpenRouter / Gemini","#38697b","#dce8ed","Gemini 四角星标志","gemini-color.svg"],
["r1","DeepSeek R1","推理模型","#423f70","#e0e0f1","DeepSeek 鲸鱼标志","deepseek-color.svg"],
["nemotron","Nemotron","NVIDIA","#4e633d","#dfe8d3","NVIDIA 眼形标志","nvidia-color.svg"],
["nemotron_think","Nemotron Think","NVIDIA","#356657","#dbe7df","NVIDIA 眼形标志","nvidia-color.svg"],
["seedream","Seedream","豆包文生图","#7a6091","#e8e0f0","豆包官方女孩头像","doubao-avatar.png"]
].map(([id,name,sub,color,paper,art,icon],i)=>({id,name,sub,color,paper,art,icon,i,vision:["deepseek","doubao","qwen","seed","minimax","kimi","openrouter"].includes(id)}));
const chatModels=library.slice(0,13), byId=id=>library.find(m=>m.id===id);
let mode="single", focus=0, selection=["deepseek"], multiSelection=["deepseek"], roles={initial:"doubao",reviewers:["r1","seed"],judge:"minimax"},role="initial", files=[], busy=false, histories={}, stateResults={}, generation=0;
const deck=$("#deck"),catalog=$("#catalog"), results=$("#results"), prompt=$("#prompt");
function make(tag,cls,text){const e=document.createElement(tag);if(cls)e.className=cls;if(text!==undefined)e.textContent=text;return e}
function artStyle(el,m){el.style.setProperty("--color",m.color);el.style.setProperty("--card",m.paper)}
function brandIcon(m,cls="mini-art"){const el=make("img",cls);el.src="/web/assets/brands/"+m.icon;el.alt="";el.draggable=false;el.setAttribute("aria-hidden","true");el.onerror=()=>{el.hidden=true};return el}
function mini(m){return brandIcon(m)}
function activeIds(){return mode==="consult"?(role==="reviewers"?roles.reviewers:[roles[role]]):mode==="image"?["seedream"]:selection}
function focusModel(i, choose=false){focus=(i+chatModels.length)%chatModels.length;if(mode==="single"&&choose)selection=[chatModels[focus].id];render()}
function choose(id){if(busy||mode==="image")return;focus=chatModels.findIndex(m=>m.id===id);
 if(mode==="single")selection=[id];else if(mode==="multi"){selection=selection.includes(id)?selection.filter(x=>x!==id):[...selection,id]}else if(role==="reviewers"){roles.reviewers=roles.reviewers.includes(id)?roles.reviewers.filter(x=>x!==id):[...roles.reviewers,id]}else roles[role]=id;render()}
function createVolume(m){const b=make("button","volume");b.type="button";b.dataset.id=m.id;b.setAttribute("aria-label",m.name+" · "+m.art);artStyle(b,m);const cover=make("div","cover"), t=make("div","cover-top");t.append(make("span","",m.sub),make("span","","AI / "+String(m.i+1).padStart(2,"0")));const name=make("div","cover-name"), art=make("div","art");name.append(mini(m),make("span","cover-title",m.name));art.setAttribute("aria-hidden","true");art.append(brandIcon(m,"brand-emblem"));const end=make("div","cover-bottom");end.append(make("span","",m.sub),make("span","seal",m.name.slice(0,1)));cover.append(t,name,art,end);b.append(cover,make("span","spine",m.id.toUpperCase()),make("span","selected-mark","✓"));b.onclick=()=>choose(m.id);return b}
library.forEach(m=>deck.append(createVolume(m)));
chatModels.forEach((m,i)=>{const t=make("button","tick");t.type="button";t.title=m.name;t.setAttribute("aria-label","浏览 "+m.name);t.onclick=()=>{if(!busy)focusModel(i,true)};$("#ticks").append(t);
 const c=make("button","cat");c.type="button";c.dataset.id=m.id;c.append(mini(m),make("span","",m.name));c.onclick=()=>choose(m.id);catalog.append(c)});
function distance(i){let d=i-focus;let n=chatModels.length;return d>n/2?d-n:d< -n/2?d+n:d}
function render(){
 document.body.classList.toggle("image-mode",mode==="image");catalog.hidden=mode==="image";
 const active=activeIds(), narrow=innerWidth<=800, w=deck.clientWidth||1000;
 $$("#deck .volume").forEach((b,i)=>{let d=mode==="image"?0:distance(i), a=Math.abs(d), sign=Math.sign(d);b.hidden=mode==="image"?i!==13:(i===13||a>(narrow?2:6));
 const x=narrow?(a===0?0:sign*(w*.29+(a-1)*w*.20)):(a===0?0:sign*(Math.min(w*.153,190)+(a-1)*Math.min(w*.058,78)));
 b.style.setProperty("--x",x+"px");b.style.setProperty("--scale",a===0?1:Math.max(.39,.85-a*.085));b.style.setProperty("--turn",a===0?"-5deg":sign*-1*(narrow?43:66)+"deg");b.style.setProperty("--z",String(20-a));b.classList.toggle("focused-volume",a===0);b.setAttribute("aria-pressed",String(active.includes(library[i].id)));b.disabled=busy;b.setAttribute("aria-disabled",String(mode==="image"||busy));});
 const m=mode==="image"?library[13]:chatModels[focus];$("#modelName").replaceChildren(mini(m),make("span","",m.name));$("#modelMeta").textContent=(m.model||m.sub)+(m.vision?" · 支持图片":"")+(m.configured===false?" · 待配置 Key":"");
 $$("#ticks button").forEach((t,i)=>{t.classList.toggle("active",i===focus);t.classList.toggle("chosen",active.includes(chatModels[i].id));t.setAttribute("aria-current",i===focus?"true":"false");t.disabled=busy});
 $$(".cat").forEach(c=>{c.setAttribute("aria-pressed",String(active.includes(c.dataset.id)));c.disabled=busy});
 $(".rail-label").textContent="MODEL COLLECTION / "+String(focus+1).padStart(2,"0")+" — 13";
 $$(".nav").forEach(b=>{b.classList.toggle("active",b.dataset.mode===mode);b.setAttribute("aria-pressed",String(b.dataset.mode===mode));b.disabled=busy});
 const titles={single:["选择你的","思考伙伴。","每一种智能，都有自己的视角。","点击品牌图标，开启一场对话。","当前对话","点击图标切换模型","发送消息"],multi:["让不同视角","一起思考。","选择任意多个模型。","同一问题，并行获得各自答案。","多模型协作","点击图标可添加或移除","并行发送"],consult:["众智汇聚，","精益求精。","先作答，再审查，最后汇总。","选择角色，再点击相应模型。","会诊工作区","选择角色后点击模型","开始会诊"],image:["把想象","变成图像。","Seedream 文生图。","输入描述，生成并保存图片。","绘图工作区","Seedream","开始生成"]};const t=titles[mode];$("#heading").replaceChildren(document.createTextNode(t[0]),make("span","",t[1]));$("#introCopy").replaceChildren(document.createTextNode(t[2]),document.createElement("br"),document.createTextNode(t[3]));$("#workLabel").textContent=t[4];$("#selectionHint").textContent=t[5];$("#send").replaceChildren(document.createTextNode(busy?"处理中…":t[6]),make("span","","↗"));
 $("#roles").hidden=mode!=="consult";$$(".roles button").forEach(b=>{let r=b.dataset.role;b.classList.toggle("active",r===role);b.querySelector("strong").textContent=(r==="reviewers"?roles[r].map(id=>byId(id).name).join("、")||"未选择":byId(roles[r]).name);b.disabled=busy});
 $("#selected").replaceChildren();active.forEach(id=>{const m=byId(id), c=make("div","chip");c.append(mini(m),make("span","",m.name));if(mode==="multi"||(mode==="consult"&&role==="reviewers")){const x=make("button","","×");x.type="button";x.setAttribute("aria-label","移除 "+m.name);x.onclick=()=>choose(id);x.disabled=busy;c.append(x)}$("#selected").append(c)});if(!active.length)$("#selected").append(make("span","","请先选择模型"));
 $("#selectedLine").hidden=mode==="image";$("#attachLabel").hidden=mode==="image";$("#thinkLabel").hidden=mode!=="single";$("#imageOptions").hidden=mode!=="image";$("#sendHelp").textContent=mode==="image"?"输入画面描述 · 生成后自动保存至项目目录":"Enter 发送 · Shift + Enter 换行 · 支持粘贴图片";prompt.placeholder=mode==="image"?"描述你想创造的画面…":"今天想一起探索什么？";$("#send").disabled=busy;$("#new").disabled=busy;$("#prev").disabled=busy;$("#next").disabled=busy;
}
function setMode(next){if(busy||next===mode)return;if(mode==="multi")multiSelection=[...selection];stateResults[mode]=[...results.childNodes];results.replaceChildren(...(stateResults[next]||[]));mode=next;focus=next==="consult"?chatModels.findIndex(m=>m.id===roles[role==="reviewers"?"initial":role]):Math.max(0,chatModels.findIndex(m=>m.id===selection[0]));if(next==="single")selection=[selection[0]||"deepseek"];if(next==="multi"){selection=[...multiSelection];focus=Math.max(0,chatModels.findIndex(m=>m.id===selection[0]))}if(next==="image"){files=[];renderFiles();catalog.classList.add("compact");$("#all").setAttribute("aria-expanded","false")}$("#status").textContent="";render()}
$$(".nav").forEach(b=>b.onclick=()=>setMode(b.dataset.mode));
$("#prev").onclick=()=>focusModel(focus-1,true);$("#next").onclick=()=>focusModel(focus+1,true);$("#all").onclick=()=>{const expanded=!catalog.classList.toggle("compact");$("#all").setAttribute("aria-expanded",String(expanded));$("#all").textContent=expanded?"收起模型 ↑":"全部模型 ↗"};
$$(".roles button").forEach(b=>b.onclick=()=>{role=b.dataset.role;let id=activeIds()[0];if(id)focus=chatModels.findIndex(m=>m.id===id);render()});
deck.addEventListener("keydown",e=>{if(["ArrowLeft","ArrowRight"].includes(e.key)&&!busy&&mode!=="image"){e.preventDefault();focusModel(focus+(e.key==="ArrowRight"?1:-1),true);deck.querySelector('[data-id="'+chatModels[focus].id+'"]').focus()}});
window.addEventListener("resize",render);$("#new").onclick=()=>{if(busy)return;histories={};stateResults={};results.replaceChildren();files=[];renderFiles();prompt.value="";$("#status").textContent="已开启新会话";prompt.focus()};
function renderFiles(){$("#attachments").replaceChildren();files.forEach((f,i)=>{let a=make("div","attachment"),im=make("img");im.src=f.url;im.alt="待发送图片";let x=make("button","","×");x.type="button";x.onclick=()=>{files.splice(i,1);renderFiles()};x.setAttribute("aria-label","移除图片");a.append(im,make("span","",f.name),x);$("#attachments").append(a)})}
async function addFiles(list){if(busy||mode==="image")return;for(const f of list){if(files.length>=4){$("#status").textContent="最多添加 4 张图片";break}if(!["image/png","image/jpeg","image/webp","image/gif"].includes(f.type)||f.size>10*1024*1024){$("#status").textContent="仅支持 10MB 以内的 PNG/JPEG/WebP/GIF";continue}const url=await new Promise((res,rej)=>{const r=new FileReader();r.onload=()=>res(r.result);r.onerror=rej;r.readAsDataURL(f)});files.push({url,name:f.name||"粘贴图片"})}renderFiles()}
$("#file").onchange=e=>{addFiles([...e.target.files]);e.target.value=""};prompt.addEventListener("paste",e=>{const im=[...e.clipboardData.items].filter(x=>x.kind==="file"&&x.type.startsWith("image/")).map(x=>x.getAsFile());if(im.length){e.preventDefault();addFiles(im)}});$("#composer").addEventListener("dragover",e=>e.preventDefault());$("#composer").addEventListener("drop",e=>{e.preventDefault();addFiles([...e.dataTransfer.files])});
function card(m,group,stage=""){const c=make("article","answer"+(stage==="最终答案"?" final":""));const h=make("header");h.append(mini(m),make("strong","",(stage?stage+" · ":"")+m.name),make("small","","请求中"));const b=make("div","answer-body loading","正在等待模型回复…"), copy=make("button","copy","复制回复");copy.type="button";copy.hidden=true;copy.onclick=async()=>{try{await navigator.clipboard.writeText(b.textContent);copy.textContent="已复制"}catch{copy.textContent="请手动选择文本复制"}};c.append(h,b,copy);group.append(c);return {c,b,h,copy}}
function group(){const g=make("div","answer-group");results.append(g);return g}
async function request(path,data){const r=await fetch(path,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)});const obj=await r.json();if(!r.ok)throw new Error(typeof obj.detail==="string"?obj.detail:"请求参数错误");return obj}
async function modelCall(id,text,pictures,g,stage="",history=[]){const m=byId(id), c=card(m,g,stage);try{if(pictures.length&&!m.vision)throw new Error("当前模型不支持图片输入，已跳过。");const ret=await request("/api/chat",{model:id,prompt:text,images:pictures,history,show_thinking:mode==="single"&&$("#think").checked});c.b.textContent=ret.answer;c.h.querySelector("small").textContent=ret.seconds+" s";c.copy.hidden=false;return {ok:true,answer:ret.answer}}catch(e){c.b.textContent=e.message;c.b.classList.add("error");c.h.querySelector("small").textContent="未完成";return {ok:false,answer:e.message}}finally{c.b.classList.remove("loading")}}
prompt.addEventListener("keydown",e=>{if(e.key==="Enter"&&!e.shiftKey&&!e.isComposing){e.preventDefault();$("#composer").requestSubmit()}});
$("#composer").onsubmit=async e=>{e.preventDefault();if(busy)return;const q=prompt.value.trim(), pics=files.map(f=>f.url);if(!q&&(!pics.length||mode==="image")){$("#status").textContent="请先输入内容";return}const ids=activeIds();if(!ids.length&&mode!=="consult"){$("#status").textContent="至少选择一个模型";return}busy=true;$("#status").textContent="正在处理请求…";render();const question=q||"请分析这张图片并回答。";results.append(make("div","question",question+(pics.length?" · "+pics.length+" 张图片":"")));prompt.value="";files=[];renderFiles();let succ=0;
 try{
 if(mode==="single"){let id=ids[0],h=histories[id]||[];let r=await modelCall(id,question,pics,group(),"",h);if(r.ok){histories[id]=[...h,{role:"user",content:question,images:pics},{role:"assistant",content:r.answer}].slice(-100);succ++}}
 else if(mode==="multi"){const g=group();const r=await Promise.all(ids.map(id=>modelCall(id,question,pics,g)));succ=r.filter(x=>x.ok).length}
 else if(mode==="consult"){const draft=await modelCall(roles.initial,question,pics,group(),"初答");if(!draft.ok)throw new Error("初答未完成，已停止会诊，请检查模型或 Key。");const reviewPrompt="请严格审查下列问题和初答，指出错误或遗漏，给出更好的答案；如果正确请明确说明。\n【问题】"+question+"\n【初答】"+draft.answer;
 let reviews=[];if(roles.reviewers.length){$("#status").textContent="正在并行审查…";const g=group();reviews=await Promise.all(roles.reviewers.map(id=>modelCall(id,reviewPrompt,pics,g,"审查")))}
 $("#status").textContent="正在汇总最终答案…";const verdict=await modelCall(roles.judge,"你是主审专家。根据问题、初答和有效审查意见，输出完整准确的最终答案。\n【问题】"+question+"\n【初答】"+draft.answer+"\n【审查意见】"+reviews.filter(x=>x.ok).map(x=>x.answer).join("\n\n"),pics,group(),"最终答案");succ=verdict.ok?1:0;}
 else{const c=make("article","answer");c.append(make("div","loading","Seedream 正在绘制…"));results.append(c);try{const r=await request("/api/image",{prompt:question,size:$("#size").value,watermark:$("#watermark").checked});const img=make("img","result-image");img.src=r.url;img.alt=question;const a=make("a","download","下载图片");a.href=r.url;a.download=r.filename;c.replaceChildren(make("div","","已生成 · "+(r.size||$("#size").value)+" · "+r.tokens+" tokens"),img,a);succ++}catch(err){c.replaceChildren(make("div","answer-body error",err.message))}}
 $("#status").textContent=succ?"完成 · "+succ+" 个有效结果":"调用未成功，请查看提示";
 }catch(err){$("#status").textContent=err.message;results.append(make("p","answer-body error",err.message))}finally{busy=false;render();results.lastElementChild?.scrollIntoView({block:"nearest",behavior:matchMedia("(prefers-reduced-motion: reduce)").matches?"instant":"smooth"});prompt.focus({preventScroll:true})}
};
fetch("/api/models").then(r=>r.json()).then(data=>{data.forEach(v=>Object.assign(byId(v.id)||{},v));render()}).catch(()=>{$("#status").textContent="无法获取模型配置，请检查本地服务"});render();
