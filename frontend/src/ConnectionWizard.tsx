import {useCallback,useEffect,useState,type FormEvent} from 'react'
import {Activity,Bot,Download,RefreshCw} from 'lucide-react'
import {Button,Panel} from './components'
import {label,type Session} from './model'
import {api,useMesh} from './store'

interface Provider {
 id:string;name:string;mode:string;docs:string;installed:boolean;runnable:boolean;authentication:string;detail:string;login:string
}
interface Readiness {backend:string;database:string;git:boolean;workers:number;providers:Provider[]}
interface WorkerProfile {
 id:string;name:string;provider:string;mode:string;capabilities:string[];budget:number
 host_worker:boolean;execution?:string;spend_limit_usd?:number
}
function uuid() {
 const bytes=crypto.getRandomValues(new Uint8Array(16));bytes[6]=(bytes[6]&15)|64;bytes[8]=(bytes[8]&63)|128
 const hex=[...bytes].map(value=>value.toString(16).padStart(2,'0')).join('')
 return [hex.slice(0,8),hex.slice(8,12),hex.slice(12,16),hex.slice(16,20),hex.slice(20)].join('-')
}
export function ConnectionWizard({session}:{session:Session}){
 const [info,setInfo]=useState<Readiness>(),[error,setError]=useState(''),[note,setNote]=useState('')
 const [selected,setSelected]=useState('codex'),connected=useMesh(state=>state.connected)
 const [workers,setWorkers]=useState<WorkerProfile[]>([])
 const [deviceId]=useState(uuid)
 const refresh=useCallback(async()=>{setError('')
   try{setInfo(await api<Readiness>('/projects/'+session.project_id+'/readiness',undefined,session))}
   catch(failure){setError((failure as Error).message)}
 },[session])
 useEffect(()=>{void refresh()},[refresh])
 const provider=info?.providers.find(item=>item.id===selected)
 function download(event:FormEvent<HTMLFormElement>){
   event.preventDefault();if(!provider)return
   const form=new FormData(event.currentTarget)
   const mode=form.get('assisted')?'assisted':provider.mode,spend=String(form.get('spend')??'')
   const worker:WorkerProfile={
     id:uuid(),name:String(form.get('agent')).trim(),provider:provider.name,mode,capabilities:[String(form.get('skill'))],
     budget:Number(form.get('budget')),host_worker:form.get('host_worker')==='on',
     ...(mode==='codex'?{execution:'propose_files'}:{}),
     ...(mode==='claude'&&spend?{spend_limit_usd:Number(spend)}:{}),
   }
   const adding=(event.nativeEvent as SubmitEvent).submitter?.getAttribute('value')==='add'
   if (adding || !workers.length) {
     if(!worker.name || workers.length>=12 || workers.some(item=>item.name.toLowerCase()===worker.name.toLowerCase())){
       setNote('Use a unique worker name. A device supports up to 12 workers.');return
     }
     setWorkers([...workers,worker])
     if(adding){setNote('Worker added. Configure another worker or download the device profile.');return}
   }
   const profile={device_id:deviceId,name:form.get('device'),agents:workers.length?workers:[worker]}
   const anchor=document.createElement('a')
   anchor.href=URL.createObjectURL(new Blob([JSON.stringify(profile,null,2)],{type:'application/json'}))
   anchor.download='device.json';anchor.click();setTimeout(()=>URL.revokeObjectURL(anchor.href),1000)
   setNote('Profile downloaded. Save it on the worker laptop and pass its path to worker.ps1 -Config.')
 }
 return <div className="page-stack">
 <Panel title="System readiness" subtitle="Provider and Git checks apply to the host machine." icon={Activity}
 aside={<Button onClick={()=>void refresh()}><RefreshCw size={15}/> Recheck</Button>}>
 <div className="connection-body">
 {error&&<p role="alert">{error}</p>}
 <div className="inline"><span>Backend {info?.backend??'checking'}</span><span>· Database {info?.database??'checking'}</span>
 <span>· WebSocket {connected?'connected':'reconnecting'}</span><span>· Git {info===undefined?'checking':info.git?'available':'unavailable'}</span>
 {info&&<span>· {info.workers} connected workers at last check</span>}</div>
 {info&&<div className="table-wrap"><table><thead><tr><th>Provider</th><th>Adapter</th><th>Host CLI</th><th>Sign-in</th></tr></thead>
 <tbody>{info.providers.map(item=><tr key={item.id}><td>{item.name}</td><td>{item.mode==='assisted'?'Assisted':'Automated CLI'}</td>
 <td>{item.runnable?'Available':item.installed?'Launcher detected':'Unavailable'}</td><td>{label(item.authentication)}</td></tr>)}</tbody></table></div>}
 </div></Panel>
 <Panel title="Connect a worker" icon={Bot} subtitle="Choose a provider and download a profile for the worker laptop.">
 <form className="form" onSubmit={download}>
 <label>Provider<select aria-label="Provider" value={selected} onChange={event=>{setSelected(event.target.value);setNote('')}}>
 {info?.providers.map(item=><option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
 {provider&&<div className="wizard-check"><p>{provider.detail}</p><p><a href={provider.docs} target="_blank" rel="noreferrer">Official setup and authentication</a></p>
 {provider.login&&<p>On the worker laptop, sign in with <code>{provider.login}</code>.</p>}
 <p>Check the worker laptop with <code>python -m connector.providers</code>.</p></div>}
 <p className="muted">Automated workers need an authorized local Git clone. Pass its path as <code>-Repository</code> to worker.ps1. Host checks do not test a remote worker or run an AI request.</p>
 <div className="form-split"><label>Device name<input name="device" required maxLength={80} defaultValue="Workstation"/></label>
 <label>Worker name<input name="agent" required maxLength={80} defaultValue="Builder"/></label>
 <label>Capability<select name="skill">{['frontend','backend','database','testing','review','integration'].map(skill=><option key={skill}>{skill}</option>)}</select></label>
 <label>Maximum assignments<input name="budget" type="number" required min={1} max={10000} defaultValue={5}/></label>
 {provider?.mode==='claude'&&<label>Claude spending limit (USD)<input name="spend" type="number" min=".01" max="1000" step=".01"/></label>}</div>
 {provider?.mode!=='assisted'&&<label className="wizard-check"><input type="checkbox" name="assisted"/> Use assisted mode</label>}
 {session.role==='host'&&<label className="wizard-check"><input type="checkbox" name="host_worker"/> Register as host fallback worker</label>}
 {workers.length>0&&<ul>{workers.map(worker=><li key={worker.id} className="inline">
 {worker.name} · {worker.provider} · {worker.mode} · {worker.budget} assignments
 <Button onClick={()=>setWorkers(workers.filter(item=>item.id!==worker.id))}>Remove {worker.name}</Button>
 </li>)}</ul>}
 <div className="inline">
 <button type="submit" value="add" className="button" disabled={!provider}>Add worker to device</button>
 <Button primary disabled={!provider}><Download size={16}/> {workers.length?'Download device profile':'Download worker profile'}</Button>
 </div>
 {note&&<p role="status">{note}</p>}</form></Panel></div>
}
