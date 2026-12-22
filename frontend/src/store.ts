import {create} from 'zustand'
import {mergeEvents, type Project, type Session} from './model'

interface State {
  session: Session | null; project: Project | null; connected: boolean; error: string
  setSession: (session: Session | null) => void; setProject: (project: Project) => void
  setConnected: (connected: boolean) => void; setError: (error: string) => void
}
let saved: Session | null = null
try { saved = JSON.parse(sessionStorage.getItem('agentmesh.session') ?? 'null') } catch { /* open landing */ }

export const useMesh = create<State>(set => ({
  session: saved, project: null, connected: false, error: '',
  setSession: session => {
    if (session) sessionStorage.setItem('agentmesh.session', JSON.stringify(session))
    else sessionStorage.removeItem('agentmesh.session')
    set(state => ({session, project: state.session?.project_id === session?.project_id ? state.project : null, error: ''}))
  },
  setProject: project => set(state => ({project: {...project, events:
    mergeEvents(state.project?.id === project.id ? state.project.events : [], project.events)}})),
  setConnected: connected => set({connected}),
  setError: error => set({error}),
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
  const open = () => {
    if (disposed) return
    const scheme = location.protocol === 'https:' ? 'wss:' : 'ws:'
    socket = new WebSocket(scheme + '//' + location.host + '/api/v1' + path + '/live')
    socket.onopen = () => socket?.send(JSON.stringify({
      key: session.key, after: useMesh.getState().project?.events.at(-1)?.seq ?? 0,
    }))
    socket.onmessage = event => {
      const message = JSON.parse(event.data)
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
      if (disposed) return
      store.setConnected(false)
      if (event.code === 1008) store.setError('This project session is no longer valid.')
      else timer = setTimeout(open, Math.min(30, 2 ** attempt++) * 1000)
    }
  }
  api<Project>(path, undefined, session).then(project => {
    if (disposed) return
    store.setProject(project)
    open()
  }).catch(error => {
    if (disposed) return
    store.setError(error.message)
    open()
  })
  return () => { disposed = true; clearTimeout(timer); socket?.close(); store.setConnected(false) }
}
