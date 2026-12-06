(function(root){
const lines={bridge:'指挥官，{app} 已完成任务，请检阅！',fun:'报告老板，{app} 干完活啦，快来翻牌！',brief:'{app} 有新消息。'};
function voiceLine(style,app,custom,event){let template=style==='custom'?String(custom||''):lines[style]||lines.brief;if(event==='审批请求'&&style!=='custom')template=style==='bridge'?'指挥官，{app} 正在等待审批！':style==='fun'?'报告老板，{app} 有个决定等你拍板！':'{app} 等待审批。';if(style!=='custom'&&root.RelayI18n)template=root.RelayI18n.t(template);return template.replaceAll('{app}',String(app||'AI')).replaceAll('{event}',String(event||'新消息')).replace(/[\x00-\x1f]/g,' ').slice(0,240)}
function safeUrl(value){try{let u=new URL(String(value),root.location?.href||'https://example.invalid/');return ['http:','https:'].includes(u.protocol)&&!u.username&&!u.password?u.href:null}catch{return null}}
function markdownHtml(text){
 const escape=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 if(!root.markdownit || !root.DOMPurify)return '<p>'+escape(text)+'</p>';
 const html=root.markdownit({html:false,linkify:true,breaks:true}).render(String(text||''));
 return root.DOMPurify.sanitize(html,{FORBID_TAGS:['style','iframe','object','embed','form','input','video','audio'],FORBID_ATTR:['style']});
}
function copyText(text,button){
 const done=()=>{button.textContent='已复制';setTimeout(()=>button.textContent='复制',1600)};
 if(root.navigator.clipboard?.writeText)root.navigator.clipboard.writeText(text).then(done).catch(()=>{});
 else{let el=document.createElement('textarea');el.value=text;document.body.append(el);el.select();try{if(document.execCommand('copy'))done()}finally{el.remove()}}
}
function fillMarkdown(container,text){
 container.innerHTML=markdownHtml(text);
 for(const pre of container.querySelectorAll('pre')){let wrapper=document.createElement('div');wrapper.className='code-block';let bar=document.createElement('div');bar.className='code-bar';let lang=document.createElement('span');let code=pre.querySelector('code');lang.textContent=code?.className?.match(/language-([\w+-]+)/)?.[1]||'代码';let button=document.createElement('button');button.type='button';button.textContent='复制';button.onclick=()=>copyText(code?.textContent||pre.textContent,button);bar.append(lang,button);pre.replaceWith(wrapper);wrapper.append(bar,pre)}
 for(const table of container.querySelectorAll('table')){const wrapper=document.createElement('div');wrapper.className='table-scroll';table.replaceWith(wrapper);wrapper.append(table)}
 for(const a of container.querySelectorAll('a')){if(!safeUrl(a.getAttribute('href'))){a.removeAttribute('href');continue}a.target='_blank';a.rel='noopener noreferrer'}
}
function appendMedia(container,items){
 for(const item of Array.isArray(items)?items:[]){const url=safeUrl(item?.url);if(!url)continue;let element;
  if(item.type==='image'){element=document.createElement('a');element.href=url;element.target='_blank';element.rel='noopener noreferrer';let img=document.createElement('img');img.src=url;img.alt='消息图片';img.loading='lazy';element.append(img)}
  else if(item.type==='video'){element=document.createElement('video');element.src=url;element.controls=true;element.preload='none'}
  else if(item.type==='link'){element=document.createElement('a');element.href=url;element.target='_blank';element.rel='noopener noreferrer';element.textContent='打开链接'}
  if(element)container.append(element);
 }
}
const api={voiceLine,safeUrl,markdownHtml,fillMarkdown,appendMedia};if(typeof module!=='undefined'&&module.exports)module.exports=api;else root.RelayRender=api;
})(typeof window==='undefined'?globalThis:window);
