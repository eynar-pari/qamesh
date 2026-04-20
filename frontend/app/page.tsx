'use client'

import { useState } from 'react'
import { useRouter } from 'next/navigation'
import { AGENT_META } from '@/lib/types'

const PRESETS = [
  { label: 'Demo App (local)', url: 'http://localhost:3001/pages/index.html' },
  { label: 'Example', url: 'https://example.com' },
]

export default function HomePage() {
  const router = useRouter()
  const [url, setUrl] = useState('')
  const [budget, setBudget] = useState(1.0)
  const forceReal = process.env.NEXT_PUBLIC_FORCE_REAL === 'true'
  const [mode, setMode] = useState<'mock' | 'real'>(forceReal ? 'real' : 'mock')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  async function startAudit() {
    if (!url.trim()) { setError('Enter a valid URL'); return }
    setError('')
    setLoading(true)

    try {
      const res = await fetch('/api/audit', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url, budget_usdc: budget, payment_mode: mode }),
      })

      if (!res.ok) throw new Error('Error starting the audit')
      const data = await res.json()

      router.push(`/audit/${data.audit_id}?url=${encodeURIComponent(url)}&budget=${budget}&mode=${mode}`)
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Unknown error')
      setLoading(false)
    }
  }

  return (
    <div className="min-h-[calc(100vh-57px)] flex flex-col items-center justify-center px-4 py-16">

      {/* Hero */}
      <div className="text-center mb-12 max-w-2xl">
        <div className="inline-flex items-center gap-2 text-xs text-green-400 bg-green-400/10 border border-green-400/20 rounded-full px-3 py-1 mb-6">
          <span className="w-1.5 h-1.5 rounded-full bg-green-400 animate-pulse" />
          Agentic Economy on Arc · Hackathon April 2026
        </div>
        <h1 className="text-4xl sm:text-5xl font-bold text-white mb-4 leading-tight">
          The QA agent marketplace<br />
          <span className="text-green-400">that pays itself</span>
        </h1>
        <p className="text-slate-400 text-lg">
          Paste a URL. Agents explore, detect bugs and earn USDC.<br />
          You only pay for real bugs. Zero subscriptions.
        </p>
      </div>

      {/* Main card */}
      <div className="w-full max-w-lg bg-[#111118] border border-[#1e1e2e] rounded-2xl p-6 mb-8">

        {/* URL Input */}
        <label className="block text-xs text-slate-400 mb-2 uppercase tracking-wider">URL to audit</label>
        <div className="flex gap-2 mb-2">
          <input
            type="url"
            value={url}
            onChange={e => setUrl(e.target.value)}
            onKeyDown={e => e.key === 'Enter' && startAudit()}
            placeholder="https://your-app.com"
            className="flex-1 bg-[#0a0a0f] border border-[#1e1e2e] rounded-lg px-4 py-3 text-white placeholder-slate-600 focus:outline-none focus:border-green-500/50 text-sm transition-colors"
          />
        </div>

        {/* Presets */}
        <div className="flex gap-2 mb-5 flex-wrap">
          {PRESETS.map(p => (
            <button
              key={p.url}
              onClick={() => setUrl(p.url)}
              className="text-xs text-slate-500 hover:text-slate-300 bg-[#0a0a0f] border border-[#1e1e2e] rounded px-2 py-1 transition-colors"
            >
              {p.label}
            </button>
          ))}
        </div>

        {/* Budget slider */}
        <label className="block text-xs text-slate-400 mb-2 uppercase tracking-wider">
          Budget —{' '}
          <span className="text-green-400 font-bold">${budget.toFixed(2)} USDC</span>
        </label>
        <input
          type="range"
          min="0.1" max="5" step="0.1"
          value={budget}
          onChange={e => setBudget(parseFloat(e.target.value))}
          className="w-full accent-green-500 mb-1"
        />
        <div className="flex justify-between text-xs text-slate-600 mb-5">
          <span>$0.10</span>
          <span>$5.00</span>
        </div>

        {/* Payment mode */}
        <label className="block text-xs text-slate-400 mb-2 uppercase tracking-wider">Payment mode</label>
        <div className="flex gap-2 mb-6">
          {(forceReal ? ['real'] : ['mock', 'real'] as const).map(m => (
            <button
              key={m}
              onClick={() => !forceReal && setMode(m as 'mock' | 'real')}
              className={`flex-1 py-2 rounded-lg text-sm font-medium border transition-all ${
                mode === m
                  ? m === 'real'
                    ? 'bg-green-500/20 border-green-500/50 text-green-400'
                    : 'bg-blue-500/20 border-blue-500/50 text-blue-400'
                  : 'bg-transparent border-[#1e1e2e] text-slate-500 hover:border-slate-600'
              } ${forceReal ? 'cursor-default' : ''}`}
            >
              {m === 'mock' ? 'Mock (local)' : 'Real (Arc Testnet)'}
            </button>
          ))}
        </div>

        {error && (
          <p className="text-red-400 text-xs mb-4 bg-red-400/10 border border-red-400/20 rounded px-3 py-2">
            {error}
          </p>
        )}

        <button
          onClick={startAudit}
          disabled={loading}
          className="w-full bg-green-500 hover:bg-green-400 disabled:bg-green-500/40 text-black font-bold py-3 rounded-lg transition-all text-sm flex items-center justify-center gap-2"
        >
          {loading ? (
            <>
              <span className="w-4 h-4 border-2 border-black/30 border-t-black rounded-full animate-spin" />
              Starting agents...
            </>
          ) : (
            'Start Audit →'
          )}
        </button>
      </div>

      {/* Agents */}
      <div className="w-full max-w-lg">
        <p className="text-xs text-slate-600 text-center mb-4 uppercase tracking-wider">4 specialized agents</p>
        <div className="grid grid-cols-2 gap-3">
          {Object.entries(AGENT_META).map(([key, meta]) => (
            <div
              key={key}
              className="bg-[#111118] border border-[#1e1e2e] rounded-xl p-4 flex flex-col gap-1"
            >
              <span className="text-xl">{meta.icon}</span>
              <span className="text-white text-sm font-semibold">{meta.label}</span>
              <span className="text-xs text-green-400 font-mono">{meta.price}</span>
            </div>
          ))}
        </div>

        {/* Stats */}
        <div className="mt-6 grid grid-cols-3 gap-3 text-center">
          {[
            { value: '$0.00', label: 'monthly subscription' },
            { value: '60+', label: 'txs per audit' },
            { value: '~$0.10', label: 'per 50 pages' },
          ].map(s => (
            <div key={s.label} className="bg-[#111118] border border-[#1e1e2e] rounded-xl p-3">
              <div className="text-green-400 font-bold text-lg">{s.value}</div>
              <div className="text-slate-600 text-xs">{s.label}</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
