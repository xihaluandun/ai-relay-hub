const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const base=path.resolve(__dirname,'../../../browser-extension');
const flush=()=>new Promise(resolve=>setImmediate(resolve));
async function backgroundTest(){
  let messageHandler, delivered, alarmHandler, reloads=0;
  class Socket {
    static OPEN=1; static CONNECTING=0; static instances=[];
    constructor(){this.readyState=0;this.sent=[];Socket.instances.push(this)}
    send(value){this.sent.push(JSON.parse(value))}
    close(){this.readyState=3;if(this.onclose)this.onclose()}
    open(){this.readyState=1;return this.onopen()}
  }
  const chrome={storage:{local:{get:async()=>({url:'http://127.0.0.1:8765',token:'dummy'}),set:async()=>{}}},
    runtime:{getManifest:()=>({version:'0.5.0'}),reload:()=>reloads++,onMessage:{addListener:fn=>messageHandler=fn}},
    tabs:{query:async()=>[],onRemoved:{addListener:()=>{}},sendMessage:async(id,msg)=>{if(msg.type==='deliver'){delivered=msg;return {ok:true,code:'OK'}}}},
    alarms:{create:()=>{},onAlarm:{addListener:fn=>alarmHandler=fn}}};
  const ctx=vm.createContext({chrome,WebSocket:Socket,URL,Blob,Uint8Array,btoa:s=>Buffer.from(s,'binary').toString('base64'),
    fetch:async()=>({ok:true,blob:async()=>new Blob([Uint8Array.from([0,255,1,2])],{type:'application/pdf'})}),
    setTimeout:()=>1,clearTimeout:()=>{},setInterval:()=>1,clearInterval:()=>{}});
  vm.runInContext(fs.readFileSync(path.join(base,'background.js'),'utf8'),ctx);
  await flush();assert.equal(Socket.instances.length,1);
  const socket=Socket.instances[0];await socket.open();
  await vm.runInContext('connect()',ctx);assert.equal(Socket.instances.length,1);
  messageHandler({type:'identify',source_app:'gemini'},{tab:{id:7,title:'test'}});
  const reg=socket.sent.find(x=>x.type==='register');assert.equal(reg.session_id,'gemini-tab-7');
  await socket.onmessage({data:JSON.stringify({type:'send_reply',request_id:'r1',source_app:'gemini',session_id:'gemini-tab-7',text:'test',pc_file_paths:[],uploaded_file_ids:['a.pdf'],uploaded_file_names:['report.pdf']})});
  assert.equal(delivered.attachments[0].name,'report.pdf');
  assert.equal(delivered.attachments[0].type,'application/pdf');
  assert.deepEqual([...Buffer.from(delivered.attachments[0].base64,'base64')],[0,255,1,2]);
  assert.equal(socket.sent.at(-1).code,'OK');assert.equal(socket.sent.at(-1).request_id,'r1');
  await socket.onmessage({data:JSON.stringify({type:'send_reply',request_id:'r2',source_app:'grok',session_id:'grok-tab-1'})});
  assert.equal(socket.sent.at(-1).code,'TAB_UNBOUND');
  await socket.onmessage({data:JSON.stringify({type:'reload_extension',target_version:'0.5.0'})});assert.equal(reloads,1);
  assert.equal(typeof alarmHandler,'function');
}
async function contentTest(){
  let listener, previews=0, addedFiles=[], events=[], pasteAccepted=false, clicks=0, mode='card', injectAccepted=true;
  class Ev { constructor(type,opts={}){this.type=type;Object.assign(this,opts)} }
  class Textarea {
    constructor(){this._value='';this.isConnected=true;this.disabled=false;}
    get value(){return this._value} set value(v){this._value=v}
    focus(){} getClientRects(){return [1]} closest(){return composer}
    dispatchEvent(e){events.push(e.type);if(e.type==='paste' && pasteAccepted)previews++;return true}
  }
  const editor=new Textarea();
  const button={isConnected:true,disabled:false,getClientRects:()=>[1],getAttribute:()=>null,click:()=>{clicks++;editor.value='';previews=0}};
  const fileInput={disabled:false,dispatchEvent(e){events.push('file-'+e.type);if(e.type==='change' && injectAccepted)previews=1;return true}};
  class Transfer {constructor(){this.files=[];this.items={add:f=>{this.files.push(f);addedFiles.push(f)}}}}
  class File {constructor(parts,name,options){this.parts=parts;this.name=name;this.type=options.type}}
  const composer={innerText:'',textContent:'',querySelector:sel=>sel==='send'?button:null,querySelectorAll:sel=>sel==='send'?[button]:sel==='attachment'&&mode==='card'?Array.from({length:previews},()=>({isConnected:true,getClientRects:()=>[1]})):sel==='img'&&mode==='image'?Array.from({length:previews},()=>({src:'blob:example',isConnected:true,getClientRects:()=>[1]})):[]};
  const document={documentElement:{},title:'test',querySelector:()=>null,querySelectorAll:sel=>sel==='editor'?[editor]:sel==='input[type="file"]'?[fileInput]:[]};
  const chrome={runtime:{id:'test-extension',sendMessage:()=>Promise.resolve(),onMessage:{addListener:fn=>listener=fn}}};
  const ctx=vm.createContext({window:{HTMLTextAreaElement:Textarea},HTMLTextAreaElement:Textarea,document,chrome,DataTransfer:Transfer,File,
    Event:Ev,InputEvent:Ev,KeyboardEvent:Ev,ClipboardEvent:Ev,MutationObserver:class{observe(){}},atob:s=>Buffer.from(s,'base64').toString('binary'),
    setTimeout:(fn,ms)=>ms===1500?0:setTimeout(fn,0),clearTimeout:()=>{}});
  vm.runInContext(fs.readFileSync(path.join(base,'content/common.js'),'utf8'),ctx);
  ctx.window.relayStart('gemini',{editor:'editor',send:'send',stop:'stop',response:'response',attachment:'attachment'});
  const response=await new Promise(resolve=>listener({type:'deliver',text:'hello',attachments:[{name:'a.pdf',type:'application/pdf',base64:Buffer.from([0,255,1,2]).toString('base64')}]},{},resolve));
  assert.equal(response.ok,true);assert.deepEqual([...addedFiles[0].parts[0]],[0,255,1,2]);
  assert.equal(addedFiles[0].name,'a.pdf');assert.equal(addedFiles[0].type,'application/pdf');
  assert.ok(events.includes('file-input')&&events.includes('file-change')&&events.includes('input')&&events.includes('change'));
  editor.value='old draft';const conflict=await new Promise(resolve=>listener({type:'deliver',text:'new message',attachments:[]},{},resolve));assert.equal(conflict.code,'DRAFT_CONFLICT');
  const replaced=await new Promise(resolve=>listener({type:'deliver',text:'new message',attachments:[],draft_policy:'replace'},{},resolve));assert.equal(replaced.ok,true);
  // A blob-only thumbnail is sufficient, and the successful first strategy must stop.
  mode='image';events=[];previews=0;
  const image=await new Promise(resolve=>listener({type:'deliver',text:'image',attachments:[{name:'image.png',type:'image/png',base64:'AA=='}]},{},resolve));
  assert.equal(image.ok,true);assert.ok(events.includes('file-change'));assert.ok(!events.includes('paste'));
  // File-only messages can be submitted once the thumbnail disappears after clicking.
  events=[];previews=0;
  const fileOnly=await new Promise(resolve=>listener({type:'deliver',text:'',attachments:[{name:'image.png',type:'image/png',base64:'AA=='}]},{},resolve));
  assert.equal(fileOnly.ok,true);assert.ok(!events.includes('paste'));
  events=[];previews=0;
  const deliver=()=>new Promise(resolve=>listener({type:'deliver',text:'parallel',attachments:[{name:'image.png',type:'image/png',base64:'AA=='}]},{},resolve));
  const pair=await Promise.all([deliver(),deliver()]);
  assert.equal(pair.filter(x=>x.ok).length,1);assert.equal(pair.filter(x=>x.code==='DELIVERY_IN_PROGRESS').length,1);
  assert.equal(events.filter(x=>x==='file-change').length,1);
  // A previous draft attachment must never be silently duplicated or sent.
  previews=1;events=[];const draftCount=clicks;
  const draft=await new Promise(resolve=>listener({type:'deliver',text:'retry',attachments:[{name:'image.png',type:'image/png',base64:'AA=='}]},{},resolve));
  assert.equal(draft.code,'ATTACHMENT_DRAFT_PRESENT');assert.equal(clicks,draftCount);assert.ok(!events.includes('file-change'));
  mode='card';previews=0;fileInput.disabled=true;pasteAccepted=true;
  const pasted=await new Promise(resolve=>listener({type:'deliver',text:'more',attachments:[{name:'b.pdf',type:'application/pdf',base64:'AA=='}]},{},resolve));
  assert.equal(pasted.ok,true);assert.ok(events.includes('paste'));
  // If the first input event was emitted but no evidence arrived, do not inject again.
  previews=0;events=[];fileInput.disabled=false;injectAccepted=false;pasteAccepted=true;const count=clicks;
  const uncertain=await new Promise(resolve=>listener({type:'deliver',text:'retry',attachments:[{name:'image.png',type:'image/png',base64:'AA=='}]},{},resolve));
  assert.equal(uncertain.code,'INJECT_UNCONFIRMED');assert.ok(!events.includes('paste'));assert.equal(clicks,count);
  events=[];
  const retry=await new Promise(resolve=>listener({type:'deliver',text:'retry',attachments:[{name:'image.png',type:'image/png',base64:'AA=='}]},{},resolve));
  assert.equal(retry.code,'INJECT_UNCONFIRMED');assert.ok(!events.includes('paste')&&!events.includes('file-change'));
}
async function editableTest(){
  let listener, events=[], clicks=0;
  class Ev { constructor(type,opts={}){this.type=type;Object.assign(this,opts)} }
  class Textarea {}
  const editor={isConnected:true,textContent:'',focus(){},closest(){return composer},getClientRects:()=>[1],dispatchEvent(e){events.push(e.type);return true}};
  const button={isConnected:true,disabled:false,getClientRects:()=>[1],getAttribute:()=>null,click(){clicks++;editor.textContent=''}};
  const composer={innerText:'',textContent:'',querySelector:sel=>sel==='send'?button:null,querySelectorAll:sel=>sel==='send'?[button]:[]};
  const document={documentElement:{},title:'test',querySelector:()=>null,querySelectorAll:sel=>sel==='editor'?[editor]:[],createRange:()=>({selectNodeContents(){}}),execCommand:()=>false};
  const chrome={runtime:{id:'test-extension',sendMessage:()=>Promise.resolve(),onMessage:{addListener:fn=>listener=fn}}};
  const ctx=vm.createContext({window:{HTMLTextAreaElement:Textarea,getSelection:()=>({removeAllRanges(){},addRange(){}})},HTMLTextAreaElement:Textarea,document,chrome,
    Event:Ev,InputEvent:Ev,KeyboardEvent:Ev,MutationObserver:class{observe(){}},setTimeout:(fn,ms)=>ms===1500?0:setTimeout(fn,0),clearTimeout:()=>{}});
  vm.runInContext(fs.readFileSync(path.join(base,'content/common.js'),'utf8'),ctx);
  ctx.window.relayStart('claude',{editor:'editor',send:'send',stop:'stop',response:'response',attachment:'attachment'});
  const result=await new Promise(resolve=>listener({type:'deliver',text:'hello',attachments:[]},{},resolve));
  assert.equal(result.ok,true);assert.ok(events.includes('beforeinput')&&events.includes('input'));assert.equal(clicks,1);
  button.disabled=true;
  const disabled=await new Promise(resolve=>listener({type:'deliver',text:'again',attachments:[]},{},resolve));
  assert.equal(disabled.code,'SEND_DISABLED');assert.equal(clicks,1);
}
async function evidenceTest(mode){
  let listener, attached=false, clicks=0, pasted=0;
  class Ev {constructor(type,opts={}){this.type=type;Object.assign(this,opts)}}
  class Textarea {constructor(){this._value='';this.isConnected=true}get value(){return this._value}set value(v){this._value=v}focus(){}closest(){return composer}getClientRects(){return [1]}dispatchEvent(e){if(e.type==='paste')pasted++;return true}}
  class Transfer {constructor(){this.files=[];this.items={add:f=>this.files.push(f)}}}
  class File {constructor(parts,name,options){this.name=name;this.type=options.type}}
  const editor=new Textarea();
  const button={isConnected:true,get disabled(){return mode==='ready'&&!attached},getClientRects:()=>[1],getAttribute:()=>null,click(){clicks++;editor.value='';attached=false}};
  const input={disabled:false,dispatchEvent(e){if(e.type==='change')attached=true;return true}};
  const visibleNode={isConnected:true,getClientRects:()=>[1]};
  const composer={get innerText(){return mode==='name' && attached?'report':''},get textContent(){return this.innerText},querySelector:sel=>sel==='send'?button:null,
    querySelectorAll(sel){if(sel==='send')return [button];if(sel==='img'&&mode==='unrelated')return [{src:'icon.svg',isConnected:true,getClientRects:()=>[1]}];if(sel==='attachment'&&mode==='card'&&attached)return [visibleNode];if(sel.startsWith('button[aria-label')&&mode==='remove'&&attached)return [visibleNode];return []}};
  const document={documentElement:{},title:'test',querySelector:()=>null,querySelectorAll:sel=>sel==='editor'?[editor]:sel==='input[type="file"]'?[input]:[]};
  const chrome={runtime:{id:'test-extension',sendMessage:()=>Promise.resolve(),onMessage:{addListener:fn=>listener=fn}}};
  const ctx=vm.createContext({window:{HTMLTextAreaElement:Textarea},HTMLTextAreaElement:Textarea,document,chrome,DataTransfer:Transfer,File,Event:Ev,InputEvent:Ev,KeyboardEvent:Ev,ClipboardEvent:Ev,MutationObserver:class{observe(){}},atob:s=>Buffer.from(s,'base64').toString('binary'),setTimeout:(fn,ms)=>ms===1500?0:setTimeout(fn,0),clearTimeout:()=>{}});
  vm.runInContext(fs.readFileSync(path.join(base,'content/common.js'),'utf8'),ctx);
  ctx.window.relayStart('grok',{editor:'editor',send:'send',stop:'stop',response:'response',attachment:'attachment'});
  const response=await new Promise(resolve=>listener({type:'deliver',text:'hello',attachments:[{name:'report.pdf',type:'application/pdf',base64:'AA=='}]},{},resolve));
  if(mode==='unrelated'){assert.equal(response.code,'INJECT_UNCONFIRMED');assert.equal(clicks,0)}
  else {assert.equal(response.ok,true,mode);assert.equal(clicks,1)}
  assert.equal(pasted,0);
}
async function invalidationTest(kind){
  let observer,callback,attempts=0;
  const runtime={id:'test-extension',onMessage:{addListener(fn){callback=fn}},sendMessage(){attempts++;if(kind==='throw')throw Error('Extension context invalidated');if(kind==='reject')return Promise.reject(Error('Extension context invalidated'));return Promise.resolve()}};
  const chrome={runtime};
  class Observer {constructor(fn){this.fn=fn;this.disconnected=false;observer=this}observe(){}disconnect(){this.disconnected=true}}
  const document={documentElement:{},title:'test',querySelector:()=>null,querySelectorAll:()=>[]};
  const ctx=vm.createContext({window:{},document,chrome,MutationObserver:Observer,setTimeout:()=>123,clearTimeout:()=>{}});
  vm.runInContext(fs.readFileSync(path.join(base,'content/common.js'),'utf8'),ctx);
  ctx.window.relayStart('gemini',{editor:'editor',send:'send',stop:'stop',response:'response',attachment:'attachment'});
  await flush();
  if(kind==='missing'){runtime.id='';observer.fn();}
  assert.equal(observer.disconnected,true,kind);
  const count=attempts;observer.fn();callback({type:'identify'},{},()=>{});await flush();assert.equal(attempts,count);
}
function markdownConversionTest(){
 const text=s=>({nodeType:3,nodeValue:s});
 const element=(tag,children=[],attrs={})=>({nodeType:1,tagName:tag.toUpperCase(),childNodes:children,getAttribute:k=>attrs[k]||'',querySelector:()=>null});
 let ctx=vm.createContext({window:{},URL,location:{href:'https://example.invalid/'}});vm.runInContext(fs.readFileSync(path.join(base,'content/common.js'),'utf8'),ctx);
 let root=element('div',[element('p',[element('strong',[text('检查结果：')]),text(' 示例')]),element('a',[text('链接')],{href:'https://example.invalid/page'}),element('a',[text('不安全')],{href:'javascript:alert(1)'})]);
 let out=ctx.window.relayHtmlToMarkdown(root);assert.ok(out.includes('**检查结果：** 示例'));assert.ok(out.includes('[链接](https://example.invalid/page)'));assert.ok(!out.includes('javascript:'));
}
(async()=>{markdownConversionTest();await backgroundTest();await contentTest();await editableTest();for(const mode of ['card','remove','name','ready','unrelated'])await evidenceTest(mode);for(const kind of ['throw','reject','missing'])await invalidationTest(kind)})().catch(e=>{console.error(e);process.exitCode=1});
