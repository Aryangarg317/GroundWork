import React,{useCallback,useEffect,useMemo,useRef,useState} from 'react';
import{createRoot}from'react-dom/client';

const h=React.createElement;
const esc=value=>String(value??'');
const formatDate=value=>new Intl.DateTimeFormat(undefined,{month:'short',day:'numeric',hour:'numeric',minute:'2-digit'}).format(new Date(value));
const initials=name=>String(name||'?').split(/\s+/).slice(0,2).map(part=>part[0]).join('').toUpperCase();
const statusName=value=>({open:'Open',in_progress:'In progress',waiting:'Waiting',resolved:'Resolved'}[value]||value);
const isAgent=user=>['agent','admin'].includes(user?.role);
async function api(url,options={}){
  const response=await fetch(url,{...options,headers:{'content-type':'application/json',...(options.headers||{})},credentials:'same-origin'});
  const data=await response.json().catch(()=>({}));
  if(!response.ok)throw new Error(data.error||'Something went wrong.');
  return data;
}

function Brand(){return h('div',{className:'brand'},h('span',{className:'brand-mark'},'G'),' groundwork',h('em',null,'/desk'))}
function Toast({message,onClose}){useEffect(()=>{if(!message)return;const timer=setTimeout(onClose,3600);return()=>clearTimeout(timer)},[message,onClose]);return message?h('div',{className:`toast${message.bad?' bad':''}`},message.text):null}
function Login({onLogin}){
  const[error,setError]=useState('');const[busy,setBusy]=useState(false);const[email,setEmail]=useState('');const[password,setPassword]=useState('');
  async function submit(event){event.preventDefault();setBusy(true);setError('');try{await onLogin(email,password)}catch(err){setError(err.message)}finally{setBusy(false)}}
  function demo(role){setEmail(`${role}@groundwork.local`);setPassword('SupportDemo!23')}
  return h('main',{className:'login-screen'},h('section',{className:'login-art'},h(Brand),h('div',{className:'login-copy'},h('p',{className:'eyebrow'},'SUPPORT WITH CONTEXT'),h('h1',null,'Good support starts with a better answer.'),h('p',null,'Bring your help docs and customer conversations together. Find the right context. Keep people in charge of every reply.')),h('div',{className:'login-quote'},'Grounded suggestions. Thoughtful answers. Human, always.')),h('section',{className:'login-form-side'},h('form',{className:'login-form',onSubmit:submit},h('p',{className:'eyebrow'},'WELCOME BACK'),h('h2',null,'Sign in to Groundwork'),h('p',null,'Your support team is ready when you are.'),h('div',{className:'field'},h('label',{htmlFor:'email'},'Email address'),h('input',{id:'email',type:'email',autoComplete:'username',placeholder:'you@company.com',required:true,value:email,onChange:e=>setEmail(e.target.value)})),h('div',{className:'field'},h('label',{htmlFor:'password'},'Password'),h('input',{id:'password',type:'password',autoComplete:'current-password',placeholder:'Enter your password',required:true,value:password,onChange:e=>setPassword(e.target.value)})),h('button',{className:'btn btn-primary',type:'submit',disabled:busy},busy?'Signing in…':'Sign in →'),h('div',{className:'error','aria-live':'polite'},error),h('div',{className:'demo-logins'},h('p',null,'DEMO WORKSPACES · CLICK TO FILL'),h('div',{className:'demo-buttons'},['admin','agent','customer'].map(role=>h('button',{type:'button',key:role,onClick:()=>demo(role)},role[0].toUpperCase()+role.slice(1))))))));
}

function Sidebar({user,view,setView,onLogout}){
  const agent=isAgent(user);
  return h('aside',{className:'sidebar'},h(Brand),h('div',null,h('div',{className:'nav-label'},'WORKSPACE'),h('nav',{className:'nav'},h('button',{className:view==='inbox'?'active':'',onClick:()=>setView('inbox')},h('span',{className:'ico'},'▤'),agent?'Inbox':'My tickets'),agent&&h('button',{className:view==='documents'?'active':'',onClick:()=>setView('documents')},h('span',{className:'ico'},'▧'),'Help documents'))),h('div',{className:'side-bottom'},h('div',{className:'profile'},h('span',{className:'avatar'},initials(user.name)),h('div',null,h('div',{className:'profile-name'},user.name),h('div',{className:'profile-role'},user.role)),h('button',{className:'logout',title:'Sign out','aria-label':'Sign out',onClick:onLogout},'↪'))));
}

function Stat({icon,label,value,foot}){return h('div',{className:'stat'},h('span',{className:'stat-icon'},icon),h('div',{className:'stat-label'},label),h('div',{className:'stat-value'},value),h('div',{className:'stat-foot'},foot))}
function TicketRow({ticket,agent,selected,onSelect}){
  return h('article',{className:`ticket-row ${selected?'selected':''}`,onClick:onSelect,tabIndex:0,role:'button','aria-pressed':selected,onKeyDown:event=>{if(event.key==='Enter'||event.key===' '){event.preventDefault();onSelect()}}},h('div',{className:'ticket-top'},h('div',{className:'ticket-subject'},ticket.subject),h('span',{className:`pill ${ticket.status}`},statusName(ticket.status))),h('div',{className:'ticket-person'},agent?ticket.customer_name:'Support team',ticket.pending_draft>0&&h('span',{className:'priority'},' · DRAFT READY')),h('div',{className:'ticket-foot'},h('span',{className:'ticket-date'},formatDate(ticket.updated_at)),h('span',{className:`priority-level ${ticket.priority}`},`${ticket.priority} priority`)));
}
function Message({message}){
  const cls=message.kind==='draft'?'draft':message.author_role!=='customer'?'agent':'';
  return h('div',{className:`message ${cls}`},h('div',{className:'message-meta'},message.kind==='draft'&&h('div',{className:'draft-tag'},'✦ DOC-BASED DRAFT · REVIEW BEFORE SENDING'),`${message.author_name} · ${formatDate(message.created_at)}`),h('div',{className:'bubble'},message.body),message.sources?.length>0&&h('div',{className:'source-list'},h('div',{className:'source-heading'},'Grounded in help docs'),message.sources.map(source=>h('article',{className:'source-card',key:source.label},h('div',{className:'source-card-title'},h('span',{className:'source-label'},`[${source.label}]`),source.name),h('p',null,source.excerpt)))));
}

function ReplyBox({ticketId,draft,agent,onSent,notify}){
  const[text,setText]=useState(draft?.body||'');const[busy,setBusy]=useState(false);
  async function submit(event){event.preventDefault();if(!text.trim())return;setBusy(true);try{await api(`/api/tickets/${ticketId}/replies`,{method:'POST',body:JSON.stringify({message:text.trim(),draftId:draft?.id})});setText('');notify('Reply sent.');onSent()}catch(err){notify(err.message,true)}finally{setBusy(false)}}
  return h('form',{className:'reply-box',onSubmit:submit},draft&&h('div',{className:'review-banner'},h('strong',null,'Human review required'),h('span',null,'Edit the suggested reply below, then approve it by sending.')),h('textarea',{placeholder:draft?'Review and edit the suggested response…':'Write a reply…',required:true,maxLength:6000,value:text,onChange:e=>setText(e.target.value),'aria-label':draft?'Edit the AI suggested reply':'Write your reply'}),h('div',{className:'reply-actions'},h('span',{className:'reply-hint'},agent?'Nothing is sent until you approve it.':'Your message is visible to the support team.'),h('button',{type:'submit',className:'btn btn-primary',disabled:busy},busy?'Sending…':`${draft?'Approve & send':'Send message'} →`)));
}

function Thread({ticket,agent,onStatus,queueDraft,notify,onSent}){
  const[busy,setBusy]=useState(false);const drafts=ticket.messages.filter(message=>message.kind==='draft'&&!message.approved);const draft=drafts.at(-1);
  async function makeDraft(){setBusy(true);try{const{jobId}=await api(`/api/tickets/${ticket.id}/draft`,{method:'POST',body:'{}'});notify('Finding relevant help content…');for(let i=0;i<100;i++){await new Promise(resolve=>setTimeout(resolve,800));const{job}=await api(`/api/jobs/${jobId}`);if(job.status==='done'){notify('Draft is ready for review.');queueDraft();return}if(job.status==='failed'){notify(job.error||'Draft generation failed.',true);return}}notify('Draft is still processing. Check back shortly.')}catch(err){notify(err.message,true)}finally{setBusy(false)}}
  return h('section',{className:'panel thread'},h('div',{className:'thread-summary'},h('h2',null,ticket.subject),h('div',{className:'thread-meta'},h('span',{className:`pill ${ticket.status}`},statusName(ticket.status)),h('span',null,'·'),h('span',null,agent?ticket.customer_name:'Support team'),agent&&h('span',null,`· ${ticket.assignee_name||'Unassigned'}`),h('span',{className:'thread-tools'},agent&&h('button',{className:'btn btn-soft',onClick:makeDraft,disabled:busy},busy?'Preparing…':'✦ Draft from docs'))),agent&&h('div',{className:'thread-meta',style:{marginTop:12}},h('label',{htmlFor:'status-select'},'Status '),h('select',{id:'status-select',value:ticket.status,onChange:e=>onStatus(e.target.value)},[['open','Open'],['in_progress','In progress'],['waiting','Waiting'],['resolved','Resolved']].map(([value,label])=>h('option',{key:value,value},label))))),h('div',{className:'thread-messages'},ticket.messages.map(message=>h(Message,{key:message.id,message}))),h(ReplyBox,{key:`${ticket.id}-${draft?.id||'reply'}`,ticketId:ticket.id,draft,agent,onSent,notify}));
}

function NewTicketModal({onClose,onCreated,notify}){
  const[subject,setSubject]=useState('');const[message,setMessage]=useState('');const[busy,setBusy]=useState(false);
  async function submit(event){event.preventDefault();setBusy(true);try{const{ticket}=await api('/api/tickets',{method:'POST',body:JSON.stringify({subject,message})});onCreated(ticket);notify('Ticket created.')}catch(err){notify(err.message,true);setBusy(false)}}
  return h('div',{className:'modal-backdrop',onMouseDown:e=>{if(e.target===e.currentTarget)onClose()}},h('form',{className:'modal',onSubmit:submit},h('h2',null,'Start a conversation'),h('p',null,'Tell us what you need help with. A support agent will get back to you.'),h('div',{className:'field'},h('label',{htmlFor:'ticket-subject'},'Subject'),h('input',{id:'ticket-subject',maxLength:160,required:true,placeholder:'A short summary',value:subject,onChange:e=>setSubject(e.target.value)})),h('div',{className:'field'},h('label',{htmlFor:'ticket-message'},'How can we help?'),h('textarea',{id:'ticket-message',required:true,maxLength:6000,placeholder:'Include any details that might help us understand…',value:message,onChange:e=>setMessage(e.target.value)})),h('div',{className:'modal-actions'},h('button',{type:'button',className:'btn',onClick:onClose},'Cancel'),h('button',{type:'submit',className:'btn btn-primary',disabled:busy},busy?'Creating…':'Create ticket →'))));
}

function Documents({documents,onUpload,notify}){
  const inputRef=useRef(null);const[uploading,setUploading]=useState(false);
  async function selectFile(event){const file=event.target.files?.[0];if(!file)return;setUploading(true);try{await onUpload(file);notify('Help document added.')}catch(err){notify(err.message,true)}finally{setUploading(false);event.target.value=''}}
  return h('section',{className:'documents'},h('div',{className:'heading-row'},h('div',null,h('p',{className:'eyebrow'},'KNOWLEDGE BASE'),h('h1',null,'Help documents'),h('p',{className:'subheading'},'Give support drafts reliable source material from your own help content.'))),h('div',{className:'upload-box'},h('h3',null,'Add a help document'),h('p',null,'Upload plain text or Markdown. Documents are split into searchable passages.'),h('input',{ref:inputRef,type:'file',accept:'.txt,.md,text/plain,text/markdown',hidden:true,onChange:selectFile}),h('button',{className:'btn btn-primary',onClick:()=>inputRef.current?.click(),disabled:uploading},uploading?'Uploading…':'＋ Choose a .txt or .md file')),h('div',{className:'panel'},h('div',{className:'panel-head'},h('h2',null,'Knowledge sources'),h('span',null,`${documents.length} documents`)),h('div',{className:'doc-list',style:{padding:12}},documents.length?documents.map(doc=>h('div',{className:'doc-row',key:doc.id},h('div',{className:'doc-icon'},'▧'),h('div',null,h('div',{className:'doc-name'},doc.name),h('div',{className:'doc-meta'},`Added by ${doc.uploaded_by} · ${formatDate(doc.created_at)}`)),h('span',{className:'doc-chunks'},`${doc.chunks} passages`))):h('div',{className:'empty'},'No documents yet. Add a guide or FAQ to get started.'))),h('p',{className:'subheading',style:{marginTop:14}},'Drafts stay private to agents until a human reviews and sends a reply.'));
}

function Dashboard({user,notify}){
  const[view,setView]=useState('inbox');const[filter,setFilter]=useState('all');const[priorityFilter,setPriorityFilter]=useState('all');const[search,setSearch]=useState('');const[tickets,setTickets]=useState([]);const[selected,setSelected]=useState(null);const[ticket,setTicket]=useState(null);const[documents,setDocuments]=useState([]);const[showNew,setShowNew]=useState(false);const[refresh,setRefresh]=useState(0);const[docRefresh,setDocRefresh]=useState(0);const agent=isAgent(user);
  const refreshTickets=useCallback(async()=>{const params=new URLSearchParams();if(filter!=='all')params.set('status',filter);if(priorityFilter!=='all')params.set('priority',priorityFilter);if(search.trim())params.set('q',search.trim());const query=params.toString();try{const data=await api(`/api/tickets${query?`?${query}`:''}`);setTickets(data.tickets)}catch(err){notify(err.message,true)}},[filter,priorityFilter,search,notify]);
  const loadTicket=useCallback(async(id)=>{if(!id){setTicket(null);return}try{const data=await api(`/api/tickets/${id}`);setTicket(data.ticket)}catch(err){notify(err.message,true)}},[notify]);
  useEffect(()=>{refreshTickets()},[refreshTickets,refresh]);
  useEffect(()=>{loadTicket(selected)},[selected,loadTicket,refresh]);
  useEffect(()=>{if(view!=='documents'||!agent)return;api('/api/documents').then(data=>setDocuments(data.documents)).catch(err=>notify(err.message,true))},[view,agent,docRefresh,notify]);
  useEffect(()=>{const events=new EventSource('/api/events');const onTicket=()=>setRefresh(n=>n+1);const onDocs=()=>setDocRefresh(n=>n+1);events.addEventListener('ticket.created',onTicket);events.addEventListener('ticket.updated',event=>{const data=JSON.parse(event.data);if(data.error)notify(data.error,true);else if(data.message)notify(data.message);onTicket()});events.addEventListener('documents.updated',onDocs);return()=>events.close()},[notify]);
  async function updateStatus(status){try{await api(`/api/tickets/${ticket.id}`,{method:'PATCH',body:JSON.stringify({status})});notify('Ticket status updated.');setRefresh(n=>n+1)}catch(err){notify(err.message,true)}}
  async function uploadDocument(file){const text=await file.text();await api('/api/documents',{method:'POST',body:JSON.stringify({name:file.name,text})});setDocRefresh(n=>n+1)}
  const open=tickets.filter(item=>['open','in_progress'].includes(item.status)).length;const pending=tickets.filter(item=>Number(item.pending_draft)>0).length;const resolved=tickets.filter(item=>item.status==='resolved').length;
  const pageContent=view==='documents'&&agent
    ?h(Documents,{documents,onUpload:uploadDocument,notify})
    :h(React.Fragment,null,
      h('div',{className:'heading-row'},
        h('div',null,
          h('p',{className:'eyebrow'},agent?'CUSTOMER EXPERIENCE':'YOUR ACCOUNT'),
          h('h1',null,agent?'Support inbox':'Your support'),
          h('p',{className:'subheading'},agent?'Every conversation, with the context to move it forward.':'See the latest on your conversations with our team.')
        ),
        !agent&&h('button',{className:'btn btn-primary',onClick:()=>setShowNew(true)},'＋ New ticket')
      ),
      h('div',{className:'cards'},
        h(Stat,{icon:'◷',label:agent?'Active tickets':'In progress',value:open,foot:'Open and in progress'}),
        h(Stat,{icon:'✦',label:'Drafts to review',value:pending,foot:'Human approval required'}),
        h(Stat,{icon:'✓',label:'Resolved',value:resolved,foot:'Closed conversations'}),
        h(Stat,{icon:'↗',label:agent?'Customers':'Total tickets',value:agent?new Set(tickets.map(item=>item.customer_id)).size:tickets.length,foot:agent?'Across your queue':'All conversations'})
      ),
      h('div',{className:'board'},
        h('section',{className:'panel'},
          h('div',{className:'panel-head'},h('h2',null,agent?'All conversations':'Conversations'),h('span',null,`${tickets.length} total`)),
          h('div',{className:'filters'},[['all','All'],['open','Open'],['in_progress','In progress'],['waiting','Waiting'],['resolved','Resolved']].map(([key,label])=>h('button',{key,className:`filter ${filter===key?'active':''}`,onClick:()=>{setFilter(key);setSelected(null)}},label))),
          h('div',{className:'ticket-controls'},h('label',{className:'search-wrap'},h('span',{className:'sr-only'},'Search tickets'),h('span',{className:'search-icon','aria-hidden':true},'⌕'),h('input',{className:'search',type:'search',placeholder:'Search subject, customer, or message',value:search,onChange:e=>setSearch(e.target.value)})),h('label',{className:'priority-filter'},h('span',null,'Priority'),h('select',{value:priorityFilter,onChange:e=>setPriorityFilter(e.target.value)},[['all','Any priority'],['high','High'],['normal','Normal'],['low','Low']].map(([value,label])=>h('option',{key:value,value},label))))),
          h('div',{className:'ticket-list'},tickets.length?tickets.map(item=>h(TicketRow,{key:item.id,ticket:item,agent,selected:selected===item.id,onSelect:()=>setSelected(item.id)})):h('div',{className:'empty'},search||priorityFilter!=='all'?'No tickets match these filters.':'No tickets here yet.'))
        ),
        ticket
          ?h(Thread,{ticket,agent,onStatus:updateStatus,queueDraft:()=>setRefresh(n=>n+1),notify,onSent:()=>setRefresh(n=>n+1)})
          :h('section',{className:'panel thread',id:'thread'},h('div',{className:'thread-placeholder'},h('div',{className:'big'},'✳'),'Select a conversation to view its details'))
      )
    );
  return h('div',{className:'shell'},
    h(Sidebar,{user,view,setView,onLogout:async()=>{await api('/api/logout',{method:'POST'});window.location.reload()}}),
    h('main',{className:'main'},
      h('header',{className:'topbar'},
        h('div',{className:'crumb'},'Workspace ',h('span',{style:{margin:'0 7px',color:'#bdc5bf'}},'/'),h('b',null,view==='documents'?'Help documents':agent?'Support inbox':'My tickets')),
        h('div',{className:'live'},h('span',{className:'live-dot'}),'Live updates')
      ),
      h('section',{className:'content'},pageContent)
    ),
    showNew&&h(NewTicketModal,{onClose:()=>setShowNew(false),onCreated:newTicket=>{setShowNew(false);setFilter('all');setSelected(newTicket.id);setRefresh(n=>n+1)},notify})
  );
}

function App(){
  const[user,setUser]=useState(null);const[loading,setLoading]=useState(true);const[toastMessage,setToastMessage]=useState(null);
  const notify=useCallback((text,bad=false)=>setToastMessage({text,bad}),[]);
  useEffect(()=>{api('/api/me').then(data=>setUser(data.user)).catch(()=>setUser(null)).finally(()=>setLoading(false))},[]);
  async function login(email,password){const data=await api('/api/login',{method:'POST',body:JSON.stringify({email,password})});setUser(data.user)}
  if(loading)return h('div',{className:'loading-mark'},'G');
  return h(React.Fragment,null,user?h(Dashboard,{user,notify}):h(Login,{onLogin:login}),h('div',{id:'toast-region','aria-live':'polite'},h(Toast,{message:toastMessage,onClose:()=>setToastMessage(null)})));
}

createRoot(document.getElementById('app')).render(h(React.StrictMode,null,h(App)));
