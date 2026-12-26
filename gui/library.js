const stages=['Manager 分块与依赖','阶段 1 · 动作细化','阶段 2 · 时长参考','阶段 3 · 局部公式'];
const fmt=v=>typeof v==='string'?v:JSON.stringify(v,null,2);
const editor=$('editor'), body=$('editBody'), actions=$('editBtns'), msg=$('editMsg');
stages.forEach((stage,index)=>add($('memStage'),'option','',stage).value=index);
$('memStage').onchange=$('memStatus').onchange=showEntries;
function button(box,title,handler,main=false){
  const b=add(box,'button',main?'btn main':'btn',title);
  b.onclick=async()=>{
    b.disabled=true;
    try{await handler()}catch(e){if(editor.open){delete msg.dataset.saved;msg.textContent=e.message;msg.scrollIntoView({block:'nearest'})}else alert(e.message)}
    finally{b.disabled=false}
  };
  return b;
}
function begin(title){
  delete msg.dataset.saved;
  $('editTitle').textContent=title;
  body.classList.remove('memoryFields');body.replaceChildren();actions.replaceChildren();msg.textContent='';
  if(!editor.open)editor.showModal();
  editor.scrollTop=0;
}
$('editClose').onclick=()=>editor.close();
function field(label,value='',tag='textarea'){
  const wrap=add(body,'label','',label), el=add(wrap,tag);
  el.value=value;
  return el;
}
function showEntries(){
  const box=$('books'), bar=$('libActions');
  box.replaceChildren();bar.replaceChildren();
  if(!activeBook)return;
  const memory=activeBook.memory;
  $('memoryFilters').hidden=!memory;
  if(memory){
    button(bar,'＋ 手动新增',()=>memoryForm(activeBook),true);
    button(bar,'历史任务 / 人工提醒 → 总结',()=>collect());
    button(bar,'试查已发布记忆',()=>lookupMemory());
  }
  const statusFilter=$('memStatus').value, stageFilter=$('memStage').value;
  const query=$('search').value.toLowerCase();
  const matches=rows.filter(v=>{
    if(memory&&statusFilter&&v.validation_status!==statusFilter)return false;
    if(memory&&stageFilter&&String(v.stage??3)!==stageFilter)return false;
    return fmt(v).toLowerCase().includes(query);
  });
  $('count').textContent=matches.length+' / '+rows.length;
  if(activeBook.durationChoices){
    const book=activeBook;
    button(bar,'＋ 新增参考时长',()=>durationForm(book),true);
    add(bar,'span','sub','保存后，Group 阶段 2 会按技能和对象查询。用户指定的时长优先。');
    const table=add(box,'table','durationTable');
    const head=add(add(table,'thead'),'tr');
    for(const text of ['技能','物品 / 区域','参考秒数','操作'])add(head,'th','',text);
    const list=add(table,'tbody');
    for(const v of matches){
      const row=add(list,'tr');
      for(const value of [v.skill,v.object,v.seconds])add(row,'td','',value);
      button(add(row,'td'),'修改',()=>durationForm(book,v));
    }
    if(!matches.length)add(box,'p','sub',rows.length?'无匹配内容':'暂无参考时间，可新增一条。');
    box.scrollTop=0;
    return;
  }
  if(!matches.length)add(box,'p','sub',rows.length?'无匹配内容':'暂无条目');
  for(const v of matches){
    const a=add(box,'article'), line=add(a,'div','between');
    add(line,'b','',v.title||v.name||v.skill||v.id||activeBook.file);
    const buttons=add(line,'div','row');
    if(memory){
      const status={pending:'草稿',human_approved:'已发布',withdrawn:'已撤回'}[v.validation_status];
      const meta=add(a,'div','meta');
      add(meta,'span','tag',status+' · '+stages[v.stage??3]);
      add(meta,'span','','　'+v.source_run);
      if(v.conditions)add(a,'p','sub','适用条件　'+v.conditions);
      add(a,'p','',v.content);
      if(v.exceptions)add(a,'p','sub','例外　'+v.exceptions);
      button(buttons,'重新提炼',()=>collect(fmt({适用阶段:stages[v.stage??3],标题:v.title,关键词:v.keywords,适用条件:v.conditions,做法:v.content,例外:v.exceptions}),v.id,'',v,activeBook.version));
      if(status==='已发布')button(buttons,'试查',()=>lookupMemory(v));
      button(buttons,status==='草稿'?'编辑与发布':'修订',()=>memoryForm(activeBook,v));
      if(status!=='已撤回')button(buttons,status==='草稿'?'弃用':'撤回',async()=>{
        if(confirm('确认停用这条记忆？历史版本仍会保留。')){
          await api('/change',{op:'withdraw',file:activeBook.file,id:v.id,version:activeBook.version});
          await readBook();
        }
      });
    }else{
      if(activeBook.editableFields[v.id]?.length)button(buttons,'编辑知识',()=>editKnowledge(activeBook,v));
      button(buttons,'提炼记忆',()=>collect(fmt(v),activeBook.file+' '+(v.id||'')));
      add(a,'p','sub',v.description||v.instruction||v.meaning||v.conditions||v.correction||v.guidance||v.core?.slice(0,100)||v.object||'');
    }
    const d=add(a,'details');add(d,'summary','','完整条目');add(d,'pre','',fmt(v));
  }
  box.scrollTop=0;
}
function lookupMemory(v={}){
  begin('试查已发布记忆');
  add(body,'p','sub','使用与翻译时相同的检索工具，最多返回三条。仅在本机查询，不调用模型，不改变下次运行的设置。');
  const stage=field('查询范围','','select');
  stages.forEach((title,i)=>add(stage,'option','',title).value=i);
  stage.value=v.stage??($('memStage').value||1);
  const query=field('查询词或任务描述',v.keywords||$('search').value,'input');
  query.placeholder='例如 clean table，或中文短语';
  const results=add(body,'div','memoryResults');
  async function search(){
    results.replaceChildren();
    msg.textContent='';
    if(!query.value.trim())throw Error('请输入查询内容。');
    const req={stage:Number(stage.value),query:query.value.trim()};
    const data=await api('/memory-preview',req);
    if(Number(stage.value)!==req.stage||query.value.trim()!==req.query)return;
    add(results,'p','sub',data.items.length?'以下内容可提供给模型。':'没有命中。请检查适用阶段、关键词和发布状态。');
    for(const {id,payload} of data.items){
      const item=add(results,'article');
      add(item,'b','',payload.title||id);
      add(item,'p','sub',id+'　'+(payload.keywords||''));
      if(payload.conditions)add(item,'p','','适用条件　'+payload.conditions);
      add(item,'p','','建议做法　'+payload.content);
      if(payload.exceptions)add(item,'p','','例外　'+payload.exceptions);
    }
  }
  stage.onchange=query.oninput=()=>results.replaceChildren();
  const run=button(actions,'本地查询',search,true);
  query.onkeydown=e=>{if(e.key==='Enter'&&!e.isComposing)run.click()};
  if(query.value)run.click();else query.focus();
}
async function saveEntry(book,id,op,data){
  for(const b of actions.children)b.disabled=true;
  try{
    await api('/change',{file:book.file,version:book.version,id,op,data});
    editor.close();
    if($('library').open)await readBook();
    const text=op==='duration'?data.skill+' · '+data.object+' 已保存为 '+data.seconds+' 秒。下次翻译或重跑该块时生效。':
      op==='edit'?'知识已更新，原文件已备份。':op==='publish'?'已发布。启用记忆检索后，对应阶段可查询。':'草稿已保存，请在记忆库中审核后发布。';
    if($('library').open)$('libraryNote').textContent=text;
    else {
      $('auditMsg').dataset.saved='true';
      $('auditMsg').textContent=text;
    }
  }finally{for(const b of actions.children)b.disabled=false}
}
function durationForm(book,v){
  begin(v?'修改参考时长':'新增参考时长');
  const choices=book.durationChoices;
  const skill=field('技能','','select'), object=field('物品 / 区域','','select');
  for(const k of Object.keys(choices))add(skill,'option','',k).value=k;
  function showObjects(){
    object.replaceChildren();
    for(const k of choices[skill.value]||[])add(object,'option','',k).value=k;
  }
  if(v)skill.value=v.skill;
  skill.onchange=showObjects;
  showObjects();
  if(v)object.value=v.object;
  const seconds=field('参考时间（秒）',v?.seconds??'','input');
  seconds.type='number';seconds.step='any';seconds.min='0';
  seconds.focus();
  button(actions,'保存并供 Agent 使用',()=>{
    const t=seconds.valueAsNumber;
    if(!skill.value||!object.value||!Number.isFinite(t)||t<=0)throw Error('请选择技能和对象，填写大于零的秒数。');
    return saveEntry(book,v?book.rows.indexOf(v):null,'duration',{skill:skill.value,object:object.value,seconds:t});
  },true);
}
function editKnowledge(book,v){
  begin('编辑知识 · '+v.id);
  add(body,'p','sub',book.file.endsWith('/examples.jsonl')?'输入示例用于填写任务，修改不会授予审核资格。':'保存后供后续运行读取。标识与来源锁定，原文件会自动备份。');
  const edits=[];
  for(const k of book.editableFields[v.id]){
    const x=v[k];
    const labels={core:'分块核心规则',guidance:'分块建议',tags:'检索标签',name:'任务名称',keywords:'关键词',actions:'参考动作',skills:'相关技能',conditions:'适用条件',dependencies:'依赖',omission:'易遗漏项',redundancy:'冗余动作',adapt:'调整建议',meaning:'含义',objects:'适用对象',required:'必填参数',optional:'可选参数',aliases:'别名',errors:'常见错误',distinction:'相近技能区别',trigger:'触发条件',correction:'修正建议',related:'关联资料',object:'操作对象',object_type:'对象类型',local_formula:'局部公式',necessary:'必要动作',exclude:'排除项'};
    const sceneLabels={description:'场景先验描述',instruction:'示例指令'};
    const f=field((labels[k]||sceneLabels[k]||k)+(Array.isArray(x)?'（JSON 数组）':''),fmt(x));
    if(f.value.length>250)f.style.height='230px';
    edits.push([k,f]);
  }
  function edited(){
    const data={...v};
    for(const [k,f] of edits)data[k]=typeof v[k]==='string'?f.value:JSON.parse(f.value);
    return data;
  }
  button(actions,'保存知识修改',()=>saveEntry(book,v.id,'edit',edited()),true);
  button(actions,'提炼当前内容（不保存修改）',()=>collect(fmt(edited()),book.file+' '+v.id+' 编辑预览'));
}
function memoryForm(book,v={},source='',generated=null){
  begin(v.review_ref?'审核记忆草稿':generated?'检查模型总结':v.id?'修订记忆':'手动新增记忆');
  if(v.review_ref){
    const ref=v.review_ref;
    const original=current?.record===ref.record&&current.reviews.find(r=>r.timestamp===ref.timestamp);
    if(original){
      const details=add(body,'details');
      add(details,'summary','', '查看原审核 · '+(ref.target||'整体任务'));
      add(details,'pre','',[original.comment,original.revision].filter(Boolean).join('\n'));
    }
  }
  add(body,'p','sub',generated?generated.model+' · '+generated.tokens+' Token · 请核实适用范围与例外。':'保存草稿不影响已发布版本。发布修订后旧版本停止检索。');
  const data=generated||v;
  body.classList.add('memoryFields');
  const stage=field('适用阶段','','select');
  stages.forEach((n,i)=>add(stage,'option','',n).value=i);
  stage.value=data.stage??(v.id?3:1);
  const inputs={};
  for(const [k,label] of Object.entries({title:'记忆名称',keywords:'检索关键词（空格分隔，建议含英文技能、物品名）',conditions:'何时适用',content:'建议做法（保留技能或物品关键词）',exceptions:'例外情况',source_run:'来源',reviewer:'审核人（发布时填写）'})){
    inputs[k]=field(label,k==='source_run'?source||v.source_run||'手动录入':k==='reviewer'?'':data[k]||'',['title','keywords','source_run','reviewer'].includes(k)?'input':'textarea');
  }
  for(const key of ['keywords','conditions','content','exceptions'])inputs[key].parentElement.className='full';
  inputs.exceptions.placeholder='Unspecified';
  function save(op){
    const obj={stage:Number(stage.value)};
    for(const [k,f] of Object.entries(inputs))obj[k]=f.value.trim();
    if(op==='publish'&&!obj.reviewer)throw Error('请填写审核人。');
    return saveEntry(book,v.id,op,obj);
  }
  button(actions,'保存草稿',()=>save('draft'));
  button(actions,'让模型整理',()=>{
    const material={适用阶段:stages[stage.value],标题:inputs.title.value,关键词:inputs.keywords.value,适用条件:inputs.conditions.value,例外:inputs.exceptions.value};
    return collect(fmt(material),inputs.source_run.value||'手动录入',inputs.content.value,v,book.version);
  });
  button(actions,'审核通过并发布',()=>save('publish'),true);
}
async function collect(value='',origin='人工提醒',advice='',base={},version,review=null){
  const book=review?.book||await api('/book/'+memoryBook);
  if(base.id&&book.version!==version)throw Error('记忆已更新，请重新打开该条目。');
  begin(review?'预览审核材料':'从已有内容提炼记忆');
  add(body,'p','sub',review?'审核已保存。请核对下方意见和材料，可删去敏感信息。Agent 只生成一条英文草稿，原任务和公式保持不变。':
    '可粘贴对话或追加本场景记录。仅发送人工提醒和参考材料，请先移除敏感内容。模型将用英文总结。');
  if(base.id)add(body,'p','sub',base.validation_status==='pending'?'保存会更新当前草稿。':base.validation_status==='human_approved'?'发布修订草稿后，原记忆才会停用。':'已撤回的记忆将另存为新草稿。');
  const reminder=field(review?'审核意见与纠正建议':'人工提醒（优先总结，可单独填写）',advice);
  reminder.id='reminder';
  reminder.placeholder='例如：如果前一块已清洁同一张茶几，且用户没要求再清洁，布置桌面时请省略 clean。';
  const material=field(review?'将发送的任务与审核信息':'参考材料（可选，可编辑后发送）',value);
  material.id='material';
  material.placeholder='选择一条历史任务，追加所需片段，或粘贴原有内容。';
  const source=field('本地来源标记',origin,'input');
  if(review)source.readOnly=true;
  const config=add(body,'p','sub');
  const refresh=()=>config.textContent=$('modelButton').textContent+' · 使用 Group 模型，调用一次可能产生费用。';
  refresh();
  button(actions,'模型配置',()=>{$('modelDialog').addEventListener('close',refresh,{once:true});$('modelDialog').showModal()});
  if(!review)button(actions,'直接手写',()=>memoryForm(book,{...base,content:reminder.value||base.content||material.value},source.value));
  button(actions,review?'交给 Agent 生成记忆草稿':'发送并保存为草稿',async()=>{
    const req={mode:$('mode').value,review_ref:review?.ref,material:material.value.trim(),reminder:reminder.value.trim()};
    if((!req.material&&!req.reminder)||req.material.length>12000||req.reminder.length>2000)throw Error('请输入提醒或材料，提醒限 2000 字，材料限 12000 字。');
    const token=source.value.trim();
    if(!token||token.length>240)throw Error('请将来源标记控制在 1 至 240 字以内。');
    if((await api('/book/'+memoryBook)).version!==book.version)throw Error('记忆库已更新，请重新打开。尚未调用模型。');
    if(req.mode==='custom')for(const k of ['model','url','key']){
      req[k]=$(k).value;if(!req[k].trim())throw Error('请先补全模型配置。');
    }
    if(req.mode==='custom'){$('key').value='';sync()}
    msg.textContent='模型正在提炼经验…';
    for(const f of editor.querySelectorAll('textarea,input,button,select'))f.disabled=true;
    editor.oncancel=e=>e.preventDefault();
    try{
      const result=await api('/summarize',req);
      const sourceLabel=token+' · '+result.model;
      try{
        const stored=await api('/change',{file:book.file,version:book.version,id:base.id,op:'draft',review_ref:review?.ref,data:{...result,source_run:sourceLabel}});
        if($('library').open)await readBook();
        memoryForm({...book,version:stored.version},stored.draft,sourceLabel,result);
        if(review){
          $('auditMsg').dataset.saved='true';
          $('auditMsg').textContent='草稿已保存。可从本条审核或记忆库继续编辑和发布。';
        }
        msg.dataset.saved='true';
        msg.textContent='草稿已保存，可修改后发布，也可稍后在记忆库继续审核。';
      }catch(e){
        if(review)throw Error('审核已保存，草稿未保存。'+e.message);
        memoryForm(book,base,sourceLabel,result);
        msg.textContent='总结完成，草稿未保存。'+e.message;
      }
    }finally{
      editor.oncancel=null;
      for(const f of editor.querySelectorAll('textarea,input,button,select'))f.disabled=false;
    }
  },true);
  if(!review)await appendHistory(material,source,reminder);
}

async function appendHistory(material,source,reminder){
  const line=add(body,'div','row'), runs=add(line,'select'), parts=add(line,'select');
  material.parentElement.before(line);
  runs.style.maxWidth='260px';runs.setAttribute('aria-label','历史任务');
  add(runs,'option','','选择历史任务').value='';
  let history={};
  runs.onchange=async()=>{
    const id=runs.value;
    parts.replaceChildren();history={};hint.textContent='';
    if(!id)return;
    try{
      const r=await api('/history',{id});if(runs.value!==id)return;
      history=r;
      for(const key of Object.keys(r))add(parts,'option','',key+(r[key]?.description?' · '+r[key].description.slice(0,42):'')).value=key;
      hint.textContent=String(r['原始指令']).slice(0,160);
    }catch(e){msg.textContent=e.message}
  };
  button(line,'追加所选内容',()=>{
    if(!parts.value)return;
    const name=runs.value+' '+parts.value;
    if(history[parts.value]?.comment&&!reminder.value.trim())reminder.value=history[parts.value].comment;
    material.value+=(material.value?'\n':'')+parts.value+'\n'+fmt(history[parts.value]);
    source.value=source.value==='人工提醒'?name:source.value+' / '+name;
    material.scrollTop=material.scrollHeight;
  });
  const hint=add(body,'p','sub','');
  line.after(hint);
  for(const r of await api('/history',{}))add(runs,'option','',r.label).value=r.id;
}
function reviewContext(id){
  const issue=r=>r.feedback?.detail||r.reason||r.feedback?.code||r.status;
  if(!id)return {公式:specification?.phi||'未生成全局公式',局部公式:specification?.Psi,
    跨块依赖:current.global_dependencies,未决项:current.unresolved,
    组合反馈:current.composition?.detail,未完成块:current.local_results.filter(r=>!r.formula).map(r=>[r.block_id,issue(r)])};
  const r=current.local_results.find(x=>x.block_id===id);
  if(!r)return {公式:'未生成局部公式'};
  const a=r.review_request?.local_analysis;
  return {任务块:current.task_blocks.find(b=>b.block_id===id)?.description,
    公式:r.formula||'未生成局部公式',原因:r.formula?undefined:issue(r),错误码:r.feedback?.code,
    动作:r.atoms||a?.actions,关系:r.relations||a?.relations,
    时长:r.duration_assumptions?.durative_propositions?.map(({proposition_id,duration_steps,estimated_execution_time_s,source})=>({proposition_id,duration_steps,estimated_execution_time_s,source}))};
}
function linkedMemory(book,row){
  return book.rows.find(v=>v.validation_status!=='withdrawn'&&v.review_ref?.record===current.record
    &&v.review_ref.timestamp===row.timestamp&&v.review_ref.target===row.target);
}

async function fromReview(row){
  const book=await api('/book/'+memoryBook);
  const existing=linkedMemory(book,row);
  if(existing){
    if(existing.validation_status==='pending')return memoryForm(book,existing);
    begin('已发布的审核记忆');
    add(body,'p','sub','已发布到本场景。可在记忆库中修订或撤回。');
    add(body,'pre','',fmt(existing));
    return;
  }
  const id=row.target;
  const ref={record:current.record,timestamp:row.timestamp,target:id};
  const context=reviewContext(id);
  if(!id){
    context.任务块=current.task_blocks.map(({block_id,description})=>({block_id,description}));
    context.未决项=(current.unresolved||[]).map((v,i)=>({...v,审核判断:row.issues?.[i]||'pending'}));
  }
  const original=id?context.任务块:current.instruction;
  const material={任务:current.instruction,范围:id||'整体任务',结果:context,判断:row.decision,
    评分:row.score,建议修订:row.revision!==original?row.revision:undefined};
  const origin=current.record+' '+(id||'整体任务').slice(0,80)+' '+row.timestamp;
  return collect(fmt(material),origin,row.comment,{},undefined,{book,ref});
}
