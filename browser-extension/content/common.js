window.relayHtmlToMarkdown=function(root){
 function walk(n){
  if(n.nodeType===3)return n.nodeValue||'';if(n.nodeType!==1)return '';
  const tag=n.tagName.toLowerCase();if(['script','style','button'].includes(tag))return '';
  const body=()=>[...(n.childNodes||[])].map(walk).join('');
  if(tag==='pre'){const code=n.querySelector('code');let lang=code?.className?.match(/language-([\w+-]+)/)?.[1]||'';return '\n```'+lang+'\n'+(code?.textContent||n.textContent||'').trimEnd()+'\n```\n'}
  if(tag==='br')return '\n';if(tag==='a'){let href=n.getAttribute('href')||'';try{let u=new URL(href,location.href);if(!['http:','https:'].includes(u.protocol)||u.username||u.password)return body();return '['+body()+']('+u.href+')'}catch{return body()}}
  if(tag==='strong'||tag==='b')return '**'+body()+'**';
  if(tag==='li'){let parent=n.parentElement;let index=parent?.tagName?.toLowerCase()==='ol'?[...parent.children].indexOf(n)+1:null;return (index?index+'. ':'- ')+body().trim()+'\n'}
  if(['p','div','ul','ol','h1','h2','h3','blockquote'].includes(tag))return body()+'\n\n';return body();
 }
 return walk(root).replace(/\n{3,}/g,'\n\n').trim();
};
window.relayStart = function(source, config) {
  let last='', generating=false, timer, observer, alive=true, historySeeded=false;
  let deliveryInProgress=false, injectionUncertain=false;
  function stop(){if(!alive)return;alive=false;clearTimeout(timer);try{observer?.disconnect()}catch{}}
  function valid(){try{if(alive && typeof chrome!=='undefined' && chrome.runtime && chrome.runtime.id)return true}catch{}stop();return false}
  function safeSend(message){
    if(!valid())return;
    try{const result=chrome.runtime.sendMessage(message);if(result?.catch)result.catch(error=>{/extension context invalidated/i.test(String(error))?stop():valid()})}catch{stop()}
  }
  function report(event) { safeSend({type:'event',source_app:source,event}); }
  function identify() { safeSend({type:'identify',source_app:source}); syncHistory(); }
  if(!valid())return;
  try{chrome.runtime.onMessage.addListener((msg,sender,reply) => {
    if(!valid())return;
    if(msg.type==='identify'){ identify(); return; }
    if(msg.type==='sync_history'){syncHistory();try{reply({ok:true})}catch{stop()}return;}
    if(msg.type==='deliver'){
      deliver(msg).then(value=>{if(valid())try{reply(value)}catch{stop()}}).catch(()=>{if(valid())try{reply({ok:false,code:'DELIVERY_FAILED'})}catch{stop()}});
      return true;
    }
  })}catch{stop();return}
  const wait = ms => new Promise((resolve,reject)=>setTimeout(()=>{if(valid())resolve();else reject(Error('context unavailable'))},ms));
  const visible = el => !!el && el.isConnected && (el.getClientRects().length > 0);
  function readyButton(scope) {
    return [...scope.querySelectorAll(config.send)].find(el=>visible(el) && !el.disabled && el.getAttribute('aria-disabled')!=='true');
  }
  function composerFor(editor) {
    const nearest=editor.closest?.(config.composer || 'form,[data-testid*="composer" i],[role="form"]');
    if(nearest && nearest.querySelector(config.send)) return nearest;
    let parent=editor.parentElement;
    for(let depth=0;parent && depth<8;depth++,parent=parent.parentElement) {
      if(['BODY','HTML'].includes(parent.tagName)) break;
      if(parent.querySelector(config.send)) return parent;
    }
    return nearest || editor.parentElement || null;
  }
  const removeSelector='button[aria-label*="移除"],button[aria-label*="删除"],button[aria-label*="取消"],button[aria-label*="remove" i],button[aria-label*="delete" i],button[aria-label*="close" i]';
  function snapshot(scope, names=[]) {
    const images=[...scope.querySelectorAll('img')];
    const cards=[...scope.querySelectorAll(config.attachment)].filter(visible);
    const removes=[...scope.querySelectorAll(removeSelector)].filter(visible);
    const text=(scope.innerText || scope.textContent || '').toLocaleLowerCase();
    const childCount=scope.children?.length || 0;
    const textNodes=[...scope.querySelectorAll('*')].filter(node=>!node.children?.length && (node.textContent || '').trim()).length;
    const matching=names.filter(name=>{
      const full=name.toLocaleLowerCase();
      const stem=full.replace(/\.[^.]+$/,'');
      return (full && text.includes(full)) || (stem && text.includes(stem));
    });
    return {images,cards,removes,matching,childCount,textNodes,ready:!!readyButton(scope)};
  }
  function hasDraft(snap) {
    return snap.cards.length>0 || snap.removes.length>0 || snap.matching.length>0 || snap.images.some(image=>/^(blob:|data:image\/)|googleusercontent/i.test(image.currentSrc || image.src || ''));
  }
  function attachmentAppeared(before,after,editorWasEmpty) {
    return after.images.length>before.images.length || after.cards.length>before.cards.length || after.removes.length>before.removes.length || after.matching.length>before.matching.length || (editorWasEmpty && !before.ready && after.ready);
  }
  function attachmentDisappeared(before,after) {
    return after.images.length<before.images.length || after.cards.length<before.cards.length || after.removes.length<before.removes.length || after.matching.length<before.matching.length || (before.ready && !after.ready);
  }
  function mediaFor(node){
    const out=[];
    for(const image of node.querySelectorAll('img')){
      if((image.naturalWidth||image.width||0)<80 || (image.naturalHeight||image.height||0)<80)continue;
      const url=image.currentSrc||image.src;if(url)out.push({type:'image',url});
    }
    for(const video of node.querySelectorAll('video'))if(video.currentSrc||video.src)out.push({type:'video',url:video.currentSrc||video.src});
    for(const link of node.querySelectorAll('a[href]'))if(link.href)out.push({type:'link',url:link.href});
    return out.slice(0,20);
  }
  function historyItems(){
    if(!config.user || !config.response)return [];
    const selector=config.user+','+config.response;
    let nodes=[...document.querySelectorAll(selector)];
    nodes=nodes.filter(n=>!nodes.some(parent=>parent!==n && parent.contains(n)));
    return nodes.slice(-2000).map(n=>({direction:n.matches(config.user)?'outgoing':'incoming',markdown_text:window.relayHtmlToMarkdown(n),media:mediaFor(n)})).filter(x=>x.markdown_text||x.media.length);
  }
  function syncHistory(){
    if(!valid() || !config.user)return;
    const messages=historyItems();
    if(!historySeeded){const latest=[...messages].reverse().find(x=>x.direction==='incoming');if(latest)last=latest.markdown_text;historySeeded=true;}
    report({type:'history_batch',messages});
    const links=[...document.querySelectorAll('nav a[href],aside a[href],[role=navigation] a[href]')].map(a=>({title:(a.innerText||'').trim().slice(0,200),url:a.href})).filter(x=>x.title&&x.url).slice(0,500);
    report({type:'history_catalog',items:links});
  }
  function fromBase64(item) {
    if(typeof item.base64!=='string') throw Error('invalid attachment');
    const raw=atob(item.base64), bytes=new Uint8Array(raw.length);
    for(let i=0;i<raw.length;i++) bytes[i]=raw.charCodeAt(i);
    const name=String(item.name || 'attachment').replace(/[\\/\x00-\x1f]/g,'_').slice(0,180);
    return new File([bytes],name,{type:item.type || 'application/octet-stream'});
  }
  function acceptsFiles(input, files) {
    if(files.length>1 && !input.multiple) return false;
    const rules=(input.accept || '').toLowerCase().split(',').map(x=>x.trim()).filter(Boolean);
    return !rules.length || [...files].every(file=>rules.some(rule => {
      const name=file.name.toLowerCase(), type=file.type.toLowerCase();
      if(rule.startsWith('.')) return name.endsWith(rule);
      if(rule.endsWith('/*')) return type.startsWith(rule.slice(0,-1));
      return type===rule;
    }));
  }
  async function injectFiles(editor, scope, attachments, before) {
    const transfer=new DataTransfer();
    for(const item of attachments) transfer.items.add(fromBase64(item));
    const names=attachments.map(item=>String(item.name || ''));
    const editorWasEmpty=!readText(editor).trim();
    const match=el=>!el.disabled && acceptsFiles(el,transfer.files);
    const localInputs=[...scope.querySelectorAll('input[type="file"]')].filter(match);
    const inputs=localInputs.length ? localInputs : [...document.querySelectorAll('input[type="file"]')].filter(match);
    let attempted=false;
    if(inputs.length) {
      const input=inputs[0];
      try {
        attempted=true;
        input.files=transfer.files;
        input.dispatchEvent(new Event('input',{bubbles:true}));
        input.dispatchEvent(new Event('change',{bubbles:true}));
      } catch { return false; }
    } else {
      editor.focus();
      try {
        let paste;
        try { paste=new ClipboardEvent('paste',{bubbles:true,cancelable:true,clipboardData:transfer}); }
        catch { paste=new ClipboardEvent('paste',{bubbles:true,cancelable:true}); Object.defineProperty(paste,'clipboardData',{value:transfer}); }
        if(!paste.clipboardData) Object.defineProperty(paste,'clipboardData',{value:transfer});
        attempted=true; editor.dispatchEvent(paste);
      } catch { return false; }
    }
    // Check the primary strategy for 1.2 s, then observe late changes without reinjecting.
    for(let phase=0;attempted && phase<2;phase++) for(let i=0;i<8;i++){
      await wait(150);
      if(attachmentAppeared(before,snapshot(scope,names),editorWasEmpty)) return true;
    }
    return false;
  }
  function readText(editor) { return editor instanceof HTMLTextAreaElement ? editor.value : (editor.innerText || editor.textContent || ''); }
  function setText(editor,text) {
    editor.focus();
    if(editor instanceof HTMLTextAreaElement) {
      Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype,'value').set.call(editor,text);
      editor.dispatchEvent(new InputEvent('input',{bubbles:true,data:text,inputType:'insertText'}));
      editor.dispatchEvent(new Event('change',{bubbles:true}));
    } else {
      const selection=window.getSelection(), range=document.createRange();
      range.selectNodeContents(editor); selection.removeAllRanges(); selection.addRange(range);
      let inserted=false;
      try { inserted=document.execCommand('insertText',false,text); } catch {}
      if(!inserted || readText(editor).trim()!==text.trim()) {
        editor.dispatchEvent(new InputEvent('beforeinput',{bubbles:true,cancelable:true,data:text,inputType:'insertText'}));
        editor.textContent=text;
        editor.dispatchEvent(new InputEvent('input',{bubbles:true,data:text,inputType:'insertText'}));
      }
    }
  }
  async function deliver(msg) {
    const editor=[...document.querySelectorAll(config.editor)].find(visible);
    if(!editor) return {ok:false,code:'EDITOR_NOT_FOUND'};
    const scope=composerFor(editor);
    if(!scope) return {ok:false,code:'COMPOSER_NOT_FOUND'};
    if(deliveryInProgress) return {ok:false,code:'DELIVERY_IN_PROGRESS'};
    deliveryInProgress=true;
    try { return await deliverToComposer(msg,editor,scope); }
    finally { deliveryInProgress=false; }
  }
  async function deliverToComposer(msg, editor, scope) {
    let text=String(msg.text || '');const existing=readText(editor).trim();
    if(existing){
      if(msg.draft_policy==='replace'){}
      else if(msg.draft_policy==='append')text=existing+'\n'+text;
      else return {ok:false,code:'DRAFT_CONFLICT'};
    }
    const attachments=Array.isArray(msg.attachments)?msg.attachments:[];
    if(!text.trim() && !attachments.length) return {ok:false,code:'EMPTY_REPLY'};
    const names=attachments.map(item=>String(item.name || ''));
    const before=snapshot(scope,names);
    if(hasDraft(before) && msg.allow_existing_attachments!==true) return {ok:false,code:'ATTACHMENT_DRAFT_PRESENT'};
    if(injectionUncertain) return {ok:false,code:'INJECT_UNCONFIRMED'};
    if(attachments.length && !(await injectFiles(editor,scope,attachments,before))) {
      injectionUncertain=true; return {ok:false,code:'INJECT_UNCONFIRMED'};
    }
    if(text) setText(editor,text); else editor.focus();
    await wait(150);
    if(text.trim() && readText(editor).trim()!==text.trim()) return {ok:false,code:'INPUT_FAILED'};
    let button;
    for(let i=0;i<20;i++){ button=readyButton(scope); if(button) break; await wait(150); }
    const beforeSend=snapshot(scope,names);
    if(button) button.click();
    else {
      const candidates=[...scope.querySelectorAll(config.send)].filter(visible);
      if(candidates.length) return {ok:false,code:'SEND_DISABLED'};
      editor.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',code:'Enter',bubbles:true,cancelable:true}));
    }
    for(let i=0;i<20;i++){
      await wait(150);
      if((text.trim() && !readText(editor).trim()) || (!text.trim() && attachments.length && attachmentDisappeared(beforeSend,snapshot(scope,names)))) return {ok:true,code:'OK'};
    }
    return {ok:false,code:button?'SEND_UNCONFIRMED':'SEND_NOT_FOUND'};
  }
  function scan(){
    if(!valid())return;
    let active=!!document.querySelector(config.stop);
    if(active&&!generating){generating=true;report({type:'status_update',status:'running',summary:'正在生成'});}
    clearTimeout(timer);
    timer=setTimeout(()=>{if(!valid())return;let nodes=document.querySelectorAll(config.response),node=nodes[nodes.length-1],text=node?window.relayHtmlToMarkdown(node):'';if(!document.querySelector(config.stop)&&text&&text!==last){last=text;generating=false;const history=historyItems(),index=history.findLastIndex(x=>x.direction==='incoming'&&x.markdown_text===text);report({type:'message_received',title:document.title,markdown_text:text,media:node?mediaFor(node):[],history_index:index});report({type:'status_update',status:'idle',summary:'生成结束'});}},1500);
  }
  observer=new MutationObserver(()=>{if(valid())scan()});
  observer.observe(document.documentElement,{subtree:true,childList:true,characterData:true}); identify(); scan();
};
