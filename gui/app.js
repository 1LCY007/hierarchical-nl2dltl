const $ = id => document.getElementById(id);
function add(parent, tag, cls='', text='') {
  const el = document.createElement(tag);
  el.className = cls;
  el.textContent = text;
  parent.append(el);
  return el;
}
async function api(path, body) {
  const headers={};
  if($('sceneFile').value)headers['X-Scene']=encodeURIComponent($('sceneFile').value);
  const res = await fetch(path, body ? {
    method:'POST', headers:{...headers,'Content-Type':'application/json'}, body:JSON.stringify(body)
  } : {headers});
  const data = await res.json();
  if (!res.ok) throw Error(data.error || '请求失败');
  return data;
}
let busy=false, selected=-1, current, specification, last='';
function sync() {
  const custom=$('mode').value==='custom';
  const missing=custom && ['model','key','url'].some(k=>!$(k).value.trim());
  $('modelButton').textContent='模型配置 · '+(missing?'待填写':custom?$('model').value.trim():'DeepSeek Flash');
  $('run').disabled = busy || $('task').disabled || !$('task').value.trim() || missing;
  $('run').textContent=missing?'请先填写右上角模型配置':'开始翻译　→';
}
$('modelButton').onclick=()=>$('modelDialog').showModal();
$('modelClose').onclick=()=>$('modelDialog').close();
$('config').oninput=sync;
$('setup').oninput=sync;
$('mode').onchange=()=>{
  $('custom').hidden=$('mode').value!=='custom';
  $('key').value='';
  sync();
};
$('init').onclick=async()=>{
  $('sceneFile').disabled=$('init').disabled=true;
  try {
    const data=await api('/scene');
    $('init').textContent='✓ 已初始化';
    $('ready').hidden=false;
    $('summary').textContent=data.areas.length+' 个区域 · '+data.robots.length+' 台机器人 · '+data.skills.length+' 项技能';
    $('scene').textContent=(data.description?data.description+'　':'')+[data.areas,data.robots,data.skills].map(a=>a.join(' / ')).join('　·　');
    $('entry').setAttribute('aria-disabled','false');
    $('task').disabled=false;
    $('task').placeholder='输入任意任务，或选择上方示例';
    for(const {name,instruction} of data.examples) add($('examples'),'button','',name).onclick=()=>{
      $('task').value=instruction; sync(); $('task').focus();
    };
    $('task').value ||= data.task;
    sync();
  } catch(e){$('init').disabled=false;$('message').textContent='初始化失败 · '+e.message}
  finally{$('sceneFile').disabled=false}
};

let rows=[], bookRequest=0, memoryBook, activeBook;
function filter(){
  showEntries();
}
async function readBook(){
  const ticket=++bookRequest;
  $('memoryFilters').hidden=true;
  $('memStage').value=$('memStatus').value='';
  rows=[];activeBook=null;$('libActions').replaceChildren();
  $('count').textContent='';
  $('books').textContent='读取中…';
  $('search').value='';
  try {
    const data=await api('/book/'+$('book').value);
    if(ticket!==bookRequest)return;
    activeBook=data; rows=data.rows;
    filter();
  } catch(e){if(ticket===bookRequest)$('books').textContent=e.message}
}
function openLibrary(info,section){
  const memory=section==='记忆库';
  $('libraryTitle').textContent=section;
  $('libraryNote').textContent=memory?info.scene_id+' · 只检索本场景已发布的记忆。草稿和已撤回版本仅供审核。':
    section==='场景与示例'?info.scene_id+' · '+info.description:'跨场景通用规则与参考资料。场景先验和示例请在「场景与示例」中查看。';
  $('memoryOption').hidden=!memory;
  $('book').replaceChildren();
  info.books.forEach((label,i)=>{
    const group=label.includes('记忆')?'记忆库':info.sceneBooks.includes(label)?'场景与示例':'知识库';
    if(group===section)add($('book'),'option','',label).value=i;
  });
  $('library').showModal();
  readBook();
}
$('book').onchange=readBook;
$('search').oninput=filter;
$('close').onclick=()=>$('library').close();

function select(i,scroll=false){
  selected=i;
  document.querySelectorAll('[data-block]').forEach(el=>el.classList.toggle('selected',+el.dataset.block===i));
  document.querySelectorAll('.more').forEach((el,j)=>el.hidden=i!==j);
  document.querySelectorAll('.agent').forEach((el,j)=>{
    el.lastChild.textContent=i===j?'−':'+';
    el.setAttribute('aria-expanded',String(i===j));
  });
  if(scroll) document.querySelectorAll('.agent')[i]?.scrollIntoView({block:'center'});
}
function graph(blocks,edges){
  $('graph').replaceChildren();
  $('caption').textContent=edges.length?'点击连线查看原文依据':'没有已确认的先后依赖';
  const linked=new Set();
  function node(parent,i){
    const b=blocks[i], n=add(parent,'button','node');
    n.dataset.block=i;
    add(n,'span','',b.block_id+' · Group '+(i+1));
    add(n,'b','',b.description);
    n.onclick=()=>select(i,true);
  }
  for(const [index,edge] of edges.entries()){
    const a=blocks.findIndex(b=>b.block_id===edge.predecessor);
    const b=blocks.findIndex(b=>b.block_id===edge.successor);
    if(a<0||b<0)continue;
    linked.add(a);linked.add(b);
    const pair=add($('graph'),'div','paired');
    node(pair,a);
    const fs=edge.type==='finish_to_start';
    const link=add(pair,'button',fs?'link':'link ss');
    link.dataset.edge=String(index);
    add(link,'i');add(link,'span','',fs?'FS':'SS');add(link,'i');
    link.onclick=()=>{
      markEdges([link.dataset.edge]);
      $('evidence').hidden=false;
      $('evidence').textContent=edgeLabel(edge)+'　原文依据 “'+edge.evidence+'”';
    };
    node(pair,b);
  }
  blocks.forEach((_,i)=>{if(!linked.has(i))node($('graph'),i)});
}
function agent(b,i,result,expression){
  const row=add($('agents'),'button','agent');
  row.dataset.block=i;
  row.onclick=()=>select(selected===i?-1:i);
  add(row,'span','name','Group Agent '+(i+1));
  const label=add(row,'span');
  add(label,'small','',b.block_id);
  label.append(b.description);
  const body=add(row,'span','code');
  const live=current.activity?.[b.block_id];
  const stages=add(body,'span','stageLine');
  ['动作细化','时长估计','局部公式'].forEach((label,j)=>{
    const done=result?.status==='complete'||live?.stage>j+1;
    const now=busy&&!result&&live?.stage===j+1;
    add(stages,'span',done?'finished':now?'active':'',(done?'✓ ':now?'● ':'')+(j+1)+' '+label);
  });
  body.append(result?.formula || result?.status || (busy?'翻译中…':'未生成'));
  if(result?.reused_from)add(body,'small','','　沿用上次结果');
  add(row,'em','','+');
  const more=add($('agents'),'div','more');
  if(expression)add(more,'p','code','全局引用　'+expression);
  if(!result?.atoms){
    add(more,'pre','',result?JSON.stringify(result.review_request||result.error_type||result.status,null,2):'暂无动作');
    return;
  }
  add(more,'p','sub','1 步 = '+result.duration_assumptions.step_seconds+' 秒。持续步数 = 预计执行秒数 ÷ 每步秒数，向上取整。每个动作调用一次技能。');
  const table=add(more,'table');
  const tr=add(table,'tr');
  for(const title of ['命题','技能','对象','位置 / 目标','预计时长（秒）','持续步数'])add(tr,'th','',title);
  for(const [id,a] of Object.entries(result.atoms)){
    const line=add(table,'tr');
    line.dataset.atom=id;
    const duration=result.duration_assumptions?.durative_propositions?.find(d=>d.proposition_id===id);
    for(const value of [id,a.skill,a.object,[a.source_fixture,a.location,a.target].filter(Boolean).join(' → '),duration?.estimated_execution_time_s,duration?.duration_steps])
      add(line,'td','',value||'—');
  }
  const details=add(more,'details');
  add(details,'summary','sub','完整动作、时长依据与局部依赖');
  add(details,'pre','',JSON.stringify([result.atoms,result.duration_assumptions,result.relations],null,2));
}
function markEdges(keys){
  for(const link of document.querySelectorAll('[data-edge]'))
    link.classList.toggle('marked',keys.includes(link.dataset.edge));
}
function chopEdges(c,blocks,dependencies){
  const ids=new Map(blocks.map(b=>[c.block_map[b.block_id].expression,b.block_id]));
  const cuts=[];
  function walk(tree){
    if(tree.op==='ref')return [ids.get(tree.name)];
    const left=walk(tree.args[0]);
    const edges=[];
    if(tree.op==='CHOP')cuts.push(edges);
    const right=walk(tree.args[1]);
    for(const [key,e] of Object.entries(dependencies)){
      if(e.type==='finish_to_start'&&left.includes(e.predecessor)&&right.includes(e.successor))
        edges.push(key);
    }
    return left.concat(right);
  }
  walk(c.global_tree);
  return cuts;
}
function globalFormula(c,blocks){
  specification=c?.specification?.complete_specification||c?.candidate;
  $('save').disabled=$('copy').disabled=$('latex').disabled=!specification;
  $('expansion').hidden=!specification;
  $('defs').hidden=!specification;
  $('phi').replaceChildren();
  $('psi').replaceChildren();
  if(!specification){
    $('phi').textContent=busy?'等待局部公式完成…':c?.code==='unrepresented_dependencies'?
      '跨块依赖待审核，已保留各块局部公式。':'未生成全局公式 · '+(c?.code||'运行失败');
    return;
  }
  const {phi,Psi}=specification;
  const dependencies=current.global_dependencies.filter(e=>e.type!=='independent');
  const cuts=chopEdges(c,blocks,dependencies);
  $('expanded').textContent=phi.replace(/\b\w+\b/g,key=>Object.hasOwn(Psi,key)?'('+Psi[key]+')':key);
  function reference(el,key){
    const i=blocks.findIndex(b=>c.block_map[b.block_id]?.fragments.includes(key));
    if(i>=0){el.dataset.block=i;el.onclick=()=>select(i,true)}
  }
  for(const part of phi.split(/(\b\w+\b)/)){
    if(Object.hasOwn(Psi,part))reference(add($('phi'),'button','',part),part);
    else if(part==='CHOP'){
      const keys=cuts.shift();
      add($('phi'),'button','',part).onclick=()=>{
        markEdges(keys);
        $('evidence').hidden=false;
        $('evidence').textContent=keys.map(k=>edgeLabel(dependencies[k])).join(' · ');
        $('graph').scrollIntoView({block:'center'});
      };
    }
    else $('phi').append(part);
  }
  $('defsTitle').textContent='查看 Ψ 定义 · '+Object.keys(Psi).length+' 个任务块公式';
  for(const [k,v] of Object.entries(Psi)){
    const line=add($('psi'),'div','definition code');
    const el=add(line,'button','code',k);
    reference(el,k);
    line.append(' = ');
    for(const part of v.split(/(\b\w+\b)/)){
      const i=blocks.findIndex(b=>c.block_map[b.block_id].atoms.includes(part));
      if(i<0){line.append(part);continue}
      add(line,'button','atomLink',part).onclick=()=>{
        select(i);
        for(const tr of document.querySelectorAll('[data-atom]')){
          tr.classList.toggle('highlight',tr.dataset.atom===part);
          if(tr.dataset.atom===part)tr.scrollIntoView({block:'center'});
        }
      };
    }
  }
  $('save').textContent=c.candidate?'导出候选':'导出规约';
}
function render(s){
  current=s;
  const blocks=s.task_blocks||[], results=s.local_results, c=s.composition;
  const ok=c?.status==='composed';
  $('setup').hidden=true;
  $('out').hidden=false;
  $('back').disabled=busy;
  $('auditButton').disabled=busy||!s.record;
  $('auditButton').textContent=s.reviews?.length?'人工审核 · '+s.reviews.length+' 条':'人工审核';
  $('inputView').textContent=s.instruction;
  $('title').textContent=s.phase==='manager'?'Manager 正在分块…':busy?'并发翻译 · '+results.length+' / '+blocks.length:
    ok?'全局规约已生成':c?.candidate?'候选规约 · 待审核':'翻译未完成';
  const stats=[s.model];
  if(s.elapsed_seconds!=null)stats.push(s.elapsed_seconds.toFixed(1)+' s');
  if(s.totals?.api_calls!=null)stats.push(s.totals.api_calls+' 次调用');
  $('status').textContent=stats.join(' · ');
  $('status').classList.toggle('ok',ok);
  $('status').disabled=true;
  const issues=[s.storage_error,s.error_type,s.http_status,...(s.unresolved||[]),...(c?.review_reasons||[]),c?.detail,...(s.possible_duplicate_actions||[])].filter(Boolean);
  $('review').hidden=!issues.length;
  const reasons={cross_block_ss:'跨块 SS 只规定开始顺序，当前全局语法无法直接表达。',
    non_series_parallel_fs:'这些 FS 关系无法用每块一次的 AND 和 CHOP 表达，强行组合会增加先后约束。'};
  $('review').textContent=issues.map(x=>x.reason||reasons[x]|| (typeof x==='object'?JSON.stringify(x):x)).join(' · ');
  graph(blocks,Array.isArray(s.global_dependencies)?s.global_dependencies.filter(e=>e.type!=='independent'):[]);
  if(!blocks.length)$('caption').textContent=busy?'正在提取依赖':'未取得任务块';
  $('agents').replaceChildren();
  blocks.forEach((b,i)=>agent(b,i,results.find(r=>r.block_id===b.block_id),c?.block_map?.[b.block_id]?.expression));
  globalFormula(c,blocks);
  select(selected);
  if($('stats').open)showStats();
}
async function poll(){
  try {
    const s=await api('/state');
    busy=['manager','groups'].includes(s.phase);
    const marker=s.phase+':'+s.version+':'+s.local_results.length;
    if(marker!==last && s.phase!=='idle')render(s);
    else if(busy&&$('stats').open)showStats();
    last=marker;
    if(busy)setTimeout(poll,750);
    else sync();
  }catch(e){
    $('message').textContent=$('title').textContent='连接中断，请刷新查看当前任务 · '+e.message;
    $('back').disabled=false;
  }
}
async function submitRun(extra={}){
  busy=true;sync();
  const body={mode:$('mode').value,task:$('task').value,memory:$('memory').checked,...extra};
  if(body.mode==='custom')for(const k of ['model','url','key'])body[k]=$(k).value;
  $('key').value='';
  try {
    await api('/run',body);
    $('audit').close();
    last='';selected=-1;
    $('evidence').hidden=$('inputView').hidden=true;
    $('defs').open=$('expansion').open=false;
    $('message').textContent='每次翻译都会调用模型，可能产生费用。';
    poll();
  }catch(e){busy=false;sync();$('message').textContent=$('auditMsg').textContent=e.message}
};
$('run').onclick=()=>submitRun();
$('orig').onclick=()=>$('inputView').hidden=!$('inputView').hidden;
$('back').onclick=()=>{$('setup').hidden=false;$('out').hidden=true;sync()};
$('latex').onclick=async()=>{
  const commands={AND:'\\land ',OR:'\\lor ',CHOP:'\\mathbin{\\mathrm{CHOP}}',U:'\\mathbin{\\mathrm{U}}',
    not:'\\neg ',True:'\\top','<':'\\langle ','>':'\\rangle '};
  function math(text){
    return text.replace(/[<>]|\b[A-Za-z_]\w*/g,k=>{
      if(Object.hasOwn(commands,k))return commands[k];
      if(/^psi_\d+$/.test(k))return '\\psi_{'+k.slice(4)+'}';
      return '\\mathrm{'+k.replaceAll('_','\\_')+'}';
    });
  }
  const {phi,Psi}=specification;
  const lines=['\\varphi &= '+math(phi)];
  for(const [key,value] of Object.entries(Psi))lines.push(math(key)+' &= '+math(value));
  try{
    await navigator.clipboard.writeText('\\begin{aligned}\n'+lines.join(' \\\\\n')+'\n\\end{aligned}');
    $('latex').textContent='已复制';
  }catch{$('latex').textContent='复制失败'}
  setTimeout(()=>$('latex').textContent='复制 LaTeX',1500);
};
$('copy').onclick=async()=>{
  try{await navigator.clipboard.writeText(specification.phi);$('copy').textContent='已复制'}
  catch{$('copy').textContent='请手动复制'}
  setTimeout(()=>$('copy').textContent='复制 φ',1500);
};
$('save').onclick=()=>{
  const a=document.createElement('a');
  a.href=URL.createObjectURL(new Blob([JSON.stringify(current,null,2)],{type:'application/json'}));
  a.download='dLTL-'+current.composition.status+'.json';
  a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
};
function bindBooks(info){
  memoryBook=info.memoryBook;
  $('libraryButton').onclick=()=>openLibrary(info,'知识库');
  $('sceneButton').hidden=!info.sceneBooks.length;
  $('sceneButton').onclick=()=>openLibrary(info,'场景与示例');
  $('memoryButton').onclick=()=>openLibrary(info,'记忆库');
}
async function start(){
  const info=await api('/info');
  const picker=$('sceneFile');
  for(const name of info.scenes)add(picker,'option','',name).value=name;
  picker.value=info.selected;
  bindBooks(info);
  $('init').disabled=false;
  picker.onchange=async()=>{
    picker.disabled=$('init').disabled=$('sceneButton').disabled=true;
    $('task').value='';$('task').disabled=true;
    $('memory').checked=false;$('memory').onchange();
    $('memoryButton').disabled=true;
    $('entry').setAttribute('aria-disabled','true');
    $('ready').hidden=true;
    $('init').textContent='初始化环境';
    $('examples').replaceChildren();
    $('message').textContent='';
    sync();
    try{
      bindBooks(await api('/info'));
      $('init').disabled=$('memoryButton').disabled=$('sceneButton').disabled=false;
    }catch(e){$('message').textContent=e.message}
    finally{picker.disabled=false}
  };
  $('memory').onchange=()=>$('memoryButton').textContent=$('memory').checked?'记忆库 · 检索已开':'记忆库';
  if(!info.local){$('mode').options[0].disabled=true;$('mode').value='custom';$('mode').onchange()}
  sync();
  const s=await api('/state');
  async function selectRunScene(run){
    const file=run.scene_file||info.selected;
    if(!info.scenes.includes(file))throw Error('原运行的场景文件缺失。');
    if(file!==picker.value){picker.value=file;await picker.onchange()}
  }
  if(s.phase==='done'){
    const resume=add($('setup'),'button','btn','继续审核最近一次运行');
    resume.onclick=async()=>{
      const latest=await api('/state');
      try{await selectRunScene(latest)}catch(e){$('message').textContent=e.message;return}
      $('task').value=latest.instruction;
      if(latest.phase==='done')render(latest);else poll();
    };
  }
  if(['manager','groups'].includes(s.phase)){
    await selectRunScene(s);
    $('task').value=s.instruction;
    poll();
  }
}
start().catch(e=>$('message').textContent=e.message);
function edgeLabel(e){
  const a=e.predecessor, b=e.successor;
  return e.type==='finish_to_start'?a+' → '+b+' · FS · '+a+' 全部结束后，'+b+' 才能开始':
    a+' → '+b+' · SS · '+a+' 开始后，'+b+' 即可开始';
}
const seconds=v=>v==null?'—':v.toFixed(2)+' s';
function showStats(){
  const s=current, box=$('statsBody');
  const expanded=new Set([...box.querySelectorAll('details[open]')].map(el=>el.dataset.id));
  const top=$('stats').scrollTop;
  box.replaceChildren();
  function detail(id,title,content){
    const d=add(box,'details');
    d.dataset.id=id;
    d.open=expanded.has(id);
    add(d,'summary','',title);
    add(d,'pre','',JSON.stringify(content,null,2));
  }
  const live=s.activity||{};
  const manager=s.manager_usage;
  const results=s.local_results.filter(r=>!r.reused_from);
  const groups=Object.entries(live).map(([id,row])=>results.find(r=>r.block_id===id)?.metrics||row);
  const sum=k=>{
    if(s.totals)return s.totals[k]??'—';
    if(!manager)return '—';
    const values=[manager,...groups].map(g=>g[k]);
    return values.includes(null)?'—':values.reduce((a,v)=>a+(v||0),0);
  };
  const elapsed=busy?(Date.now()/1000-s.started):s.elapsed_seconds;
  add(box,'h3','',s.model+' · '+seconds(elapsed));
  add(box,'p','',sum('api_calls')+' 次 API 调用　'+sum('tool_calls')+' 次工具调用');
  add(box,'p','',sum('input_tokens')+' 输入 Token　'+sum('output_tokens')+' 输出 Token');
  add(box,'p','sub',busy?'运行中 · 已返回的 Token 计入统计':'仅统计本轮调用，复用的块不重复计费。');
  if(s.memory_enabled!==undefined){
    const lookups=Object.values(live).flatMap(a=>a.lookups||[]).filter(q=>q.name==='search_memory');
    const calls=[...(s.manager_memory?[s.manager_memory]:[]),...lookups.map(q=>q.result)];
    const hits=new Map(calls.flatMap(q=>(q.items||[]).map(x=>[x.id,x.payload])));
    add(box,'h3','','记忆检索 · '+(s.memory_enabled?'已开启':'未开启'));
    if(s.memory_enabled){
      add(box,'p','',calls.length+' 次查询，返回 '+hits.size+' 条不同记忆');
      for(const [id,row] of hits)
        detail('memory-'+id,(stages[row.stage??3]||'')+' · '+(row.title||id),row);
      add(box,'p','sub','检索记录表示模型获得了参考内容。是否采纳请对照动作和公式。');
    }
  }
  add(box,'h3','','Manager · '+(s.revised_block?'沿用分块':seconds(s.manager_seconds)));
  if(manager)add(box,'p','',manager.api_calls+' 次调用 · '+(manager.input_tokens??'—')+' 输入 / '+(manager.output_tokens??'—')+' 输出');
  if(s.manager_memory)detail('manager-memory','Manager 记忆检索 · '+(s.manager_memory.items?.length??0)+' 条',s.manager_memory);
  if(s.manager_knowledge?.length)detail('manager','分块规则与场景先验 · '+s.manager_knowledge.length,s.manager_knowledge);
  if(s.composition_seconds!=null)add(box,'p','sub','全局组合 '+(1000*s.composition_seconds).toFixed(1)+' ms');
  for(const b of s.task_blocks||[]){
    const id=b.block_id, r=s.local_results.find(v=>v.block_id===id), a=live[id];
    const m=r?.metrics||a;
    add(box,'h3','',id+' · '+(r?.reused_from?'沿用上次结果':seconds(m?.total_seconds)));
    if(!m||r?.reused_from)continue;
    add(box,'p','',m.api_calls+' 次 API · '+m.tool_calls+' 次工具 · '+(a?.retries||[]).reduce((t,n)=>t+n,0)+' 次重试');
    add(box,'p','sub',(m.input_tokens??'—')+' 输入 / '+(m.output_tokens??'—')+' 输出 Token');
    if(m.stage_seconds)add(box,'p','sub',m.stage_seconds.map((n,i)=>'S'+(i+1)+' '+seconds(n)).join('　'));
    (a?.lookups||[]).forEach((q,i)=>detail(id+'-'+i,'S'+q.stage+' · '+q.name+' · '+(q.result.items?.length!=null?q.result.items.length+' 条':q.result.status||'已返回'),q));
    if(!a?.lookups?.length)add(box,'p','sub','本轮暂无工具返回');
  }
  if(s.record)add(box,'p','sub',s.record);
  $('stats').scrollTop=top;
}
$('statsButton').onclick=()=>{$('stats').showModal();showStats()};
$('statsClose').onclick=()=>$('stats').close();

function auditFields(){
  const id=$('auditTarget').value||null;
  const block=current.task_blocks.find(b=>b.block_id===id);
  const input=block?block.description:current.instruction;
  const history=current.reviews.filter(row=>row.target===id);
  const lastReview=history.at(-1);
  $('score').value=lastReview?.score||'';
  $('decision').value=lastReview?.decision||'pending';
  $('comment').value=lastReview?.comment||'';
  $('revision').value=lastReview?.revision||input;
  $('revisionLabel').textContent=block?'修改任务块描述':'修改原始指令，补充已确认的信息';
  const context=reviewContext(id);
  $('auditSource').textContent=[input,context.公式,context.原因,context.组合反馈,
    ...(context.未完成块||[]).map(([blockId,reason])=>blockId+' · '+reason),
    ...Object.entries(context.动作||{}).map(([key,a])=>[a.proposition_id||key,a.skill,a.object,a.target||a.location].filter(Boolean).join(' '))
  ].filter(Boolean).join('\n');
  $('auditIssues').replaceChildren();
  if(!block)(current.unresolved||[]).forEach((issue,i)=>{
    const label=add($('auditIssues'),'label','',issue.reason);
    add(label,'p','sub',issue.evidence);
    const choice=add(label,'select');
    for(const [key,title] of [['pending','保留待审'],['confirm','确认此项'],['change','需修改指令']])
      add(choice,'option','',title).value=key;
    choice.value=lastReview?.issues[i]||'pending';
  });
  $('auditHint').textContent=(block?'只重跑这个 Group，沿用其他块及全局依赖。涉及跨块、物品范围或时长要求时请修改整项任务。':'重新生成将用修改后的指令重新分块并运行全部 Group。')+' 重跑只采用修订文本，可能产生费用。提炼记忆时可另行发送评分和意见。';
  $('auditRun').textContent=block?'保存并重跑 '+id:'保存并重跑全部';
  delete $('auditMsg').dataset.saved;
  $('auditMsg').textContent='';
  $('auditHistory').replaceChildren();
  const buttons=[];
  for(const item of history.reverse()){
    const d=add($('auditHistory'),'details');
    add(d,'summary','',new Date(item.timestamp).toLocaleString()+' · '+(item.score?item.score+' 分':'未评分')+' · '+[...$('decision').options].find(o=>o.value===item.decision).text);
    const btn=button(d,'预览记忆材料',()=>fromReview(item));
    buttons.push({item,btn});
    add(d,'pre','',item.comment+'\n'+item.revision);
  }
  $('toMemory').textContent='保存并预览记忆材料';
  const reset=()=>{$('toMemory').textContent='保存并预览记忆材料'};
  $('audit').oninput=reset;
  async function refreshLinks(){
    if(!buttons.length)return;
    const book=await api('/book/'+memoryBook);
    for(const {item,btn} of buttons){
      if(!btn.isConnected)return;
      const match=linkedMemory(book,item);
      if(!match)continue;
      btn.textContent=match.validation_status==='pending'?'继续审核记忆草稿':'查看已发布记忆';
      if(item===lastReview&&sameReview(item,auditData()))$('toMemory').textContent=btn.textContent;
    }
  }
  const refresh=()=>refreshLinks().catch(()=>{}); // Saving a review works even without the memory file.
  $('editor').onclose=()=>{if($('audit').open)refresh()};
  refresh();
}
$('auditButton').onclick=()=>{
  $('auditTarget').replaceChildren();
  add($('auditTarget'),'option','','整体任务').value='';
  for(const block of current.task_blocks)add($('auditTarget'),'option','',block.block_id+' · 单块').value=block.block_id;
  auditFields();
  $('audit').showModal();
};
$('auditTarget').onchange=auditFields;
$('auditClose').onclick=()=>$('audit').close();
$('auditModel').onclick=()=>$('modelDialog').showModal();
function auditData(){
  return {record:current.record,target:$('auditTarget').value||null,score:Number($('score').value)||null,
    decision:$('decision').value,comment:$('comment').value,revision:$('revision').value.trim(),
    issues:[...$('auditIssues').querySelectorAll('select')].map(el=>el.value)};
}
function sameReview(row,data){
  return row&&['target','score','decision','comment','revision','issues']
    .every(k=>JSON.stringify(row[k])===JSON.stringify(data[k]));
}
async function saveAudit(action){
  const run=action==='run';
  const msg=$('auditMsg');
  delete msg.dataset.saved;
  const data=auditData();
  if(!data.revision){msg.textContent='请填写任务内容。';return}
  if(data.decision==='accept'&&data.issues.some(v=>v!=='confirm')){msg.textContent='通过前请逐项确认，或将判断改为待确认。';return}
  if(run&&$('mode').value==='custom'&&['key','url','model'].some(k=>!$(k).value.trim())){
    msg.textContent='请先在右上角模型配置中补全本次密钥。';return;
  }
  const controls=$('audit').querySelectorAll('button,textarea,select');
  for(const el of controls)el.disabled=true;
  try{
    const last=current.reviews.findLast(r=>r.target===data.target);
    const reuse=action==='memory'&&sameReview(last,data);
    const row=reuse?last:await api('/review',data);
    if(!reuse)current.reviews.push(row);
    $('auditButton').textContent='人工审核 · '+current.reviews.length+' 条';
    if(!reuse)auditFields();
    msg.textContent='审核已保存'+(row.score?' · '+row.score+' 分':'');
    if(action==='memory')await fromReview(row);
    if(run){
      $('task').value=data.target?current.instruction:row.revision;
      await submitRun({parent:data.record,review_id:row.timestamp});
    }
  }catch(e){msg.textContent=e.message}
  finally{for(const el of controls)el.disabled=false}
}
$('auditSave').onclick=()=>saveAudit('save');
$('auditRun').onclick=()=>saveAudit('run');
$('toMemory').onclick=()=>saveAudit('memory');
