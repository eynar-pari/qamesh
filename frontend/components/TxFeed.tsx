'use client'

import { Transaction, AGENT_META } from '@/lib/types'
import clsx from 'clsx'

interface Props {
  transactions: Transaction[]
}

const ACTION_LABELS: Record<string, { label: string; color: string }> = {
  agent_start:    { label: 'Agent started',     color: 'text-blue-400' },
  page_crawl:     { label: 'Page crawled',      color: 'text-slate-300' },
  endpoint_scan:  { label: 'Endpoint scanned',  color: 'text-yellow-400' },
  perf_analysis:  { label: 'Perf analyzed',     color: 'text-purple-400' },
  logic_eval:     { label: 'Flow evaluated',    color: 'text-pink-400' },
  fund:           { label: 'Deposit',           color: 'text-green-400' },
}

function getActionMeta(action: string) {
  if (action.startsWith('bug_reward:')) {
    const severity = action.split(':')[1]
    const colors: Record<string, string> = {
      LOW: 'text-blue-400',
      MEDIUM: 'text-orange-400',
      CRITICAL: 'text-red-400',
    }
    return { label: `Bug ${severity} rewarded`, color: colors[severity] ?? 'text-white' }
  }
  return ACTION_LABELS[action] ?? { label: action, color: 'text-slate-400' }
}

function shortHash(hash: string) {
  if (!hash || hash.startsWith('0xMOCK') || hash.startsWith('0xTX')) {
    return hash.slice(0, 14) + '...'
  }
  return hash.slice(0, 10) + '...'
}

function shortWallet(w: string) {
  if (!w) return '—'
  return w.slice(0, 8) + '...' + w.slice(-4)
}

export default function TxFeed({ transactions }: Props) {
  const reversed = [...transactions].reverse()

  return (
    <div className="bg-[#111118] border border-[#1e1e2e] rounded-2xl flex flex-col h-full">
      <div className="flex items-center justify-between px-5 py-4 border-b border-[#1e1e2e]">
        <h2 className="text-sm font-semibold text-white">Onchain transactions</h2>
        <span className="text-xs text-slate-500 font-mono">
          {transactions.length} txs
          {' · '}
          ${transactions.reduce((s, t) => s + t.amount_usdc, 0).toFixed(4)} USDC
        </span>
      </div>

      <div className="flex-1 overflow-y-auto px-3 py-2 space-y-1 max-h-[520px]">
        {reversed.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-32 text-slate-600 text-sm">
            <span className="text-2xl mb-2">⏳</span>
            Waiting for transactions...
          </div>
        ) : (
          reversed.map((tx, i) => {
            const { label, color } = getActionMeta(tx.action)
            const meta = AGENT_META[tx.agent]
            const isBugReward = tx.action.startsWith('bug_reward')

            return (
              <div
                key={tx.id ?? i}
                className={clsx(
                  'tx-row flex items-center gap-3 px-3 py-2 rounded-lg',
                  isBugReward
                    ? 'bg-green-500/5 border border-green-500/20'
                    : 'hover:bg-white/[0.02]'
                )}
              >
                {/* Icono del agente */}
                <span className="text-base shrink-0" title={meta?.label}>
                  {meta?.icon ?? '⚙️'}
                </span>

                {/* Contenido */}
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2">
                    <span className={clsx('text-xs font-medium truncate', color)}>
                      {label}
                    </span>
                    {isBugReward && (
                      <span className="text-[10px] text-green-400 bg-green-400/10 rounded px-1.5">
                        +${tx.amount_usdc.toFixed(4)}
                      </span>
                    )}
                  </div>
                  <div className="flex items-center gap-2 mt-0.5">
                    <span className="text-[10px] text-slate-600 font-mono truncate">
                      {shortHash(tx.tx_hash)}
                    </span>
                    <span className="text-[10px] text-slate-700">·</span>
                    <span className="text-[10px] text-slate-600 font-mono">
                      {new Date(tx.timestamp).toLocaleTimeString()}
                    </span>
                  </div>
                </div>

                {/* Monto */}
                <span className={clsx(
                  'text-xs font-mono shrink-0',
                  isBugReward ? 'text-green-400' : 'text-slate-500'
                )}>
                  ${tx.amount_usdc.toFixed(4)}
                </span>
              </div>
            )
          })
        )}
      </div>
    </div>
  )
}
