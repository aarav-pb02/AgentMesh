import {useEffect,useState} from 'react'
import {Copy,Download} from 'lucide-react'
import {Button} from './components'
import {type Session} from './model'
import {api,useMesh} from './store'

interface VerifiedAccess {project_id:string;participant_id:string;name:string;role:string;protocol_version:number}
function saveAccess(session:Session) {
 const file={...session,server:location.origin,protocol_version:1}
 const link=document.createElement('a')
 link.href=URL.createObjectURL(new Blob([JSON.stringify(file,null,2)],{type:'application/json'}))
 link.download='participant-access.json'
 link.click()
 setTimeout(()=>URL.revokeObjectURL(link.href),1000)
}
export function ConnectorAccess({session}:{session:Session}){
 const [show,setShow]=useState(false),[message,setMessage]=useState('')
 const path='/projects/'+session.project_id
 async function verify(){
  const access=await api<VerifiedAccess>(path+'/access',undefined,session)
  if(access.protocol_version!==1)throw new Error('Connector protocol mismatch. Update the host and connector together.')
  if(access.participant_id!==session.participant_id||access.project_id!==session.project_id)throw new Error('Session identity mismatch. Reopen your participant access file.')
  return access
 }
 async function action(kind:string){
  setMessage('')
  try{
   const access=await verify()
   if(kind==='show'){setShow(!show);setMessage('Verified participant '+access.name+' ('+access.role+').')}
   if(kind==='download'){saveAccess({...session,...access});setMessage('Validated participant access file downloaded. Keep it private.')}
   if(kind==='copy'){
    if(navigator.clipboard)await navigator.clipboard.writeText(session.key)
    else throw new Error('Clipboard is unavailable on this LAN page. Use Download participant access file.')
    setMessage('Verified connector key copied.')
   }
   if(kind==='rotate'&&window.confirm('Replace your connector key? Existing sessions using it will be disconnected. Save the new access file.')){
    const replacement=await api<Session>(path+'/access/rotate',{},session)
    saveAccess(replacement)
    useMesh.getState().setSession(replacement)
   }
  }catch(error){setShow(false);setMessage((error as Error).message)}
 }
 return <div className="page-stack">
 <p className="muted">Participant {session.name} · {session.role}. Downloading checks this session against the host first.</p>
 <div className="inline">
 <Button onClick={()=>void action('download')}><Download size={15}/> Download participant access file</Button>
 <Button onClick={()=>void action('show')}>{show?'Hide connector key':'Show connector key'}</Button>
 <Button onClick={()=>void action('rotate')}>Regenerate my connector key</Button>
 </div>
 {show&&<div className="inline"><code className="wrap">{session.key}</code><Button onClick={()=>void action('copy')}><Copy size={15}/> Copy connector key</Button></div>}
 {message&&<p role="status">{message}</p>}
 </div>
}
interface Participant {id:string;name:string;role:string}
export function ParticipantAccess({session}:{session:Session}){
 const [members,setMembers]=useState<Participant[]>([]),[message,setMessage]=useState('')
 const path='/projects/'+session.project_id
 useEffect(()=>{let active=true;api<Participant[]>(path+'/participants',undefined,session).then(items=>{if(active)setMembers(items)}).catch(error=>{if(active)setMessage(error.message)});return()=>{active=false}},[path,session])
 async function update(participant:Participant,kind:'access'|'revoke'){
  if(!window.confirm(kind==='access'?'Replace this participant key and download the new access file?':'Revoke this participant key and disconnect its sessions?'))return
  try{
   const result=await api<Session>(path+'/participants/'+participant.id+'/'+kind,{},session)
   if(kind==='access')saveAccess(result)
   setMessage(kind==='access'?'Renewed participant access file downloaded. Transfer it privately.':'Participant access revoked.')
  }catch(error){setMessage((error as Error).message)}
 }
 return <div className="page-stack"><h3>Participant access</h3><p className="muted">Repeated joins can have the same name. The participant ID identifies the session.</p>
 {members.filter(member=>member.id!==session.participant_id).map(member=><div key={member.id} className="page-stack">
 <p>{member.name} · {member.role} · <code>{member.id}</code></p><div className="inline">
 <Button onClick={()=>void update(member,'access')}>Regenerate access for {member.name}</Button>
 <Button onClick={()=>void update(member,'revoke')}>Revoke access for {member.name}</Button></div>
 </div>)}
 {message&&<p role="status">{message}</p>}
 </div>
}
