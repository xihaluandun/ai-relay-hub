(function(root){
const TYPES={image:new Set(['jpg','jpeg','png','gif','webp','bmp','svg','heic']),document:new Set(['pdf','doc','docx','xls','xlsx','ppt','pptx','odt','ods']),archive:new Set(['zip','rar','7z','tar','gz','bz2']),code:new Set(['txt','md','csv','json','js','ts','py','html','css','yaml','yml','xml','java','c','cpp'])};
function matches(item,filter,query=''){if(query&&!item.name.toLocaleLowerCase().includes(query.toLocaleLowerCase()))return false;if(item.is_dir||filter==='all')return true;let ext=item.name.split('.').pop().toLowerCase();return !!TYPES[filter]?.has(ext)}
function key(source,session){return JSON.stringify([source,session])}
function group(source){return String(source||'unknown').toLocaleLowerCase().replace(/[\s._-]+/g,'')}
class Store {
 constructor(){this.sessions=new Map();this.active=null;this.mergeChatgptCodex=true}
 ensure(source,session,title){let k=key(source,session),s=this.sessions.get(k);if(!s){s={key:k,source,session,title:title||session,events:[],unread:0,connected:false,status:'idle',updated:0,draft:{text:'',pc:new Map(),uploads:new Map(),pending:null}};this.sessions.set(k,s)}else if(title)s.title=title;return s}
 sync(list){for(const s of this.sessions.values())s.connected=false;for(const x of list)this.ensure(x.source_app,x.session_id,x.title).connected=true;for(const [source,title] of [['mock','模拟会话']])this.ensure(source,'default',title).connected=true}
 add(e){let s=this.ensure(e.source_app||'mock',e.session_id||'default');if(e.title&&!s.connected&&s.title===s.session)s.title=e.title;s.events.push(e);s.updated=Date.now();if(e.status)s.status=e.status;if(e.type==='message_received'||e.type==='approval_request'){if(this.active!==s.key)s.unread++}return s}
 open(k){if(!this.sessions.has(k))return null;this.active=k;let s=this.sessions.get(k);s.unread=0;return s}
 groups(){let map=new Map();for(const s of this.sessions.values()){let k=group(s.source);if(this.mergeChatgptCodex&&['codex','chatgpt'].includes(k))k='chatgpt_codex';let g=map.get(k);if(!g){g={key:k,name:k==='chatgpt_codex'?'ChatGPT / Codex':s.source,sessions:[],unread:0,updated:0,latest:''};map.set(k,g)}g.sessions.push(s);g.unread+=s.unread;if(s.updated>=g.updated){g.updated=s.updated;let e=s.events.at(-1);g.latest=e?.markdown_text||e?.command_preview||e?.summary||''}}return [...map.values()].sort((a,b)=>b.updated-a.updated||a.name.localeCompare(b.name))}
}
function pickerMode(storage){const value=storage.getItem('relay_picker_view');return ['large-grid','small-grid','masonry','list'].includes(value)?value:'masonry'}
function savePickerMode(storage,value){if(!['large-grid','small-grid','masonry','list'].includes(value))throw Error('invalid view');storage.setItem('relay_picker_view',value)}
function pathCrumbs(path){
 const original=String(path||'');let root='',separator='/',rest='';
 const drive=original.match(/^([A-Za-z]:)[\\/]/),unc=original.match(/^[\\/]{2}([^\\/]+)[\\/]([^\\/]+)/);
 if(drive){separator='\\';root=drive[1]+separator;rest=original.slice(drive[0].length)}
 else if(unc){separator='\\';root='\\\\'+unc[1]+separator+unc[2]+separator;rest=original.slice(unc[0].length)}
 else if(original.startsWith('/')){root='/';rest=original.slice(1)}else return [];
 const result=[{label:root,path:root}];let current=root;
 for(const part of rest.split(/[\\/]+/).filter(Boolean)){current+=(current.endsWith(separator)?'':separator)+part;result.push({label:part,path:current})}
 return result;
}
function parentPath(path){const crumbs=pathCrumbs(path);return crumbs.length>1?crumbs[crumbs.length-2].path:null}
function togglePc(draft,path,name){draft.pc.has(path)?draft.pc.delete(path):draft.pc.set(path,name)}function removeAttachment(draft,kind,id){return (kind==='pc'?draft.pc:draft.uploads).delete(id)}function clearAttachments(draft){draft.pc.clear();draft.uploads.clear()}
const api={Store,matches,key,group,pickerMode,savePickerMode,pathCrumbs,parentPath,togglePc,removeAttachment,clearAttachments};if(typeof module!=='undefined'&&module.exports)module.exports=api;else root.RelayModel=api;
})(typeof window==='undefined'?globalThis:window);
