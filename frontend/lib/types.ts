export type AgentName = 'agent_ui' | 'agent_sec' | 'agent_perf' | 'agent_logic'
export type AgentStatus = 'pending' | 'running' | 'done' | 'error'
export type BugSeverity = 'LOW' | 'MEDIUM' | 'CRITICAL'
export type BugType = 'UI' | 'SECURITY' | 'PERFORMANCE' | 'LOGIC'

export interface Bug {
  id: string
  type: BugType
  severity: BugSeverity
  title: string
  description: string
  url: string
  element: string
  detected_by: AgentName
  verified: boolean
  confidence: number
  reward_usdc: number
  timestamp: string
}

export interface Transaction {
  id: string
  from_wallet: string
  to_wallet: string
  amount_usdc: number
  action: string
  agent: AgentName
  tx_hash: string
  bug_id: string
  timestamp: string
}

export interface AuditReport {
  audit_id: string
  url: string
  started_at: string
  finished_at: string
  total_pages: number
  total_endpoints: number
  bugs_found: number
  bugs_verified: number
  bugs_by_severity: Record<BugSeverity, number>
  total_spent_usdc: number
  total_transactions: number
  bugs: Bug[]
  transactions: Transaction[]
}

export interface AuditEvent {
  type: 'on_chain_start' | 'on_chain_end' | 'on_chain_error' | 'audit_complete' | 'error'
  node: string
  data: Record<string, unknown>
  audit_id: string
}

// Metadatos de cada agente para la UI
export const AGENT_META: Record<AgentName, { label: string; icon: string; color: string; price: string }> = {
  agent_ui: {
    label: 'AgentUI',
    icon: '🖥️',
    color: 'blue',
    price: '$0.0001/pag',
  },
  agent_sec: {
    label: 'AgentSEC',
    icon: '🔒',
    color: 'red',
    price: '$0.0003/ep',
  },
  agent_perf: {
    label: 'AgentPERF',
    icon: '⚡',
    color: 'yellow',
    price: '$0.0002/pag',
  },
  agent_logic: {
    label: 'AgentLOGIC',
    icon: '🧠',
    color: 'purple',
    price: '$0.001/flujo',
  },
}

export const SEVERITY_COLOR: Record<BugSeverity, string> = {
  LOW: 'text-blue-400 bg-blue-400/10 border-blue-400/30',
  MEDIUM: 'text-orange-400 bg-orange-400/10 border-orange-400/30',
  CRITICAL: 'text-red-400 bg-red-400/10 border-red-400/30',
}

export const SEVERITY_DOT: Record<BugSeverity, string> = {
  LOW: 'bg-blue-400',
  MEDIUM: 'bg-orange-400',
  CRITICAL: 'bg-red-500',
}
