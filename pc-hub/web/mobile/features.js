let historyGeneration=0,voicePillTimer=null;
function banner(text,action){const bar=$('alertBanner');bar.textContent=text;bar.hidden=false;bar.onclick=()=>{bar.hidden=true;if(action)action()};setTimeout(()=>{bar.hidden=true},7000)}
async function ensureHistoryId(session){
 if(session.history_id)return session.history_id;
 const result=await(await api('/api/history/sessions',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({source_app:session.source,session_id:session.session,title:session.title})})).json();session.history_id=result.id;return result.id;
}
async function markSessionRead(session){
 try{const id=await ensureHistoryId(session);await api('/api/history/sessions/'+encodeURIComponent(id)+'/read',{method:'POST'});session.unread=0;renderLobby()}catch{}
}
async function refreshHistory(){
 if(!token)return;const generation=++historyGeneration;
 try{
  const rows=await(await api('/api/history/sessions')).json();
  const all=await Promise.all(rows.map(async row=>({row,events:await(await api('/api/history/messages?session_id='+encodeURIComponent(row.id))).json()})));
  if(generation!==historyGeneration)return;
  for(const {row,events} of all){
   let s=store.ensure(row.source_app,row.session_id,row.title);s.history_id=row.id;s.group_id=row.group_id||null;s.native_group=row.native_group||null;s.internal_group_id=row.internal_group_id||null;s.updated=Math.max(s.updated,Date.parse(row.updated_at)||0);s.unread=store.active===s.key?0:row.unread;
   const ids=new Set(events.map(e=>e.event_id)),requests=new Set(events.filter(e=>e.request_id && e.direction==='outgoing').map(e=>e.request_id)),fingerprints=new Set(events.map(e=>e.fingerprint).filter(Boolean));
   const extra=s.events.filter(e=>!ids.has(e.event_id)&&!(e.request_id&&e.direction==='outgoing'&&requests.has(e.request_id))&&!(e.fingerprint&&fingerprints.has(e.fingerprint)));
   s.events=[...events,...extra].sort((a,b)=>(Date.parse(a.timestamp)||0)-(Date.parse(b.timestamp)||0));
  }
  renderLobby();renderCollections();if(current){renderMessages();if(current.history_id)markSessionRead(current)}
 }catch{banner(RelayI18n.t('历史记录暂时无法读取，请检查电脑服务'))}
}
async function refreshGroups(){try{projectGroups=await(await api('/api/groups')).json();renderLobby()}catch{banner(RelayI18n.t('分组暂时无法读取'))}}
$('sessionSearch').oninput=renderLobby;
$('syncHistory').onclick=async()=>{if(!current)return;try{await api('/api/history/sync',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({source_app:current.source,session_id:current.session})});banner(RelayI18n.t('已请求同步当前网页中已加载的历史'))}catch(e){banner(RelayI18n.t('网页会话未连接，无法同步'))}};
for(const button of document.querySelectorAll('[data-close]'))button.onclick=()=>$(button.dataset.close).close();
function showVoice(){ $('voiceToggle').textContent=voiceConfig.enabled?'语音 开':'语音 关';$('voiceStyle').value=voiceConfig.style;$('voiceTemplate').value=voiceConfig.template||'' }
async function loadVoice(){try{voiceConfig=await(await api('/api/voice')).json();showVoice()}catch{}}
async function saveVoice(next){const old=voiceConfig;try{voiceConfig=await(await api('/api/voice',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(next)})).json();showVoice()}catch(e){voiceConfig=old;showVoice();banner(RelayI18n.t('语音设置保存失败'))}}
$('voiceToggle').onclick=()=>saveVoice({...voiceConfig,enabled:!voiceConfig.enabled});
$('openVoiceSettings').onclick=()=>{$('voiceSettings').showModal();showVoice();voiceSupport()};
$('saveVoice').onclick=async()=>{await saveVoice({...voiceConfig,style:$('voiceStyle').value,template:$('voiceTemplate').value});$('voiceSettings').close()};
$('muteVoice').onclick=()=>{if('speechSynthesis'in window)window.speechSynthesis.cancel();$('voicePill').hidden=true};
function voiceSupport(){let supported='speechSynthesis' in window;let voices=supported?window.speechSynthesis.getVoices():[];$('voiceSupport').textContent=!supported?'当前浏览器不支持语音，将使用双音提示':voices.some(v=>v.lang.toLowerCase().startsWith('zh'))?'当前浏览器支持中文语音':'未检测到中文语音，可能使用系统默认声音'}
function soundFallback(){try{let C=window.AudioContext||window.webkitAudioContext;if(!C)return;let a=new C();a.resume();for(const [index,f] of [660,880].entries()){let o=a.createOscillator(),g=a.createGain();o.frequency.value=f;g.gain.value=.025;o.connect(g);g.connect(a.destination);o.start(a.currentTime+index*.12);o.stop(a.currentTime+index*.12+.1)}setTimeout(()=>a.close(),700)}catch{}}
$('previewVoice').onclick=()=>{voiceSupport();if(!('speechSynthesis'in window)||typeof SpeechSynthesisUtterance==='undefined'){soundFallback();return}let u=new SpeechSynthesisUtterance(RelayRender.voiceLine($('voiceStyle').value,'示例 AI',$('voiceTemplate').value,'新消息'));u.lang=RelayI18n.language;u.onerror=soundFallback;window.speechSynthesis.speak(u)};
function announce(event){
 if(event.type==='approval_request'||event.type==='message_received'){const key=RelayModel.key(event.source_app,event.session_id);if(store.active!==key)banner((event.type==='approval_request'?'审批提醒 · ':'新消息 · ')+event.source_app,()=>openChat(key))}
 if(!voiceConfig.enabled)return;if(!('speechSynthesis'in window)||typeof SpeechSynthesisUtterance==='undefined'){soundFallback();return}
 const line=RelayRender.voiceLine(voiceConfig.style,event.source_app,voiceConfig.template,event.type==='approval_request'?'审批请求':'新消息');if(!line)return;
 try{window.speechSynthesis.cancel();const speech=new SpeechSynthesisUtterance(line);speech.lang=RelayI18n.language;$('voiceWords').textContent=line;$('voicePill').hidden=false;clearTimeout(voicePillTimer);speech.onend=()=>{$('voicePill').hidden=true};speech.onerror=()=>{$('voicePill').hidden=true};voicePillTimer=setTimeout(()=>$('voicePill').hidden=true,15000);window.speechSynthesis.speak(speech)}catch{$('voicePill').hidden=true}
}
$('openSearch').onclick=()=>{$('historySearch').showModal()};
$('searchRange').onchange=()=>{$('searchDates').hidden=$('searchRange').value!=='custom'};
$('runSearch').onclick=async()=>{let q=$('searchQuery').value.trim();if(!q)return;let args=new URLSearchParams({q}),range=$('searchRange').value;if(range==='custom'){if($('searchStart').value)args.set('start_date',$('searchStart').value);if($('searchEnd').value)args.set('end_date',$('searchEnd').value)}else if(range!=='all'){let date=new Date();date.setDate(date.getDate()-(range==='today'?0:Number(range)-1));args.set('start_date',[date.getFullYear(),String(date.getMonth()+1).padStart(2,'0'),String(date.getDate()).padStart(2,'0')].join('-'))}try{const results=await(await api('/api/history/search?'+args)).json(),box=$('searchResults');box.replaceChildren();for(const item of results){let b=element('button',undefined,'search-result'),title=element('strong',item.source_app+' · '+item.title),snippet=element('span'),text=item.snippet||'',index=text.toLocaleLowerCase().indexOf(q.toLocaleLowerCase());if(index>=0){snippet.append(document.createTextNode(text.slice(0,index)));let mark=element('mark',text.slice(index,index+q.length));snippet.append(mark,document.createTextNode(text.slice(index+q.length)))}else snippet.textContent=text;b.append(title,element('small',item.timestamp),snippet);b.onclick=async()=>{await refreshHistory();$('historySearch').close();openChat(RelayModel.key(item.source_app,item.session_id));expandedMessages.add(item.id);renderMessages();let el=[...document.querySelectorAll('[data-event-id]')].find(x=>x.dataset.eventId===item.id);if(el){el.classList.add('search-highlight');el.scrollIntoView({block:'center',behavior:'smooth'})}};box.append(b)}if(!results.length)box.append(element('p','没有匹配记录','hint'))}catch{banner(RelayI18n.t('搜索失败，请检查日期'))}};
async function renderCollections(){try{const list=await(await api('/api/collections')).json(),box=$('collections');box.className='folder-stack';box.replaceChildren();for(const c of list){const sessions=c.sessions.map(id=>[...store.sessions.values()].find(x=>x.history_id===id)).filter(Boolean),card=folderCard('collection:'+c.id,c.name,sessions,'slate');const manage=async()=>{const action=prompt(RelayI18n.t('输入“重命名”或“删除”'));if((action==='重命名'||action?.toLowerCase()==='rename')){const name=prompt(RelayI18n.t('专题名称'),c.name);if(name)await api('/api/collections/'+c.id,{method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify({name})})}else if((action==='删除'||action?.toLowerCase()==='delete')&&confirm(RelayI18n.t('删除专题？会话会保留。')))await api('/api/collections/'+c.id,{method:'DELETE'});renderCollections()};card.oncontextmenu=e=>{e.preventDefault();manage()};let timer;card.querySelector('.folder-header').ontouchstart=()=>{timer=setTimeout(manage,650)};card.querySelector('.folder-header').ontouchend=card.querySelector('.folder-header').ontouchmove=()=>clearTimeout(timer);box.append(card)}}catch{}}
$('newCollection').onclick=async()=>{const name=prompt(RelayI18n.t('专题名称'));if(!name)return;await api('/api/collections',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name})});renderCollections()};
async function addToCollection(session){const list=await(await api('/api/collections')).json();if(!list.length){alert(RelayI18n.t('请先创建全局专题'));return}const name=prompt(RelayI18n.t('输入要加入的专题名称'));const target=list.find(x=>x.name===name);if(!target)return;const sid=await ensureHistoryId(session);await api('/api/collections/'+target.id+'/sessions/'+sid,{method:'POST'});renderCollections()}
window.addEventListener('resize',()=>{if(current)$('lobby').hidden=!matchMedia('(min-width: 768px)').matches;else if(token)$('welcome').hidden=!matchMedia('(min-width: 768px)').matches});
start();setTimeout(renderCollections,800);
