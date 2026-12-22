export interface Session { key: string; project_id: string; participant_id: string; role: string; name: string; invite?: string }
export interface Agent {
  id: string; name: string; participant: string; device_id: string; provider: string; mode: string; status: string
  owner?: string; cost_usd?: number | null; spend_limit_usd?: number | null; unreconciled_usd?: number
  model: string; capabilities: string[]; host_worker: boolean; budget: number | null
  last_seen: number; last_progress: number | null; requests: number
  input_tokens: number | null; output_tokens: number | null; reason: string | null
}
export interface Device { id: string; name: string; participant: string; status: string; last_seen: number }
export interface Checkpoint { completed?: string; remaining?: string; branch?: string; commit?: string; commit_scope?: string; files?: string[]; tests?: string; blockers?: string; decisions?: string; pull_request?: string; at: number }
export interface Task {
  id: string; title: string; description: string; acceptance: string; capabilities: string[]; dependencies: string[]
  priority: number; status: string; agent_id: string | null; updated_at: number; version: number
  checkpoint: Checkpoint | null; reason: string | null; reviewed: boolean; attempts: number; tried: string[]
}
export interface Event {
  seq: number; id: string; at: number; type: string; text: string
  task_id?: string; sender_id?: string; recipient_id?: string; correlation_id?: string
}
export interface Project {
  id: string; name: string; prompt: string; repository: string; demo: boolean; status: string
  mode: string; team_size: number; agents: Agent[]; devices: Device[]; tasks: Task[]; events: Event[]
  participant: {id:string;name:string;role:string}
  decisions: { text: string; at: number }[]; heartbeat: { suspect: number; offline: number }
}
export const label = (value: string) => value.replace(/[._]/g, ' ').replace(/^./, char => char.toUpperCase())
export const modeLabel = (value:string) => value === 'mock' ? 'Simulated' : ['codex','claude','antigravity'].includes(value) ? 'Automated' : label(value)
export const time = (value?: number | null) => value ? new Date(value * 1000).toLocaleTimeString([], {hour: '2-digit', minute: '2-digit', second: '2-digit'}) : '—'
export const active = (task: Task) => ['in_progress','recovering'].includes(task.status)
export const needsRecovery = (event: Event) => /flagged|reassigned|failed|quota_exhausted|rate_limited|offline|unresponsive/.test(event.type)
export const percent = (tasks: Task[]) => tasks.length ? Math.round(100 * tasks.filter(task => task.status === 'completed').length / tasks.length) : 0
export function recoverableWorkers(task: Task, agents: Agent[]) {
  return agents.filter(agent => agent.status === 'idle'
    && !task.tried.includes(agent.id)
    && task.capabilities.every(skill => agent.capabilities.includes(skill))
    && (agent.budget === null || agent.requests < agent.budget)
    && (agent.spend_limit_usd == null || agent.spend_limit_usd - (agent.cost_usd ?? 0) - (agent.unreconciled_usd ?? 0) >= 0.01))
}
export function mergeEvents(previous: Event[], current: Event[]) {
  const byId = new Map([...previous, ...current].map(event => [event.id, event]))
  return [...byId.values()].sort((a, b) => a.seq - b.seq).slice(-1000)
}
