import {useEffect, useState, type FormEvent, type ReactNode} from 'react'
import {Activity, ArrowRight, Bot, Check, Code2, Cpu, FlaskConical, Network, Play, Plus, Radio, ShieldCheck, TriangleAlert, X} from 'lucide-react'
import {label, modeLabel, needsRecovery, time, type Agent, type Event, type Project, type Session, type Task} from './model'
import {api} from './store'

export type Entry = 'create'|'join'|'demo'|'reopen'
export function Brand(){return <div className="brand"><span className="brand-mark"><Network size={20}/></span><span>Agent<span>Mesh</span></span></div>}
export function Status({value}:{value:string}){return <span className={'status '+value}><i/>{label(value)}</span>}
export function Button({children,onClick,primary=false,disabled=false}:{children:ReactNode;onClick?:()=>void;primary?:boolean;disabled?:boolean}){
 return <button type={onClick?'button':'submit'} className={'button '+(primary?'primary':'')} onClick={onClick} disabled={disabled}>{children}</button>}
export function Panel({title,subtitle,icon:Icon,children,aside,className=''}:{title:string;subtitle?:string;icon?:typeof Activity;children:ReactNode;aside?:ReactNode;className?:string}){
 return <section className={'panel '+className}><header className="panel-head"><div><h2>{Icon&&<Icon size={17}/>} {title}</h2>{subtitle&&<p>{subtitle}</p>}</div>{aside}</header>{children}</section>}
export function Empty({children}:{children:ReactNode}){return <p className="empty">{children}</p>}
export function Modal({title,close,children}:{title:string;close:()=>void;children:ReactNode}){
 useEffect(()=>{const handler=(e:KeyboardEvent)=>{if(e.key==='Escape')close()};window.addEventListener('keydown',handler);return()=>window.removeEventListener('keydown',handler)},[close])
 return <div className="scrim" onClick={close}><section className="modal" role="dialog" aria-modal="true" aria-label={title} onClick={e=>e.stopPropagation()}>
 <div className="modal-head"><h2>{title}</h2><button className="icon-button" onClick={close} aria-label="Close"><X size={20}/></button></div>{children}</section></div>}
export function EntryForm({mode,close,complete}:{mode:Entry;close:()=>void;complete:(session:Session)=>void}){
 const [busy,setBusy]=useState(false),[error,setError]=useState('')
 async function importAccess(file:File) {
   setBusy(true);setError('')
   try {
     if(file.size>16000)throw new Error()
     const record=JSON.parse(await file.text())
     if(typeof record.project_id!=='string'||typeof record.key!=='string')throw new Error()
     const verified=await api<Project>('/projects/'+encodeURIComponent(record.project_id),undefined,
       {key:record.key,project_id:record.project_id,name:'',role:'',participant_id:''})
     complete({key:record.key,project_id:verified.id,name:verified.participant.name,
       role:verified.participant.role,participant_id:verified.participant.id,
       ...(verified.participant.role==='host'&&typeof record.invite==='string'?{invite:record.invite}:{})})
   } catch {setError('Could not open this access file. Choose the renewed participant JSON for this host.')}
   finally {setBusy(false)}
 }
 async function submit(e:FormEvent<HTMLFormElement>){
   e.preventDefault();setBusy(true);setError('')
   const form=new FormData(e.currentTarget), value=(k:string)=>String(form.get(k)??'')
   try {
     if(mode==='reopen'){
       const project_id=value('project'),key=value('invite')
       const project=await api<Project>('/projects/'+encodeURIComponent(project_id),undefined,{key,project_id,name:'',role:'',participant_id:''})
       complete({key,project_id,name:project.participant.name,role:project.participant.role,participant_id:project.participant.id})
       return
     }
     const session=mode==='join'?await api<Session>('/projects/'+encodeURIComponent(value('project'))+'/join',{invite:value('invite'),participant:value('participant')})
       :await api<Session>('/projects',{name:mode==='demo'?'Task Management Studio':value('name'),prompt:mode==='demo'?
         'Build a task management website with an accessible dashboard, task API, persistent database and automated tests.':value('prompt'),
         deployment_key:value('deployment_key'),participant:value('participant'),demo:mode==='demo',
         repository:value('repository'),team_size:Number(value('team_size')||5),mode:value('mode')||'team'})
     complete(session)
   } catch(failure){setError((failure as Error).message)} finally{setBusy(false)}
 }
 return <Modal title={mode==='reopen'?'Open a saved project':mode==='join'?'Join a project':mode==='demo'?'Launch a simulated demo':'Create a project'} close={close}><form className="form" onSubmit={submit}>
 {mode==='reopen'&&<label>Import private access file<input type="file" accept=".json,application/json" disabled={busy}
   onChange={event=>{const file=event.target.files?.[0];event.target.value='';if(file)void importAccess(file)}}/></label>}
 {mode==='demo'&&<p className="muted">Five simulated workers use the live scheduler and recovery engine. No provider account is needed.</p>}
 {mode!=='reopen'&&<label>Display name<input name="participant" defaultValue={mode==='join'?'':'Host'} autoFocus required maxLength={80}/></label>}
 {mode==='join'||mode==='reopen'?<><label>Project ID<input name="project" required/></label><label>{mode==='reopen'?'Project access key':'Invitation key'}<input name="invite" type="password" required/></label></>:<>
 <label>Server deployment token<input type="password" name="deployment_key" required autoComplete="off"/></label>
 {mode==='create'&&<><label>Project name<input name="name" required maxLength={80}/></label>
 <label>Project requirements<textarea name="prompt" required maxLength={6000} rows={4}/></label>
 <div className="form-split"><label>Operating mode<select name="mode"><option value="team">Distributed team</option><option value="single_device">Single device</option></select></label>
 <label>Team size<input type="number" name="team_size" min={1} max={6} defaultValue={5}/></label></div>
 <label>Repository URL (optional)<input name="repository" type="url" maxLength={350} placeholder="https://github.com/team/project"/></label></>}</>}
 {error&&<p className="form-error" role="alert">{error}</p>}
 <Button primary disabled={busy}>{busy?'Connecting…':mode==='reopen'?'Open project':mode==='join'?'Join project':mode==='demo'?'Launch demo':'Review task plan'}<ArrowRight size={16}/></Button></form></Modal>}
export function Landing({open}:{open:(mode:Entry)=>void}){
 return <div className="landing"><header><Brand/><div className="inline"><button className="text-button" onClick={()=>open('reopen')}>Open saved project</button><button className="text-button" onClick={()=>open('join')}>Join a project <ArrowRight size={15}/></button></div></header>
 <main className="landing-body"><section className="landing-copy"><span className="landing-kicker"><Radio size={15}/> Agent orchestration workspace</span>
 <h1>Keep your AI<br/>team <em>moving.</em></h1><p>Coordinate coding agents across devices, follow their work in real time, and recover unfinished tasks when an agent goes offline.</p>
 <div className="landing-actions"><Button primary onClick={()=>open('create')}><Plus size={17}/> Create project</Button><Button onClick={()=>open('demo')}><Play size={16}/> Launch demo</Button></div></section>
 <div className="landing-visual" aria-label="One host coordinates multiple AI workers"><div className="schematic"><div className="orbit orbit-one"/><div className="orbit orbit-two"/><div className="orbit orbit-three"/>
 <div className="diagram-dot one"><Code2 size={24}/><small>Frontend</small></div><div className="diagram-dot two"><Cpu size={24}/><small>Backend</small></div>
 <div className="diagram-dot three"><FlaskConical size={24}/><small>Testing</small></div><div className="diagram-hub"><Network size={35}/><strong>Central host</strong></div></div></div></main>
 <div className="landing-foot">{[{icon:Network,title:'One or many devices',text:'Run workers on a single laptop or collaborate over your local network.'},
 {icon:Activity,title:'Live project state',text:'See assignments, agent messages and saved checkpoints as they happen.'},
 {icon:ShieldCheck,title:'Automatic recovery',text:'Transfer unfinished work to an eligible worker with the latest checkpoint.'}].map(({icon:Icon,title,text})=><div key={title}><Icon size={21}/><h2>{title}</h2><p>{text}</p></div>)}</div></div>}
export function Stat({title,value,hint,color,icon:Icon}:{title:string;value:number|string;hint:string;color:string;icon:typeof Cpu}){
 return <div className="stat"><div className="stat-top"><span>{title}</span><span className={'stat-icon '+color}><Icon size={17}/></span></div><strong>{value}</strong><small>{hint}</small></div>}
export function Feed({events,project,compact=false}:{events:Event[];project:Project;compact?:boolean}){
 const names=new Map(project.agents.map(agent=>[agent.id,agent.name])),tasks=new Map(project.tasks.map(task=>[task.id,task.title]))
 if(!events.length)return <Empty>No matching activity yet.</Empty>
 return <div className={'activity-list '+(compact?'compact':'')}>{[...events].reverse().map(event=>{
 const from=event.sender_id&&names.get(event.sender_id),to=event.recipient_id&&names.get(event.recipient_id)
 return <article key={event.id} className="event"><span className={'event-icon '+(needsRecovery(event)?'warn':event.type.includes('completed')?'success':'')}>
 {needsRecovery(event)?<TriangleAlert size={15}/>:event.type.includes('completed')?<Check size={15}/>:<Activity size={15}/>}</span>
 <div><strong>{label(event.type)}{from&&<small> · {from}{to&&' → '+to}</small>}</strong><p>{event.text}</p>{!compact&&event.task_id&&<small>{tasks.get(event.task_id)}</small>}</div><time>{time(event.at)}</time></article>})}</div>}
export function Agents({project,select}:{project:Project;select:(agent:Agent)=>void}){
 if(!project.agents.length)return <Empty>Connect a device to register its first worker.</Empty>
 return <div className="agent-roster">{project.agents.map(agent=><button className="agent-row" key={agent.id} onClick={()=>select(agent)}>
 <span className={'worker-icon '+agent.status}><Bot size={18}/></span><div><strong>{agent.name}</strong><small>{agent.capabilities.map(label).join(' / ')} · {modeLabel(agent.mode)}</small></div><Status value={agent.status}/></button>)}</div>}
export function Board({project,select}:{project:Project;select:(task:Task)=>void}){
 const columns=[['Pending','pending'],['In progress','in_progress'],['Blocked','blocked,paused'],['Flagged','flagged,failed'],['Recovering','recovering'],['Under review','review'],['Completed','completed,cancelled']]
 return <div className="board">{columns.map(([title,states])=>{const tasks=project.tasks.filter(task=>states.split(',').includes(task.status))
 return <div className="board-column" key={title}><div className="column-title">{title}<span>{tasks.length}</span></div>
 {tasks.map(task=><button className="task-card" key={task.id} onClick={()=>select(task)}><span className="card-top"><span className="capability">{task.capabilities.join(', ')}</span><small>P{task.priority}</small></span>
 <strong>{task.title}</strong><small>{project.agents.find(agent=>agent.id===task.agent_id)?.name??'Unassigned'}</small>{task.dependencies.length>0&&<small>{task.dependencies.length} dependencies</small>}
 {task.checkpoint&&<small className="checkpoint-mini"><Check size={12}/> {time(task.checkpoint.at)}</small>}</button>)}
 {!tasks.length&&<small className="column-empty">No tasks</small>}</div>})}</div>}
