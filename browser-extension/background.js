let ws = null, retry = null, heartbeat = null, connecting = false, reconnectPending = false, suspended = false;
const sessions = new Map();
const historyTargets = new Map();
let settings = {};
async function configure() {
  settings = await chrome.storage.local.get(['url', 'token']);
  settings.url = settings.url || 'http://127.0.0.1:8765';
}
async function status(value) {
  await chrome.storage.local.set({status: value, sessions: [...sessions.values()]});
}
function send(data) {
  if (ws && ws.readyState === WebSocket.OPEN) { ws.send(JSON.stringify(data)); return true; }
  return false;
}
function schedule() {
  clearTimeout(retry);
  retry = setTimeout(() => connect(), 3000);
}
async function connect(force = false) {
  if (force) suspended=false;
  if (suspended) return;
  if (connecting) { if(force) reconnectPending=true; return; }
  if (!force && ws && (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING)) return;
  connecting = true;
  clearTimeout(retry); clearInterval(heartbeat);
  try {
    if (ws) { ws.onclose = null; ws.close(); ws = null; }
    sessions.clear();
    await configure();
    if (!settings.token) { await status('请填写扩展凭据'); return; }
    const u = new URL(settings.url);
    if (u.protocol !== 'http:' || !['localhost','127.0.0.1'].includes(u.hostname)) throw Error('地址无效');
    u.protocol = 'ws:'; u.pathname = '/api/extension/ws'; u.searchParams.set('token', settings.token);
    const socket = new WebSocket(u); ws = socket;
    socket.onopen = async () => {
      if (socket !== ws) return;
      await status('已连接');
      send({type:'hello',extension_version:chrome.runtime.getManifest().version});
      heartbeat = setInterval(() => { if (socket === ws) send({type:'ping'}); }, 20000);
      const tabs = await chrome.tabs.query({});
      for (const tab of tabs) if (tab.id != null) chrome.tabs.sendMessage(tab.id,{type:'identify'}).catch(() => {});
    };
    socket.onclose = event => {
      if (socket !== ws) return;
      ws = null; clearInterval(heartbeat); sessions.clear();
      if(event?.code === 1008 && event?.reason === 'connection replaced') {
        suspended=true; status('连接已被另一扩展实例接替，请手动重新连接'); return;
      }
      status('重连中'); schedule();
    };
    socket.onerror = () => socket.close();
    socket.onmessage = async event => {
      let data;
      try { data = JSON.parse(event.data); } catch { return; }
      if(data.type==='reload_extension'){chrome.runtime.reload();return;}
      if(data.type==='open_history'){const target=[...sessions.values()].find(x=>x.source_app===data.source_app);if(target){historyTargets.set(target.tabId,{source:data.source_app,id:data.session_id});await chrome.tabs.update(target.tabId,{url:data.url,active:true})}return;}
      if (data.type === 'sync_history') {
        const target=sessions.get(data.session_id);
        if(target && target.source_app===data.source_app) chrome.tabs.sendMessage(target.tabId,{type:'sync_history'}).catch(()=>{});
        return;
      }
      if (data.type !== 'send_reply') return;
      const answer = {type:'reply_result', request_id:data.request_id, source_app:data.source_app, session_id:data.session_id, ok:false};
      const entry = sessions.get(data.session_id);
      if (!entry || entry.source_app !== data.source_app) { answer.code='TAB_UNBOUND'; send(answer); return; }
      try {
        const attachments = [];
        for (const path of data.pc_file_paths || []) attachments.push(await fetchFile('path',path));
        for (const [index,id] of (data.uploaded_file_ids || []).entries()) {
          const file=await fetchFile('file_id',id);
          if (typeof data.uploaded_file_names?.[index] === 'string') file.name=data.uploaded_file_names[index];
          attachments.push(file);
        }
        let response;
        try { response = await chrome.tabs.sendMessage(entry.tabId,{type:'deliver',text:data.text,attachments,draft_policy:data.draft_policy || 'ask'}); }
        catch { answer.code='TAB_UNBOUND'; send(answer); return; }
        answer.ok = response?.ok === true;
        answer.code = response?.code || 'DELIVERY_FAILED';
      } catch { answer.code='FETCH_FAILED'; }
      send(answer);
    };
  } catch { await status('连接失败'); schedule(); }
  finally { connecting = false; if(reconnectPending){reconnectPending=false;connect(true);} }
}
async function fetchFile(key,value) {
  const u = new URL('/api/extension/file-blob',settings.url); u.searchParams.set(key,value);
  const response = await fetch(u,{headers:{Authorization:'Bearer '+settings.token}});
  if (!response.ok) throw Error('file unavailable');
  const blob=await response.blob(), bytes=new Uint8Array(await blob.arrayBuffer());
  let binary='';
  for(let i=0;i<bytes.length;i+=8192) binary+=String.fromCharCode(...bytes.subarray(i,i+8192));
  const name=key==='file_id'?value:value.split(/[\\/]/).pop();
  return {name, type:blob.type || 'application/octet-stream', base64:btoa(binary)};
}
chrome.runtime.onMessage.addListener((msg,sender) => {
  if (msg.type === 'reconnect') { connect(true); return; }
  if (!sender.tab || !['gemini','grok','claude','chatgpt'].includes(msg.source_app)) return;
  const mapped=historyTargets.get(sender.tab.id);const id=mapped?.source===msg.source_app?mapped.id:msg.source_app+'-tab-'+sender.tab.id;
  const entry={tabId:sender.tab.id,session_id:id,source_app:msg.source_app,title:sender.tab.title || msg.source_app};
  sessions.set(id,entry); send({type:'register',...entry});
  if(msg.type==='event') send({...msg.event,source_app:msg.source_app,session_id:id});
  status(ws?.readyState===WebSocket.OPEN?'已连接':'重连中');
});
chrome.tabs.onRemoved.addListener(id => {
  historyTargets.delete(id);
  for(const [key,v] of sessions) if(v.tabId===id){send({type:'unregister',session_id:key});sessions.delete(key)}
  status(ws?.readyState===WebSocket.OPEN?'已连接':'重连中');
});
chrome.alarms.create('relay-health',{periodInMinutes:0.5});
chrome.alarms.onAlarm.addListener(alarm => { if (alarm.name === 'relay-health' && !suspended) { if(!send({type:'ping'})) connect(); } });
connect();
