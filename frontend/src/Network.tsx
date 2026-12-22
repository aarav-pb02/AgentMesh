import {useMemo} from 'react'
import {Background, Controls, Handle, MarkerType, Position, ReactFlow, type Edge, type Node, type NodeProps} from '@xyflow/react'
import {Bot, Laptop, Radio} from 'lucide-react'
import '@xyflow/react/dist/style.css'
import {label, type Agent, type Project} from './model'

type GraphNode = Node<{title: string; sub: string; status: string; kind: 'host'|'device'|'agent'}, 'mesh'>
function MeshNode({data}: NodeProps<GraphNode>) {
  const Icon = data.kind === 'host' ? Radio : data.kind === 'device' ? Laptop : Bot
  return <div className={'graph-node ' + data.kind}>
    {data.kind !== 'host' && <Handle type="target" position={Position.Top}/>}
    <div className={'node-icon ' + data.status}><Icon size={18}/></div>
    <div><strong>{data.title}</strong><span>{data.sub}</span></div>
    {data.kind !== 'agent' && <Handle type="source" position={Position.Bottom}/>}
    {data.kind === 'agent' && <Handle type="source" id="handoff" position={Position.Bottom}/>}
  </div>
}
const types = {mesh: MeshNode}
export function Network({project, select}: {project: Project; select: (agent: Agent)=>void}) {
  const {nodes, edges} = useMemo(() => {
    const nodes: GraphNode[] = [{id:'host', type:'mesh', position:{x:0,y:0},
      data:{title:'Central host',sub:'Orchestrator',kind:'host',status:'online'}}]
    const edges: Edge[] = []
    let offset = 0
    const widths = project.devices.map(device => Math.max(1, project.agents.filter(agent => agent.device_id === device.id).length) * 168)
    project.devices.forEach((device, index) => {
      const agents = project.agents.filter(agent => agent.device_id === device.id)
      const midpoint = offset + (widths[index]-168)/2
      nodes.push({id:device.id,type:'mesh',position:{x:midpoint,y:138},
        data:{title:device.name,sub:label(device.status),status:device.status,kind:'device'}})
      edges.push({id:'h-'+device.id,source:'host',target:device.id,style:{stroke:'#324664'}})
      agents.forEach((agent, agentIndex) => {
        nodes.push({id:agent.id,type:'mesh',position:{x:offset+agentIndex*168,y:282},
          data:{title:agent.name,sub:label(agent.status),status:agent.status,kind:'agent'}})
        const event = project.events.findLast(item => item.recipient_id === agent.id || item.sender_id === agent.id)
        const recent = !!event && Date.now()/1000-event.at < 5
        edges.push({id:'d-'+agent.id,source:device.id,target:agent.id,animated:recent,
          style:{stroke:recent ? '#4e9cff' : '#324664'}})
      })
      offset += widths[index]
    })
    nodes[0].position.x = Math.max(0, (offset-168)/2)
    const handoff = project.events.findLast(event => event.type === 'task.reassigned' && Date.now()/1000-event.at < 8)
    if (handoff?.sender_id && handoff.recipient_id && handoff.sender_id !== handoff.recipient_id) {
      edges.push({id:'handoff-'+handoff.id,source:handoff.sender_id,target:handoff.recipient_id,sourceHandle:'handoff',
        type:'smoothstep',animated:true,style:{stroke:'#f2b66d',strokeWidth:2},
        markerEnd:{type:MarkerType.ArrowClosed,color:'#f2b66d'}})
    }
    return {nodes, edges}
  }, [project])
  return <div className="network" aria-label="Live host, device and worker network">
    <ReactFlow key={project.id + ':' + nodes.length} nodes={nodes} edges={edges} nodeTypes={types} fitView fitViewOptions={{padding:.18}}
      minZoom={.18} nodesDraggable={false} nodesConnectable={false} proOptions={{hideAttribution:true}}
      onNodeClick={(_,node) => {const agent = project.agents.find(item=>item.id===node.id); if (agent) select(agent)}}>
      <Background color="#263347" gap={19}/><Controls showInteractive={false}/>
    </ReactFlow>
  </div>
}
