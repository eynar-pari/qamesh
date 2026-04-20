'use client'

import { useEffect, useRef, useState } from 'react'
import { useParams, useRouter, useSearchParams } from 'next/navigation'
import AgentGraph from '@/components/AgentGraph'
import TxFeed from '@/components/TxFeed'
import BugCard from '@/components/BugCard'
import BudgetMeter from '@/components/BudgetMeter'
import { AgentName, AgentStatus, AuditEvent, Bug, Transaction } from '@/lib/types'

const INITIAL_STATUS: Record<AgentName, AgentStatus> = {
  agent_ui: 'pending',
  agent_sec: 'pending',
  agent_perf: 'pending',
  agent_logic: 'pending',
}

export default function AuditPage() {
  const { id } = useParams<{ id: string }>()
  const searchParams = useSearchParams()
  const router = useRouter()

  const url = searchParams.get('url') ?? ''
  const budget = parseFloat(searchParams.get('budget') ?? '1')
  const mode = searchParams.get('mode') ?? 'mock'

  const [agentStatus, setAgentStatus] = useState<Record<AgentName, AgentStatus>>(INITIAL_STATUS)
  const [currentNode, setCurrentNode] = useState('initialize_audit')
  const [transactions, setTransactions] = useState<Transaction[]>([])
  const [bugs, setBugs] = useState<Bug[]>([])
  const [spent, setSpent] = useState(0)
  const [done, setDone] = useState(false)
  const [error, setError] = useState('')
  const [log, setLog] = useState<string[]>([])

  const esRef = useRef<EventSource | null>(null)
  const bugsRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!url) return

    const streamUrl = `/api/audit/${id}/stream?url=${encodeURIComponent(url)}&budget=${budget}&mode=${mode}`
    const es = new EventSource(streamUrl)
    esRef.current = es

    es.addEventListener('node_complete', (e) => {
      const raw = JSON.parse((e as MessageEvent).data)
      const node: string = raw.node ?? ''
      const newTxs: Transaction[] = raw.transactions ?? []
      const newBugs: Bug[] = raw.bugs ?? []
      const spentDelta: number = raw.spent_usdc ?? 0

      setCurrentNode(node)
      addLog(`✓ ${node} complete`)

      if (node.startsWith('agent_')) {
        setAgentStatus(prev => ({ ...prev, [node as AgentName]: 'done' }))
      }

      if (newTxs.length > 0) {
        setTransactions(prev => [...prev, ...newTxs])
        setSpent(prev => prev + spentDelta)
      }

      if (newBugs.length > 0) {
        setBugs(prev => {
          const existingIds = new Set(prev.map(b => b.id))
          return [...prev, ...newBugs.filter(b => !existingIds.has(b.id))]
        })
      }
    })

    es.addEventListener('audit_complete', () => {
      addLog('Audit complete')
      setDone(true)
      setAgentStatus(prev =>
        Object.fromEntries(
          Object.keys(prev).map(k => [k, 'done'])
        ) as Record<AgentName, AgentStatus>
      )
      es.close()
    })

    es.addEventListener('error', (e) => {
      const raw = (e as MessageEvent).data
      if (raw) {
        const data = JSON.parse(raw)
        setError(data.error ?? 'Stream error')
      }
      es.close()
    })

    es.onerror = () => {
      if (!done) setError('Connection lost')
      es.close()
    }

    return () => { es.close() }
  }, [id, url, budget, mode])

  function addLog(msg: string) {
    setLog(prev => [...prev.slice(-50), `${new Date().toLocaleTimeString()} ${msg}`])
  }

  const criticalCount = bugs.filter(b => b.severity === 'CRITICAL').length
  const mediumCount = bugs.filter(b => b.severity === 'MEDIUM').length
  const lowCount = bugs.filter(b => b.severity === 'LOW').length

  return (
    <div className="p-4 md:p-6 max-w-[1400px] mx-auto">

      {/* Header */}
      <div className="flex items-center justify-between mb-5 flex-wrap gap-3">
        <div>
          <div className="flex items-center gap-2 mb-1">
            {!done && !error && (
              <span className="w-2 h-2 rounded-full bg-green-500 animate-pulse" />
            )}
            {done && <span className="w-2 h-2 rounded-full bg-green-600" />}
            {error && <span className="w-2 h-2 rounded-full bg-red-500" />}
            <h1 className="text-lg font-bold text-white">
              {done ? 'Audit complete' : error ? 'Error' : 'Audit in progress...'}
            </h1>
          </div>
          <p className="text-xs text-slate-500 font-mono truncate max-w-md">{url}</p>
        </div>

        <div className="flex gap-2">
          {done && (
            <button
              onClick={() => router.push(`/report/${id}?url=${encodeURIComponent(url)}`)}
              className="bg-green-500 hover:bg-green-400 text-black font-bold px-4 py-2 rounded-lg text-sm transition-all"
            >
              View full report →
            </button>
          )}
          <button
            onClick={() => router.push('/')}
            className="bg-[#1e1e2e] hover:bg-[#2a2a3e] text-slate-300 px-4 py-2 rounded-lg text-sm transition-all"
          >
            New audit
          </button>
        </div>
      </div>

      {error && (
        <div className="mb-4 bg-red-500/10 border border-red-500/30 rounded-xl px-4 py-3 text-red-400 text-sm">
          {error}
        </div>
      )}

      {/* Budget meter */}
      <BudgetMeter spent={spent} total={budget} txCount={transactions.length} />

      {/* Bug counters */}
      <div className="grid grid-cols-3 gap-3 mt-4">
        {[
          { label: 'CRITICAL', count: criticalCount, color: 'text-red-400 bg-red-400/10 border-red-400/30' },
          { label: 'MEDIUM',   count: mediumCount,   color: 'text-orange-400 bg-orange-400/10 border-orange-400/30' },
          { label: 'LOW',      count: lowCount,      color: 'text-blue-400 bg-blue-400/10 border-blue-400/30' },
        ].map(s => (
          <div key={s.label} className={`border rounded-xl px-4 py-3 text-center ${s.color}`}>
            <div className="text-2xl font-bold">{s.count}</div>
            <div className="text-xs opacity-70">{s.label}</div>
          </div>
        ))}
      </div>

      {/* Main layout: Graph | TxFeed */}
      <div className="grid grid-cols-1 md:grid-cols-[280px_1fr] gap-4 mt-4">
        <AgentGraph
          agentStatus={agentStatus}
          currentNode={currentNode}
          txCount={transactions.length}
          bugCount={bugs.length}
        />
        <TxFeed transactions={transactions} />
      </div>

      {/* Bugs found */}
      {bugs.length > 0 && (
        <div className="mt-6" ref={bugsRef}>
          <h2 className="text-sm font-semibold text-white mb-3">
            Bugs detected ({bugs.length})
          </h2>
          <div className="space-y-3">
            {bugs
              .sort((a, b) => {
                const order = { CRITICAL: 0, MEDIUM: 1, LOW: 2 }
                return order[a.severity] - order[b.severity]
              })
              .map((bug, i) => (
                <BugCard key={bug.id} bug={bug} index={i} />
              ))}
          </div>
        </div>
      )}

      {/* Event log */}
      <div className="mt-6 bg-[#111118] border border-[#1e1e2e] rounded-2xl p-4">
        <h2 className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-3">
          LangGraph node log
        </h2>
        <div className="font-mono text-[10px] text-slate-600 space-y-0.5 max-h-40 overflow-y-auto">
          {log.length === 0 ? (
            <span>Connecting to stream...</span>
          ) : (
            log.map((line, i) => (
              <div key={i} className={line.includes('✓') ? 'text-green-700' : line.includes('🎉') ? 'text-green-500' : ''}>
                {line}
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  )
}
