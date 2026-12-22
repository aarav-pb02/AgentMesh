import {useState,type FormEvent} from 'react'
import {Activity, Check, Copy, Cpu, Link2, Plus, RotateCcw, TriangleAlert} from 'lucide-react'
import {Bar, BarChart, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis} from 'recharts'
import {Button,Empty,Feed,Modal,Panel,Status} from './components'
import {active,label,modeLabel,recoverableWorkers,time,type Agent,type Project,type Session,type Task} from './model'
import {api} from './store'
import {ConnectionWizard} from './ConnectionWizard'

export function TaskModal({project,task,session,host,action,close}:{project:Project;task:Task;session:Session;host:boolean;action:(action:string,task?:string,agent?:string)=>void;close:()=>void}){
 const [worker,setWorker]=useState('')
 const [prompt,setPrompt]=useState(''),[report,setReport]=useState(''),[notice,setNotice]=useState('')
 const candidates=recoverableWorkers(task,project.agents)
 const assigned=project.agents.find(agent=>agent.id===task.agent_id),path='/projects/'+project.id
 const ownsAssisted=assigned?.owner===session.participant_id&&['manual','assisted'].includes(assigned.mode)&&active(task)
 async function openPrompt(){
  try {const result=await api<{prompt:string}>(path+'/tasks/'+task.id+'/prompt',undefined,session);setPrompt(result.prompt)}
  catch(error){setNotice((error as Error).message)}
 }
 async function submit(kind:string){
  try {
   await api(path+'/assisted/'+kind,{agent_id:task.agent_id,task_id:task.id,version:task.version,
      ...(kind==='block'?{reason:report}:{completed:report})},session)
   setReport('');setNotice('Report saved.')
  } catch(error){setNotice((error as Error).message)}
 }
 return <Modal title={task.title} close={close}><div className="task-detail">
 <div className="inline"><Status value={task.status}/><span>Priority {task.priority}</span><span>Assignment v{task.version}</span></div>
 <p>{task.description}</p><h3>Acceptance criteria</h3><p>{task.acceptance}</p>
 {task.dependencies.length>0&&<><h3>Dependencies</h3><p>{task.dependencies.map(id=>project.tasks.find(item=>item.id===id)?.title??id).join(', ')}</p></>}
 {task.reason&&<p className="notice"><TriangleAlert size={16}/>{task.reason}</p>}<h3>Latest checkpoint</h3>
 {task.checkpoint?<dl className="details">{Object.entries(task.checkpoint).filter(([key,value])=>value&&!['at','agent_id','task_id','version'].includes(key))
 .map(([key,value])=><div key={key}><dt>{label(key)}</dt><dd>{Array.isArray(value)?value.join(', '):String(value)}</dd></div>)}</dl>:<p className="muted">No checkpoint saved for this task.</p>}
 {task.checkpoint?.commit&&<p className="muted">{task.checkpoint.commit_scope==='uncommitted'
   ?'Changed files are uncommitted. The displayed commit does not include them. Commit reviewed changes before handing off.'
   :task.checkpoint.commit_scope==='remote_tracking'
     ?'The worker found this commit on a local remote-tracking branch. The replacement may need to fetch.'
     :'This checkpoint is local or its remote availability is unknown. Publish an authorized branch before handing it off.'}</p>}
 {(host||ownsAssisted)&&<div className="inline"><Button onClick={()=>void openPrompt()}>Show assignment prompt</Button>
 {prompt&&<Button onClick={()=>{if(navigator.clipboard)void navigator.clipboard.writeText(prompt).then(()=>setNotice('Prompt copied.')).catch(()=>setNotice('Select and copy the prompt below.'));else setNotice('Select and copy the prompt below.')}}><Copy size={15}/> Copy prompt</Button>}</div>}
 {prompt&&<textarea readOnly aria-label="Assignment prompt" value={prompt} rows={6}/>}
 {ownsAssisted&&<><textarea aria-label="Progress report" placeholder="Enter progress, results, or a blocker code" value={report} maxLength={3000} onChange={event=>setReport(event.target.value)}/>
 <div className="inline"><Button disabled={!report.trim()} onClick={()=>void submit('checkpoint')}>Save checkpoint</Button>
 <Button disabled={!report.trim()} onClick={()=>void submit('complete')}>Report completion</Button>
 <Button disabled={!['quota','budget','rate_limit','authentication','network_failure','service_failure','process_crash','provider_error','unknown'].includes(report)} onClick={()=>void submit('block')}>Report blocker</Button></div></>}
 {notice&&<p role="status">{notice}</p>}
 {host&&!['completed','cancelled'].includes(task.status)&&<div className="detail-controls">
 {(task.status==='review'||!task.reviewed)&&<Button onClick={()=>action('approve',task.id)}><Check size={15}/> Approve</Button>}
 {['flagged','failed'].includes(task.status)&&<Button onClick={()=>action('retry',task.id)}><RotateCcw size={15}/> Retry</Button>}
 {task.status==='paused'?<Button onClick={()=>action('resume_task',task.id)}>Resume task</Button>:!['failed','review'].includes(task.status)&&<Button onClick={()=>action('pause_task',task.id)}>Pause task</Button>}
 {!['failed','paused','review'].includes(task.status)&&candidates.length>0&&<div className="inline"><select aria-label="Replacement worker" value={worker} onChange={e=>setWorker(e.target.value)}><option value="">Choose worker</option>
 {candidates.map(agent=><option value={agent.id} key={agent.id}>{agent.name}</option>)}</select><Button disabled={!worker} onClick={()=>action('assign',task.id,worker)}>Assign</Button></div>}
 {task.status!=='failed'&&<Button onClick={()=>{if(window.confirm('Cancel this task and end its current assignment?'))action('cancel',task.id)}}>Cancel task</Button>}</div>}</div></Modal>}
export function TaskForm({project,close,add}:{project:Project;close:()=>void;add:(data:unknown)=>Promise<void>}){
 const [error,setError]=useState(''),[busy,setBusy]=useState(false)
 async function submit(e:FormEvent<HTMLFormElement>){e.preventDefault();setBusy(true)
 const data=new FormData(e.currentTarget)
 try{await add({title:data.get('title'),description:data.get('description'),acceptance:data.get('acceptance'),capabilities:data.getAll('capabilities'),
 dependencies:data.getAll('dependencies'),priority:Number(data.get('priority'))});close()}catch(failure){setError((failure as Error).message)}finally{setBusy(false)}}
 return <Modal title="Create task" close={close}><form className="form" onSubmit={submit}>
 <label>Title<input name="title" required maxLength={80} autoFocus/></label><label>Instructions<textarea name="description" required maxLength={6000}/></label>
 <label>Acceptance criteria<textarea name="acceptance" required maxLength={6000}/></label><div className="form-split">
 <label>Capability<select name="capabilities" required>{['frontend','backend','database','testing','review','integration'].map(skill=><option key={skill}>{skill}</option>)}</select></label>
 <label>Priority<select name="priority"><option value="1">High</option><option value="2">Normal</option><option value="3">Low</option></select></label></div>
 {project.tasks.length>0&&<label>Dependencies<select name="dependencies" multiple size={3}>{project.tasks.map(task=><option key={task.id} value={task.id}>{task.title}</option>)}</select></label>}
 {error&&<p className="form-error">{error}</p>}<Button primary disabled={busy}>Create task<Plus size={16}/></Button></form></Modal>}
export function AgentModal({agent,device,close}:{agent:Agent;device?:string;close:()=>void}){
 return <Modal title={agent.name} close={close}><div className="task-detail"><Status value={agent.status}/>
 <dl className="details">{Object.entries({Participant:agent.participant,Device:device,Provider:agent.provider,Mode:modeLabel(agent.mode),Model:agent.model||'Unknown',
 Capabilities:agent.capabilities.join(', '),'Host worker':agent.host_worker?'Yes':'No','Last heartbeat':time(agent.last_seen),
 'Last progress':time(agent.last_progress),'Request budget':agent.budget??'Unconfigured',Requests:agent.requests,Reason:agent.reason,
 }).map(([key,value])=>value!=null&&<div key={key}><dt>{key}</dt><dd>{value}</dd></div>)}</dl></div></Modal>}
export function Resources({project}:{project:Project}){
 return <div className="page-stack"><Panel title="Request distribution" subtitle="Starts counted by the scheduler for each worker." icon={Activity}>
 {project.agents.length?<div className="chart"><ResponsiveContainer width="100%" height={250}><BarChart data={project.agents}>
 <XAxis dataKey="name" stroke="#8797ae"/><YAxis allowDecimals={false} stroke="#8797ae"/><Tooltip contentStyle={{background:'#172131',border:'1px solid #344561'}}/>
 <Bar dataKey="requests" radius={[5,5,0,0]}>{project.agents.map(agent=><Cell key={agent.id} fill={agent.host_worker?'#8a84ff':'#4a97ff'}/>)}</Bar></BarChart></ResponsiveContainer></div>
 :<Empty>Usage appears when workers are connected.</Empty>}</Panel><Panel title="Worker usage" subtitle="Reported tokens and configured request caps" icon={Cpu}>
 <div className="table-wrap"><table><thead><tr><th>Agent</th><th>Mode</th><th>Workload</th><th>Requests / cap</th><th>Input tokens</th><th>Output tokens</th><th>Cost</th></tr></thead>
 <tbody>{project.agents.map(agent=><tr key={agent.id}><td>{agent.name}</td><td>{modeLabel(agent.mode)}</td><td><Status value={agent.status}/></td>
 <td>{agent.requests} / {agent.budget??'Unconfigured'}</td><td>{agent.input_tokens??'Unknown'}</td><td>{agent.output_tokens??'Unknown'}</td>
 <td>{agent.cost_usd==null?'Unknown':'$'+agent.cost_usd.toFixed(4)}{agent.spend_limit_usd!=null&&' / $'+agent.spend_limit_usd.toFixed(2)}</td></tr>)}</tbody></table></div></Panel></div>}
export function Repository({project,select}:{project:Project;select:(task:Task)=>void}){
 let link=''
 try {const url=new URL(project.repository);if(['http:','https:'].includes(url.protocol))link=url.href}catch{/* optional repository */}
 return <Panel title="Task workspaces" icon={Link2} subtitle="Branch and commit details are supplied by local connectors.">
 <p className="repository-link">{link?<a href={link} target="_blank" rel="noreferrer"><Link2 size={16}/> {project.repository}</a>:'No repository URL configured.'}</p>
 <div className="table-wrap"><table><thead><tr><th>Task</th><th>Branch</th><th>Commit</th><th>Changed files</th><th>Tests</th><th>Pull request</th><th>Blockers</th></tr></thead>
 <tbody>{project.tasks.map(task=><tr key={task.id}><td><button className="text-button" onClick={()=>select(task)}>{task.title}</button></td><td>{task.checkpoint?.branch??'—'}</td>
 <td>{task.checkpoint?.commit?.slice(0,12)??'—'}</td><td>{task.checkpoint?.files?.join(', ')??'—'}</td><td>{task.checkpoint?.tests??'—'}</td>
 <td>{task.checkpoint?.pull_request?.startsWith('https://')?<a href={task.checkpoint.pull_request} target="_blank" rel="noreferrer">Open pull request</a>:'—'}</td><td>{task.checkpoint?.blockers??'—'}</td></tr>)}</tbody></table></div></Panel>}
export function Connections({session,project}:{session:Session;project:Project}){
 const [show,setShow]=useState(false),[note,setNote]=useState(''),[invite,setInvite]=useState(session.invite??'')
 async function copy(value:string){try{await navigator.clipboard.writeText(value);setNote('Copied to clipboard.')}catch{setNote('Clipboard unavailable. Select and copy the displayed text.')}}
 async function rotate(){try{const result=await api<{invite:string}>('/projects/'+project.id+'/invite',{},session);setInvite(result.invite);setNote('Invitation renewed.')}catch(error){setNote((error as Error).message)}}
 return <div className="page-stack"><Panel title="Project access" icon={Link2}><div className="connection-body">
 <label>Project ID<div className="copy-row"><code>{project.id}</code><Button onClick={()=>void copy(project.id)}><Copy size={15}/> Copy</Button></div></label>
 {session.role==='host'&&<label>Invitation<div className="copy-row"><code>{invite||'No invitation saved in this session.'}</code>
 {invite&&<Button onClick={()=>void copy(invite)}><Copy size={15}/> Copy</Button>}<Button onClick={()=>void rotate()}>Renew invitation</Button></div></label>}
 <div className="inline"><Button onClick={()=>setShow(!show)}>{show?'Hide connector key':'Show connector key'}</Button>
 {show&&<><code className="wrap">{session.key}</code><Button onClick={()=>void copy(session.key)}><Copy size={15}/> Copy</Button></>}</div>
 {note&&<p role="status" className="muted">{note}</p>}<h3>Connect a laptop</h3><p>Run the host on its private Wi-Fi address. Join the project on the other laptop, then reveal its connector key here.</p>
 <pre>{'python -m connector --init .agentmesh/device.json\npython -m connector --server '+location.origin+' --project '+project.id}</pre>
 <p>Enter the connector key at the terminal prompt. Add workers with unique IDs to the device config.</p>
 <p>Heartbeat warning after {project.heartbeat.suspect}s. Offline and recovery after {project.heartbeat.offline}s.</p></div></Panel>
 <Panel title="Registered devices" icon={Cpu}><div className="table-wrap"><table><thead><tr><th>Device</th><th>Participant</th><th>Status</th><th>Last heartbeat</th></tr></thead>
 <tbody>{project.devices.map(device=><tr key={device.id}><td>{device.name}</td><td>{device.participant}</td><td><Status value={device.status}/></td><td>{time(device.last_seen)}</td></tr>)}</tbody></table></div></Panel><ConnectionWizard session={session}/></div>}
export function Recovery({project,select}:{project:Project;select:(task:Task)=>void}){
 const tasks=project.tasks.filter(item=>['flagged','recovering','failed'].includes(item.status))
 return <div className="page-stack"><Panel title="Unfinished work" icon={TriangleAlert}>
 {tasks.length===0?<Empty>No unfinished tasks currently require recovery.</Empty>:<div className="recovery-list">{tasks.map(task=><button key={task.id} className="recovery-card" onClick={()=>select(task)}>
 <Status value={task.status}/><strong>{task.title}</strong><p>{task.reason}</p>
 <small>Last progress {time(task.checkpoint?.at)} · Last heartbeat {time(project.agents.find(agent=>agent.id===task.agent_id)?.last_seen)}</small>
 <small>{task.checkpoint?.completed??'No saved checkpoint'}</small>{task.status!=='recovering'&&<small>Eligible: {recoverableWorkers(task,project.agents).map(agent=>agent.name).join(', ')||'None available'}</small>}</button>)}</div>}</Panel>
 <Panel title="Recovery history" icon={RotateCcw}><Feed events={project.events.filter(event=>/flagged|reassigned|failed|quota|rate_limited|offline|unresponsive/.test(event.type))} project={project}/></Panel></div>}
