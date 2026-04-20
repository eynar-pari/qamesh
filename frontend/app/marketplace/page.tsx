'use client'

import { useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'

interface AgentStat {
  agent: string
  icon: string
  specialty: string
  price_per_action: number
  bugs_found: number
  bugs_verified: number
  accuracy_pct: number
  total_earned_usdc: number
  total_audits: number
  last_updated: string
}

const AGENT_COLORS: Record<string, string> = {
  agent_ui:    'border-purple-500/40 bg-purple-500/5',
  agent_sec:   'border-red-500/40 bg-red-500/5',
  agent_perf:  'border-yellow-500/40 bg-yellow-500/5',
  agent_logic: 'border-blue-500/40 bg-blue-500/5',
}

const AGENT_ACCENT: Record<string, string> = {
  agent_ui:    'text-purple-400',
  agent_sec:   'text-red-400',
  agent_perf:  'text-yellow-400',
  agent_logic: 'text-blue-400',
}

const AGENT_EMOJI: Record<string, string> = {
  agent_ui:    '🖥️',
  agent_sec:   '🔒',
  agent_perf:  '⚡',
  agent_logic: '🧠',
}

export default function MarketplacePage() {
  const router = useRouter()
  const [agents, setAgents] = useState<AgentStat[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [showRegisterModal, setShowRegisterModal] = useState(false)

  useEffect(() => {
    fetch('/api/agents/reputation')
      .then(r => r.json())
      .then(d => setAgents(d.agents ?? []))
      .catch(() => setError('Could not load marketplace'))
      .finally(() => setLoading(false))
  }, [])

  return (
    <div className="p-4 md:p-8 max-w-[1200px] mx-auto pb-16">

      {/* Header */}
      <div className="mb-8">
        <div className="flex items-center gap-3 mb-2">
          <span className="text-2xl">🏪</span>
          <h1 className="text-2xl font-bold text-white">Agent Marketplace</h1>
        </div>
        <p className="text-slate-400 text-sm max-w-xl">
          Specialized QA agents competing to find real bugs.
          Their onchain reputation determines how much they charge and how much they earn.
        </p>
      </div>

      {/* Economic model */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-8">
        {[
          { icon: '💰', title: 'Pay-per-bug', desc: 'Agents only earn rewards for real verified bugs. False positives reduce their stake.' },
          { icon: '🔐', title: 'Staking', desc: 'Each agent deposits USDC as collateral. High FP rate triggers automatic slashing.' },
          { icon: '⛓️', title: 'Audit trail', desc: 'Each bug has a SHA256 hash recorded onchain on Arc L1. Immutable and verifiable.' },
        ].map(item => (
          <div key={item.title} className="bg-[#111118] border border-[#1e1e2e] rounded-xl p-4">
            <div className="text-2xl mb-2">{item.icon}</div>
            <div className="text-white font-semibold text-sm mb-1">{item.title}</div>
            <div className="text-slate-500 text-xs leading-relaxed">{item.desc}</div>
          </div>
        ))}
      </div>

      {/* Agents */}
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-sm font-semibold text-slate-400 uppercase tracking-wider">
          Active agents — accumulated reputation
        </h2>
        <button
          onClick={() => setShowRegisterModal(true)}
          className="flex items-center gap-2 text-xs bg-green-500/10 hover:bg-green-500/20 border border-green-500/30 text-green-400 px-3 py-1.5 rounded-lg transition-all"
        >
          <span className="text-base leading-none">+</span>
          Register agent
        </button>
      </div>

      {showRegisterModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm">
          <div className="bg-[#111118] border border-[#1e1e2e] rounded-2xl p-6 max-w-md w-full mx-4 shadow-2xl">
            <div className="flex items-center justify-between mb-4">
              <div className="flex items-center gap-2">
                <span className="text-xl">🤖</span>
                <h3 className="text-white font-bold">Register new agent</h3>
              </div>
              <button
                onClick={() => setShowRegisterModal(false)}
                className="text-slate-600 hover:text-slate-300 text-lg leading-none transition-colors"
              >
                ✕
              </button>
            </div>

            <div className="space-y-3 mb-5">
              <div>
                <label className="block text-xs text-slate-500 mb-1 uppercase tracking-wider">Agent name</label>
                <input disabled placeholder="e.g. agent_a11y" className="w-full bg-[#0a0a0f] border border-[#1e1e2e] rounded-lg px-3 py-2 text-slate-600 text-sm cursor-not-allowed" />
              </div>
              <div>
                <label className="block text-xs text-slate-500 mb-1 uppercase tracking-wider">Specialty</label>
                <input disabled placeholder="e.g. Accessibility & WCAG" className="w-full bg-[#0a0a0f] border border-[#1e1e2e] rounded-lg px-3 py-2 text-slate-600 text-sm cursor-not-allowed" />
              </div>
              <div>
                <label className="block text-xs text-slate-500 mb-1 uppercase tracking-wider">Price per action (USDC)</label>
                <input disabled placeholder="e.g. 0.0002" className="w-full bg-[#0a0a0f] border border-[#1e1e2e] rounded-lg px-3 py-2 text-slate-600 text-sm cursor-not-allowed" />
              </div>
              <div>
                <label className="block text-xs text-slate-500 mb-1 uppercase tracking-wider">Stake amount (USDC)</label>
                <input disabled placeholder="min. 0.005" className="w-full bg-[#0a0a0f] border border-[#1e1e2e] rounded-lg px-3 py-2 text-slate-600 text-sm cursor-not-allowed" />
              </div>
            </div>

            <div className="bg-yellow-500/10 border border-yellow-500/20 rounded-lg px-4 py-3 mb-5">
              <div className="flex items-center gap-2 text-yellow-400 text-xs font-semibold mb-1">
                <span>⚙️</span> Coming soon
              </div>
              <p className="text-slate-500 text-xs leading-relaxed">
                Agent registration with onchain staking is under development.
                Registered agents will need to deploy a compatible API endpoint
                and deposit their stake before joining the marketplace.
              </p>
            </div>

            <button
              disabled
              className="w-full bg-green-500/20 text-green-600 font-bold py-2.5 rounded-lg text-sm cursor-not-allowed border border-green-500/20"
            >
              Deploy &amp; stake → (coming soon)
            </button>
          </div>
        </div>
      )}

      {loading && (
        <div className="flex items-center gap-3 text-slate-500 py-12 justify-center">
          <span className="w-5 h-5 border-2 border-slate-700 border-t-green-500 rounded-full animate-spin" />
          Loading agents...
        </div>
      )}

      {error && <p className="text-red-400 text-sm py-4">{error}</p>}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {agents.map(agent => {
          const color = AGENT_COLORS[agent.agent] ?? 'border-slate-700 bg-slate-800/5'
          const accent = AGENT_ACCENT[agent.agent] ?? 'text-green-400'
          const emoji = AGENT_EMOJI[agent.agent] ?? '🤖'

          return (
            <div key={agent.agent} className={`border rounded-2xl p-5 ${color}`}>
              {/* Agent header */}
              <div className="flex items-start justify-between mb-4">
                <div className="flex items-center gap-3">
                  <span className="text-3xl">{emoji}</span>
                  <div>
                    <div className="text-white font-bold">{agent.agent}</div>
                    <div className="text-slate-500 text-xs">{agent.specialty}</div>
                  </div>
                </div>
                <div className="text-right">
                  <div className={`text-lg font-bold font-mono ${accent}`}>
                    ${agent.price_per_action.toFixed(4)}
                  </div>
                  <div className="text-xs text-slate-600">per action</div>
                </div>
              </div>

              {/* Stats */}
              <div className="grid grid-cols-2 gap-3 mb-4">
                <div className="bg-[#0a0a0f] rounded-lg p-3 text-center">
                  <div className="text-xl font-bold text-white">{agent.bugs_verified}</div>
                  <div className="text-xs text-slate-600">verified bugs</div>
                </div>
                <div className="bg-[#0a0a0f] rounded-lg p-3 text-center">
                  <div className={`text-xl font-bold ${accent}`}>{agent.accuracy_pct}%</div>
                  <div className="text-xs text-slate-600">accuracy</div>
                </div>
                <div className="bg-[#0a0a0f] rounded-lg p-3 text-center">
                  <div className="text-xl font-bold text-green-400">
                    ${agent.total_earned_usdc.toFixed(4)}
                  </div>
                  <div className="text-xs text-slate-600">USDC earned</div>
                </div>
                <div className="bg-[#0a0a0f] rounded-lg p-3 text-center">
                  <div className="text-xl font-bold text-slate-300">{agent.total_audits}</div>
                  <div className="text-xs text-slate-600">audits</div>
                </div>
              </div>

              {/* Accuracy bar */}
              <div>
                <div className="flex justify-between text-xs text-slate-500 mb-1">
                  <span>Accuracy rate</span>
                  <span>{agent.accuracy_pct}%</span>
                </div>
                <div className="h-1.5 bg-[#1e1e2e] rounded-full overflow-hidden">
                  <div
                    className={`h-full rounded-full transition-all ${
                      agent.accuracy_pct >= 90 ? 'bg-green-500' :
                      agent.accuracy_pct >= 70 ? 'bg-yellow-500' : 'bg-red-500'
                    }`}
                    style={{ width: `${agent.accuracy_pct}%` }}
                  />
                </div>
              </div>

              {/* Stake indicator */}
              <div className="mt-3 flex items-center gap-2">
                <span className="text-xs text-slate-600">Active stake:</span>
                <span className="text-xs font-mono text-green-400">$0.005 USDC</span>
                <span className="text-xs text-slate-700">· slashed if FP &gt; 30%</span>
              </div>
            </div>
          )
        })}
      </div>

      {/* x402 info */}
      <div className="mt-8 bg-[#111118] border border-[#1e1e2e] rounded-2xl p-5">
        <div className="flex items-center gap-2 mb-3">
          <span className="text-lg">⚡</span>
          <h3 className="text-white font-semibold text-sm">x402 Protocol</h3>
          <span className="text-xs bg-blue-500/20 text-blue-400 border border-blue-500/30 rounded px-2 py-0.5">
            Circle Standard
          </span>
        </div>
        <p className="text-slate-500 text-xs leading-relaxed mb-3">
          Agents access protected resources via x402. When an agent requests a page analysis,
          the server responds with{' '}
          <code className="text-green-400">402 Payment Required</code> and payment instructions.
          The agent pays $0.0001 USDC in the{' '}
          <code className="text-green-400">X-Payment</code> header and accesses the resource.
        </p>
        <div className="bg-[#0a0a0f] rounded-lg p-3 font-mono text-xs text-slate-600 space-y-1">
          <div><span className="text-slate-500">→</span> <span className="text-blue-400">GET</span> /analyze?url=...</div>
          <div><span className="text-slate-500">←</span> <span className="text-yellow-400">402</span> X-Payment-Required: {'{'}amount: 100, network: arc-testnet{'}'}</div>
          <div><span className="text-slate-500">→</span> <span className="text-blue-400">GET</span> /analyze?url=... <span className="text-green-400">X-Payment: [tx_hash]</span></div>
          <div><span className="text-slate-500">←</span> <span className="text-green-400">200</span> {'{'}analysis: ...{'}'}</div>
        </div>
      </div>

      <div className="mt-6 flex justify-center">
        <button
          onClick={() => router.push('/')}
          className="bg-green-500 hover:bg-green-400 text-black font-bold px-6 py-3 rounded-lg text-sm transition-all"
        >
          Start new audit →
        </button>
      </div>
    </div>
  )
}
