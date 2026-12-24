import {create} from 'zustand'
import {mergeEvents, type Project, type Session} from './model'

interface State {
  session: Session | null; project: Project | null; connected: boolean; error: string
  setSession: (session: Session | null) => void; setProject: (project: Project) => void
  setConnected: (connected: boolean) => void; setError: (error: string) => void
  clearProject: () => void
}
let saved: Session | null = null
try { saved = JSON.parse(sessionStorage.getItem('agentmesh.session') ?? 'null') } catch { /* open landing */ }

export const useMesh = create<State>(set => ({
  session: saved, project: null, connected: false, error: '',
  setSession: session => {
    if (session) sessionStorage.setItem('agentmesh.session', JSON.stringify(session))
    else sessionStorage.removeItem('agentmesh.session')
    set(state => ({session, project: state.session?.project_id === session?.project_id
      && state.session?.participant_id === session?.participant_id && state.session?.key === session?.key
      ? state.project : null, connected:false,error: ''}))
  },
  setProject: project => set(state => ({project: {...project, events:
    mergeEvents(state.project?.id === project.id ? state.project.events : [], project.events)}})),
  setConnected: connected => set({connected}),
  setError: error => set({error}),
  clearProject: () => set({project:null,connected:false}),
}))

export async function api<T>(path: string, data?: unknown, session?: Session | null): Promise<T> {
  const response = await fetch('/api/v1' + path, {
    method: data === undefined ? 'GET' : 'POST',
    headers: {...(data === undefined ? {} : {'Content-Type':'application/json'}),
      ...(session ? {'Authorization': 'Bearer ' + session.key} : {})},
    body: data === undefined ? undefined : JSON.stringify(data),
  })
  if (!response.ok) {
    const problem = await response.json().catch(() => null)
    if(response.status===404&&path.endsWith('/access')){
      throw new Error('This host is missing access verification. Update and restart the backend.')
    }
    if (problem?.code === 'unknown_or_revoked_key') {
      throw new Error('This session key is unknown or revoked. Open your renewed access file or join again.')
    }
    throw new Error(typeof problem?.detail === 'string' ? problem.detail : 'Check the submitted fields and try again.')
  }
  return response.json() as Promise<T>
}

export function subscribe(session: Session) {
  let socket: WebSocket | undefined
  let attempt = 0
  let timer: ReturnType<typeof setTimeout>
  let disposed = false
  const store = useMesh.getState()
  const path = '/projects/' + session.project_id
  const currentSession = () => {
    const current=useMesh.getState().session
    return !disposed&&current?.project_id===session.project_id&&current?.key===session.key
  }
  const open = () => {
    if (disposed) return
    const scheme = location.protocol === 'https:' ? 'wss:' : 'ws:'
    socket = new WebSocket(scheme + '//' + location.host + '/api/v1' + path + '/live')
    socket.onopen = () => {if(currentSession())socket?.send(JSON.stringify({
      key: session.key, after: useMesh.getState().project?.events.at(-1)?.seq ?? 0,
    }))}
    socket.onmessage = event => {
      if(!currentSession())return
      const message = JSON.parse(event.data)
      if(message.type==='error'&&message.fatal){
        store.clearProject()
        store.setError(message.error ?? 'This session was rejected. Reopen a current access file.')
      }
      if (message.type === 'replay') {
        const project = useMesh.getState().project
        if (project) store.setProject({...project, events: message.data})
      }
      if (message.type === 'snapshot') {
        attempt = 0
        store.setConnected(true)
        store.setProject(message.data)
      }
    }
    socket.onclose = event => {
      if (!currentSession()) return
      store.setConnected(false)
      if (event.code === 1008) {
        store.clearProject()
        store.setError('This project session is no longer valid. Reopen your current access file or join again.')
      }
      else timer = setTimeout(open, Math.min(30, 2 ** attempt++) * 1000)
    }
  }
  api<Project>(path, undefined, session).then(project => {
    if (!currentSession()) return
    store.setProject(project)
    open()
  }).catch(error => {
    if (!currentSession()) return
    store.clearProject()
    store.setError(error.message)
    if(error instanceof TypeError)open()
  })
  return () => { disposed = true; clearTimeout(timer); socket?.close(); store.setConnected(false) }
}
