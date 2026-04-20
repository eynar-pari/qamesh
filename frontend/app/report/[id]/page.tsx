'use client'

import { useEffect, useState } from 'react'
import { useParams, useSearchParams, useRouter } from 'next/navigation'
import BugCard from '@/components/BugCard'
import { AuditReport, Bug, Transaction, AGENT_META, SEVERITY_DOT } from '@/lib/types'

export default function ReportPage() {
  const { id } = useParams<{ id: string }>()
  const searchParams = useSearchParams()
  const router = useRouter()
  const url = searchParams.get('url') ?? ''

  const [report, setReport] = useState<AuditReport | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [tab, setTab] = useState<'bugs' | 'txs'>('bugs')

  useEffect(() => {
    fetch(`/api/audit/${id}/report`)
      .then(r => {
        if (!r.ok) throw new Error('Report not available yet')
        return r.json()
      })
      .then(setReport)
      .catch(e => setError(e.message))
      .finally(() => setLoading(false))
  }, [id])

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[60vh] text-slate-500">
        <span className="w-5 h-5 border-2 border-slate-700 border-t-green-500 rounded-full animate-spin mr-3" />
        Loading report...
      </div>
    )
  }

  if (error || !report) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[60vh] gap-4">
        <p className="text-red-400">{error || 'Report not found'}</p>
        <button
          onClick={() => router.push('/')}
          className="text-sm text-slate-400 hover:text-white underline"
        >
          Back to home
        </button>
      </div>
    )
  }

  const criticalBugs = report.bugs.filter(b => b.severity === 'CRITICAL')
  const mediumBugs = report.bugs.filter(b => b.severity === 'MEDIUM')
  const lowBugs = report.bugs.filter(b => b.severity === 'LOW')

  const duration = report.started_at && report.finished_at
    ? Math.round((new Date(report.finished_at).getTime() - new Date(report.started_at).getTime()) / 1000)
    : null

  return (
    <div className="p-4 md:p-6 max-w-[1200px] mx-auto pb-16">

      {/* Header */}
      <div className="flex items-start justify-between mb-6 flex-wrap gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="w-2 h-2 rounded-full bg-green-500" />
            <h1 className="text-xl font-bold text-white">Audit Report</h1>
          </div>
          <p className="text-xs text-slate-500 font-mono">{report.url}</p>
          <p className="text-xs text-slate-600 mt-1">
            ID: {report.audit_id}
            {duration && ` · Duration: ${duration}s`}
          </p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={() => router.push(`/audit/${id}?url=${encodeURIComponent(url)}`)}
            className="bg-[#1e1e2e] hover:bg-[#2a2a3e] text-slate-300 px-4 py-2 rounded-lg text-sm transition-all"
          >
            View audit
          </button>
          <button
            onClick={() => router.push('/')}
            className="bg-green-500 hover:bg-green-400 text-black font-bold px-4 py-2 rounded-lg text-sm transition-all"
          >
            New audit
          </button>
        </div>
      </div>

      {/* Main stats */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-6">
        {[
          { label: 'Verified bugs', value: report.bugs_verified, color: 'text-white', icon: '🐛' },
          { label: 'Total cost', value: `$${report.total_spent_usdc.toFixed(4)}`, color: 'text-green-400', icon: '💰' },
          { label: 'Transactions', value: report.total_transactions, color: 'text-blue-400', icon: '⛓️' },
          { label: 'Pages analyzed', value: report.total_pages, color: 'text-purple-400', icon: '📄' },
        ].map(s => (
          <div key={s.label} className="bg-[#111118] border border-[#1e1e2e] rounded-xl p-4 text-center">
            <div className="text-2xl mb-1">{s.icon}</div>
            <div className={`text-2xl font-bold font-mono ${s.color}`}>{s.value}</div>
            <div className="text-xs text-slate-600 mt-1">{s.label}</div>
          </div>
        ))}
      </div>

      {/* Severity breakdown */}
      <div className="grid grid-cols-3 gap-3 mb-6">
        {[
          { label: 'CRITICAL', count: criticalBugs.length, dot: 'bg-red-500', text: 'text-red-400', reward: criticalBugs.reduce((s, b) => s + b.reward_usdc, 0) },
          { label: 'MEDIUM',   count: mediumBugs.length,   dot: 'bg-orange-400', text: 'text-orange-400', reward: mediumBugs.reduce((s, b) => s + b.reward_usdc, 0) },
          { label: 'LOW',      count: lowBugs.length,      dot: 'bg-blue-400', text: 'text-blue-400', reward: lowBugs.reduce((s, b) => s + b.reward_usdc, 0) },
        ].map(s => (
          <div key={s.label} className="bg-[#111118] border border-[#1e1e2e] rounded-xl p-4">
            <div className="flex items-center gap-2 mb-2">
              <span className={`w-2.5 h-2.5 rounded-full ${s.dot}`} />
              <span className={`text-xs font-semibold ${s.text}`}>{s.label}</span>
            </div>
            <div className="text-2xl font-bold text-white">{s.count}</div>
            <div className="text-xs text-slate-600 mt-1">
              ${s.reward.toFixed(4)} USDC paid
            </div>
          </div>
        ))}
      </div>

      {/* Cost comparison */}
      <div className="bg-[#111118] border border-[#1e1e2e] rounded-2xl p-5 mb-6">
        <h2 className="text-sm font-semibold text-white mb-4">Savings vs traditional alternatives</h2>
        <div className="space-y-3">
          {[
            { label: 'QAMesh (this audit)', cost: report.total_spent_usdc, isUs: true },
            { label: 'Human QA (1 hour)', cost: 80, isUs: false },
            { label: 'Mabl (1 month)', cost: 200, isUs: false },
            { label: 'Momentic (1 month)', cost: 500, isUs: false },
          ].map(item => {
            const maxCost = 500
            const pct = Math.max((item.cost / maxCost) * 100, 0.5)
            return (
              <div key={item.label} className="flex items-center gap-3">
                <span className="text-xs text-slate-500 w-44 shrink-0">{item.label}</span>
                <div className="flex-1 bg-[#1e1e2e] rounded-full h-2 overflow-hidden">
                  <div
                    className={`h-full rounded-full ${item.isUs ? 'bg-green-500' : 'bg-slate-600'}`}
                    style={{ width: `${pct}%` }}
                  />
                </div>
                <span className={`text-xs font-mono w-20 text-right ${item.isUs ? 'text-green-400' : 'text-slate-500'}`}>
                  ${item.cost.toFixed(item.isUs ? 4 : 2)}
                </span>
              </div>
            )
          })}
        </div>
        <p className="text-xs text-slate-600 mt-4">
          Savings vs human QA: {((1 - report.total_spent_usdc / 80) * 100).toFixed(1)}% less
        </p>
      </div>

      {/* Tabs: Bugs / Transactions */}
      <div className="flex gap-1 mb-4 bg-[#111118] border border-[#1e1e2e] rounded-xl p-1 w-fit">
        {(['bugs', 'txs'] as const).map(t => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={`px-4 py-2 rounded-lg text-sm font-medium transition-all ${
              tab === t
                ? 'bg-[#1e1e2e] text-white'
                : 'text-slate-500 hover:text-slate-300'
            }`}
          >
            {t === 'bugs' ? `Bugs (${report.bugs.length})` : `Transactions (${report.transactions.length})`}
          </button>
        ))}
      </div>

      {/* Bugs */}
      {tab === 'bugs' && (
        <div className="space-y-3">
          {report.bugs.length === 0 ? (
            <div className="text-center py-12 text-slate-600">
              No verified bugs found
            </div>
          ) : (
            [...criticalBugs, ...mediumBugs, ...lowBugs].map((bug, i) => (
              <BugCard key={bug.id} bug={bug} index={i} />
            ))
          )}
        </div>
      )}

      {/* Transactions */}
      {tab === 'txs' && (
        <div className="bg-[#111118] border border-[#1e1e2e] rounded-2xl overflow-hidden">
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b border-[#1e1e2e] text-slate-500 uppercase tracking-wider">
                <th className="px-4 py-3 text-left">TX Hash</th>
                <th className="px-4 py-3 text-left">Agent</th>
                <th className="px-4 py-3 text-left">Action</th>
                <th className="px-4 py-3 text-right">USDC</th>
                <th className="px-4 py-3 text-left hidden md:table-cell">Time</th>
              </tr>
            </thead>
            <tbody>
              {report.transactions.map((tx, i) => {
                const meta = AGENT_META[tx.agent]
                const isBug = tx.action.startsWith('bug_reward')
                return (
                  <tr
                    key={tx.id ?? i}
                    className="border-b border-[#1e1e2e]/50 hover:bg-white/[0.01] transition-colors"
                  >
                    <td className="px-4 py-2.5 font-mono text-slate-600">
                      {tx.tx_hash.slice(0, 16)}...
                    </td>
                    <td className="px-4 py-2.5">
                      <span className="flex items-center gap-1.5">
                        <span>{meta?.icon}</span>
                        <span className="text-slate-400">{meta?.label}</span>
                      </span>
                    </td>
                    <td className="px-4 py-2.5 text-slate-400">{tx.action}</td>
                    <td className={`px-4 py-2.5 text-right font-mono ${isBug ? 'text-green-400' : 'text-slate-500'}`}>
                      ${tx.amount_usdc.toFixed(4)}
                    </td>
                    <td className="px-4 py-2.5 text-slate-700 hidden md:table-cell">
                      {new Date(tx.timestamp).toLocaleTimeString()}
                    </td>
                  </tr>
                )
              })}
            </tbody>
            <tfoot>
              <tr className="border-t border-[#1e1e2e] bg-[#0a0a0f]">
                <td colSpan={3} className="px-4 py-3 text-slate-500">Total</td>
                <td className="px-4 py-3 text-right font-mono font-bold text-green-400">
                  ${report.total_spent_usdc.toFixed(4)}
                </td>
                <td className="hidden md:table-cell" />
              </tr>
            </tfoot>
          </table>
        </div>
      )}
    </div>
  )
}
