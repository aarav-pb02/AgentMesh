import {useEffect,useState,type FormEvent} from 'react'
import {createRoot} from 'react-dom/client'
import {Activity, ArrowRight, Bot, ChevronDown, CircleHelp, ClipboardList, Command, Cpu, FlaskConical, GitBranch, LayoutGrid, ListChecks, LogOut, Menu, MessageSquare, Network as NetworkIcon, Pause, Play, Plus, RotateCcw, Search, Settings, ShieldCheck, TriangleAlert, X} from 'lucide-react'
import {Agents,Board,Brand,Button,EntryForm,Feed,Landing,Panel,Stat,Status,type Entry} from './components'
import {AgentModal,Connections,Recovery,Repository,Resources,TaskForm,TaskModal} from './details'
import {Network} from './Network'
import {active,label,percent,type Project,type Session} from './model'
import {api,subscribe,useMesh} from './store'
import './style.css'

const sections=[
 {id:'overview',title:'Overview',icon:LayoutGrid},{id:'network',title:'Agent network',icon:NetworkIcon},
 {id:'tasks',title:'Task board',icon:ClipboardList},{id:'messages',title:'Communication',icon:MessageSquare},
 {id:'recovery',title:'Recovery center',icon:RotateCcw},{id:'usage',title:'Resources',icon:Activity},
 {id:'repository',title:'Repository',icon:GitBranch},{id:'connections',title:'Connections',icon:Settings},
] as const
type Page=typeof sections[number]['id']
const descriptions:Record<Page,string>={
 overview:'Monitor workers, coordinate tasks, and keep development moving.',
 network:'See how the host, devices, and individual workers are connected.',
 tasks:'Review the plan, track assignments, and approve completed work.',
 messages:'Search project events, messages, and task updates.',
 recovery:'Inspect interrupted work and its latest checkpoint.',
 usage:'Review worker activity and configured limits.',
 repository:'Inspect the Git information saved with task checkpoints.',
 connections:'Connect laptops and register independent local workers.',
}

function Dashboard({session,project}:{session:Session;project:Project}){
 const {connected,error,setError,setSession}=useMesh()
 const [page,setPage]=useState<Page>('overview')
 const [taskId,setTaskId]=useState(''),[agentId,setAgentId]=useState(''),[taskForm,setTaskForm]=useState(false)
 const [mobile,setMobile]=useState(false),[query,setQuery]=useState(''),[type,setType]=useState(''),[busy,setBusy]=useState(false)
 const host=session.role==='host', path='/projects/'+project.id
 const navigate=(id:Page)=>{setPage(id);setMobile(false);setQuery('');setType('')}
 async function post(route:string,data:unknown){
   setBusy(true);setError('')
   try{await api(path+route,data,session)}catch(failure){setError((failure as Error).message)}finally{setBusy(false)}
 }
 const action=(value:string,task_id?:string,agent_id?:string)=>{void post('/actions',{action:value,task_id,agent_id})}
 async function importPlan(file:File){
   try{
     if(file.size>16000)throw new Error('The plan must fit within 16 KB.')
     const plan=JSON.parse(await file.text())
     if(window.confirm('Replace the unstarted draft with the imported plan?'))await post('/plan',plan)
   }catch(failure){setError((failure as Error).message)}
 }
 async function decision(event:FormEvent<HTMLFormElement>){
   event.preventDefault()
   const form=event.currentTarget
   try{await api(path+'/decisions',{text:new FormData(form).get('text')},session);form.reset()}
   catch(failure){setError((failure as Error).message)}
 }
 const task=project.tasks.find(item=>item.id===taskId),agent=project.agents.find(item=>item.id===agentId)
 const selectTask=(item:{id:string})=>setTaskId(item.id),selectAgent=(item:{id:string})=>setAgentId(item.id)
 const recovering=project.tasks.filter(item=>['flagged','recovering','failed'].includes(item.status))
 const progress=percent(project.tasks),completed=project.tasks.filter(item=>item.status==='completed').length
 const section=sections.find(item=>item.id===page)!
 const filtered=project.events.filter(event=>{
   const people=[event.sender_id,event.recipient_id].map(id=>project.agents.find(item=>item.id===id)?.name).join(' ')
   const taskName=project.tasks.find(item=>item.id===event.task_id)?.title??''
   return (!type||event.type===type)&&[event.text,label(event.type),people,taskName].join(' ').toLowerCase().includes(query.toLowerCase())
 })
 return <div className="shell"><aside className={'sidebar '+(mobile?'visible':'')}><Brand/>
   <button type="button" className="project-switch" onClick={()=>navigate('connections')}><span className="project-icon"><Command size={17}/></span>
   <span><strong>{project.name}</strong><small>{project.demo?'Simulated project':'Project workspace'}</small></span><ChevronDown size={13}/></button>
   <nav aria-label="Workspace">{sections.map(({id,title,icon:Icon})=><button key={id} className={page===id?'selected':''} onClick={()=>navigate(id)}>
   <Icon size={18}/>{title}{id==='recovery'&&recovering.length>0&&<span className="nav-count">{recovering.length}</span>}</button>)}</nav>
   <div className="sidebar-bottom"><div><span className="avatar">{session.name.slice(0,2).toUpperCase()}</span><span><strong>{session.name}</strong><small>{host?'Project host':'Participant'}</small></span></div>
   <button className="icon-button" title="Leave dashboard" aria-label="Leave dashboard" onClick={()=>setSession(null)}><LogOut size={17}/></button></div>
 </aside><div className="main-shell">
   <header className="topbar"><div><button className="icon-button mobile-toggle" onClick={()=>setMobile(!mobile)} aria-label="Open navigation"><Menu size={21}/></button>
   <span className="crumb"><span>Workspace</span><span>/</span>{section.title}</span></div><div>
   <span className={'live-state '+(connected?'connected':'')}><i/>{connected?'Live connection':'Reconnecting'}</span><button className="icon-button" title="Connection guide" aria-label="Connection guide" onClick={()=>navigate('connections')}><CircleHelp size={19}/></button></div></header>
   <main className="content"><header className="page-header"><div><div className="eyebrow"><span/>{project.demo?'Simulation workspace':project.name}</div>
   <h1>{page==='overview'?'Command center':section.title}</h1><p>{descriptions[page]}</p></div>
   <div className="headline-actions"><Status value={project.status}/>{host&&!['completed','cancelled'].includes(project.status)&&<Button primary disabled={busy}
    onClick={()=>action(project.status==='draft'?'start':project.status==='paused'?'resume':'pause')}>
    {project.status==='running'?<Pause size={16}/>:<Play size={16}/>}
    {project.status==='draft'?'Start project':project.status==='paused'?'Resume':'Pause scheduling'}</Button>}</div></header>
   {error&&<div className="notice error" role="alert"><TriangleAlert size={17}/>{error}<button className="icon-button" aria-label="Dismiss error" onClick={()=>setError('')}><X size={16}/></button></div>}
   {page==='overview'&&<>
    <div className="stat-grid">
     <Stat title="Connected devices" value={project.devices.filter(item=>item.status==='online').length} hint={project.devices.length+' registered'} color="blue" icon={Cpu}/>
     <Stat title="Active workers" value={project.agents.filter(item=>item.status==='working').length} hint={project.agents.filter(item=>item.status==='idle').length+' available'} color="violet" icon={Bot}/>
     <Stat title="Tasks completed" value={completed+' / '+project.tasks.length} hint={progress+'% project progress'} color="green" icon={ListChecks}/>
     <Stat title="Recovery queue" value={recovering.length} hint={recovering.length?'Needs attention':'No unresolved failures'} color="amber" icon={RotateCcw}/>
    </div>
    <div className="overview-grid"><Panel title="Live agent network" subtitle="Host, device and worker connections" icon={NetworkIcon}
    aside={<button className="text-button" onClick={()=>navigate('network')}>Expand <ArrowRight size={14}/></button>}>
     <Network project={project} select={selectAgent}/><div className="legend"><span><i className="green"/>Available</span><span><i className="blue"/>Working</span><span><i className="amber"/>Waiting</span><span><i className="red"/>Offline</span></div></Panel>
     <Panel title="Worker roster" subtitle={project.agents.length+' registered workers'} icon={Bot}><Agents project={project} select={selectAgent}/></Panel></div>
    {project.demo&&host&&<Panel title="Simulation controls" icon={FlaskConical} subtitle="Trigger scheduling and recovery events with simulated workers.">
     <div className="control-bar">{[['quota','Exhaust Atlas quota'],['disconnect','Disconnect Nova'],['rate_limit','Rate-limit Nova'],['failure','Fail Nova'],['reconnect','Reconnect'],['step','Save checkpoints'],['finish','Finish active tasks']]
      .map(([value,title])=><Button key={value} disabled={busy||project.status==='draft'} onClick={()=>void post('/demo',{action:value})}>{title}</Button>)}</div></Panel>}
    <div className="overview-grid bottom-grid"><Panel title="Recent activity" icon={Activity} aside={<button className="text-button" onClick={()=>navigate('messages')}>View feed <ArrowRight size={14}/></button>}>
      <Feed events={project.events.slice(-5)} project={project} compact/></Panel><Panel title="Project progress" icon={ListChecks}><div className="progress-view">
      <strong>{progress}%</strong><span>{completed} of {project.tasks.length} tasks complete</span><progress value={progress} max={100} aria-label="Project completion"/>
      {recovering.length>0?<button className="text-button warn" onClick={()=>navigate('recovery')}><TriangleAlert size={16}/> Review recovery queue</button>:<p className="muted"><ShieldCheck size={16}/> No unresolved recovery events.</p>}</div></Panel></div>
   </>}
   {page==='network'&&<><Panel title="Network topology" icon={NetworkIcon} className="large-network"><Network project={project} select={selectAgent}/></Panel>
      <Panel title="Worker roster" icon={Bot}><Agents project={project} select={selectAgent}/></Panel></>}
   {page==='tasks'&&<div className="page-stack"><Panel title="Project plan" icon={ClipboardList} subtitle={project.status==='draft'?'Review draft tasks, then start the project to approve scheduling.':project.tasks.filter(active).length+' active assignments'}
     aside={host&&project.status!=='cancelled'&&<Button onClick={()=>setTaskForm(true)}><Plus size={16}/> Add task</Button>}><details className="requirements"><summary>Project requirements</summary><p>{project.prompt}</p></details>
     {host&&project.status==='draft'&&<div className="control-bar"><label>Import a JSON plan <input type="file" accept=".json,application/json" onChange={event=>{
       const file=event.target.files?.[0];event.target.value='';if(file)void importPlan(file)
     }}/></label></div>}
     <Board project={project} select={selectTask}/>
     {host&&!['cancelled','completed'].includes(project.status)&&<div className="control-bar">
       <Button onClick={()=>{if(window.confirm('Cancel this project and end all active assignments?'))action('cancel_project')}}>Cancel project</Button>
     </div>}</Panel><Panel title="Architecture decisions" icon={GitBranch}>
       <div className="connection-body">{project.decisions.map((entry,index)=><p key={index}>{entry.text}</p>)}
       {!project.decisions.length&&<p>No decisions recorded.</p>}
       {host&&<form className="inline" onSubmit={event=>void decision(event)}><input name="text" aria-label="Architecture decision" placeholder="Record a technical decision" required maxLength={6000}/><Button>Save decision</Button></form>}</div>
     </Panel></div>}
   {page==='messages'&&<Panel title="Project event feed" icon={MessageSquare} aside={<span className="muted">{filtered.length} events</span>}>
     <div className="filters"><label><Search size={16}/><input aria-label="Search events" placeholder="Search by text, agent or task" value={query} onChange={event=>setQuery(event.target.value)}/></label>
     <select value={type} aria-label="Filter event type" onChange={event=>setType(event.target.value)}><option value="">All event types</option>
     {[...new Set(project.events.map(event=>event.type))].sort().map(kind=><option value={kind} key={kind}>{label(kind)}</option>)}</select></div>
     <Feed project={project} events={filtered}/></Panel>}
   {page==='recovery'&&<Recovery project={project} select={selectTask}/>}
   {page==='usage'&&<Resources project={project}/>}
   {page==='repository'&&<Repository project={project} select={selectTask}/>}
   {page==='connections'&&<Connections project={project} session={session}/>}
   </main></div>
   {task&&<TaskModal project={project} task={task} session={session} host={host} action={action} close={()=>setTaskId('')}/>}
   {agent&&<AgentModal agent={agent} device={project.devices.find(item=>item.id===agent.device_id)?.name} close={()=>setAgentId('')}/>}
   {taskForm&&<TaskForm project={project} close={()=>setTaskForm(false)} add={async data=>{await api(path+'/tasks',data,session)}}/>}
 </div>
}

function App(){
 const {session,project,error,setSession}=useMesh(),[entry,setEntry]=useState<Entry|null>(null)
 useEffect(()=>session?subscribe(session):undefined,[session])
 if(!session)return <><Landing open={setEntry}/>{entry&&<EntryForm mode={entry} close={()=>setEntry(null)}
 complete={joined=>{setEntry(null);setSession(joined)}}/>}</>
 if(!project)return <div className="loading"><Brand/><p>{error||'Connecting to the project host…'}</p><Button onClick={()=>setSession(null)}>Return home</Button></div>
 return <Dashboard key={project.id} session={session} project={project}/>
}
createRoot(document.getElementById('root')!).render(<App/>)
