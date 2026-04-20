'use client'

import { AgentName, AgentStatus, AGENT_META } from '@/lib/types'
import clsx from 'clsx'

interface Props {
  agentStatus: Record<AgentName, AgentStatus>
  currentNode: string
  txCount: number
  bugCount: number
}

const GRAPH_NODES = [
  { id: 'initialize_audit', label: 'Init', x: 50, y: 50, type: 'system' },
  { id: 'fund_agents',      label: 'Fund', x: 50, y: 140, type: 'system' },
  { id: 'agent_ui',         label: 'UI',   x: 10,  y: 240, type: 'agent', agent: 'agent_ui' as AgentName },
  { id: 'agent_sec',        label: 'SEC',  x: 37,  y: 240, type: 'agent', agent: 'agent_sec' as AgentName },
  { id: 'agent_perf',       label: 'PERF', x: 64,  y: 240, type: 'agent', agent: 'agent_perf' as AgentName },
  { id: 'agent_logic',      label: 'LOGIC',x: 90,  y: 240, type: 'agent', agent: 'agent_logic' as AgentName },
  { id: 'aggregate_bugs',   label: 'Aggregate', x: 50, y: 330, type: 'system' },
  { id: 'verify_bugs',      label: 'Verify',    x: 50, y: 390, type: 'system' },
  { id: 'pay_rewards',      label: 'Pay',        x: 50, y: 450, type: 'system' },
  { id: 'generate_report',  label: 'Report',     x: 50, y: 510, type: 'system' },
]

function getNodeStatus(nodeId: string, currentNode: string, agentStatus: Record<AgentName, AgentStatus>): AgentStatus {
  if (nodeId.startsWith('agent_')) {
    return agentStatus[nodeId as AgentName] ?? 'pending'
  }
  if (nodeId === currentNode) return 'running'

  const ORDER = ['initialize_audit','fund_agents','agent_ui','aggregate_bugs','verify_bugs','pay_rewards','generate_report']
  const currentIdx = ORDER.indexOf(currentNode)
  const nodeIdx = ORDER.indexOf(nodeId)
  if (nodeIdx < currentIdx) return 'done'
  return 'pending'
}

const STATUS_STYLES: Record<AgentStatus, string> = {
  pending: 'bg-[#1a1a2e] border-[#2d2d4e] text-slate-500',
  running: 'bg-green-500/20 border-green-500/60 text-green-300 node-running',
  done: 'bg-[#1a2a1a] border-green-900 text-green-600',
  error: 'bg-red-500/20 border-red-500/60 text-red-400',
}

export default function AgentGraph({ agentStatus, currentNode, txCount, bugCount }: Props) {
  return (
    <div className="bg-[#111118] border border-[#1e1e2e] rounded-2xl p-5 h-full">
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-sm font-semibold text-white">LangGraph</h2>
        <div className="flex gap-3 text-xs text-slate-500">
          <span><span className="text-green-400 font-bold">{txCount}</span> txs</span>
          <span><span className="text-orange-400 font-bold">{bugCount}</span> bugs</span>
        </div>
      </div>

      {/* Grafo SVG */}
      <div className="relative">
        <svg viewBox="0 0 100 580" className="w-full" style={{ maxHeight: 520 }}>
          {/* Lineas de conexion verticales */}
          {/* init -> fund */}
          <line x1="50" y1="68" x2="50" y2="128" className={clsx('graph-line', currentNode === 'fund_agents' && 'graph-line-active')} />
          {/* fund -> agentes (fan-out) */}
          <line x1="50" y1="158" x2="16" y2="228" className="graph-line" />
          <line x1="50" y1="158" x2="43" y2="228" className="graph-line" />
          <line x1="50" y1="158" x2="70" y2="228" className="graph-line" />
          <line x1="50" y1="158" x2="94" y2="228" className="graph-line" />
          {/* agentes -> aggregate (fan-in) */}
          <line x1="16" y1="258" x2="50" y2="318" className="graph-line" />
          <line x1="43" y1="258" x2="50" y2="318" className="graph-line" />
          <line x1="70" y1="258" x2="50" y2="318" className="graph-line" />
          <line x1="94" y1="258" x2="50" y2="318" className="graph-line" />
          {/* aggregate -> verify -> pay -> report */}
          <line x1="50" y1="348" x2="50" y2="378" className="graph-line" />
          <line x1="50" y1="408" x2="50" y2="438" className="graph-line" />
          <line x1="50" y1="468" x2="50" y2="498" className="graph-line" />
        </svg>

        {/* Nodos posicionados sobre el SVG */}
        <div className="absolute inset-0">
          {GRAPH_NODES.map(node => {
            const status = getNodeStatus(node.id, currentNode, agentStatus)
            const isAgent = node.type === 'agent'
            const meta = isAgent && node.agent ? AGENT_META[node.agent] : null

            return (
              <div
                key={node.id}
                className={clsx(
                  'absolute transform -translate-x-1/2 -translate-y-1/2',
                  'border rounded-lg text-center transition-all duration-300',
                  isAgent ? 'px-1 py-1.5 w-[22%]' : 'px-3 py-1.5 w-32',
                  STATUS_STYLES[status]
                )}
                style={{
                  left: `${node.x}%`,
                  top: `${(node.y / 580) * 100}%`,
                }}
              >
                {isAgent && meta && (
                  <div className="text-base leading-none mb-0.5">{meta.icon}</div>
                )}
                <div className={clsx('font-mono leading-none', isAgent ? 'text-[9px]' : 'text-[10px]')}>
                  {node.label}
                </div>
                {status === 'running' && (
                  <div className="w-1 h-1 rounded-full bg-green-400 mx-auto mt-1 animate-pulse" />
                )}
              </div>
            )
          })}
        </div>
      </div>

      {/* Leyenda */}
      <div className="mt-4 flex gap-3 text-[10px] text-slate-600 flex-wrap">
        {[
          { color: 'bg-slate-600', label: 'pending' },
          { color: 'bg-green-500', label: 'running' },
          { color: 'bg-green-800', label: 'done' },
        ].map(l => (
          <span key={l.label} className="flex items-center gap-1">
            <span className={`w-2 h-2 rounded-full ${l.color}`} />
            {l.label}
          </span>
        ))}
      </div>
    </div>
  )
}
