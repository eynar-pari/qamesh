'use client'

interface Props {
  spent: number
  total: number
  txCount: number
}

export default function BudgetMeter({ spent, total, txCount }: Props) {
  const pct = Math.min((spent / total) * 100, 100)
  const remaining = Math.max(total - spent, 0)

  const color =
    pct > 80 ? 'bg-red-500' :
    pct > 50 ? 'bg-orange-400' :
    'bg-green-500'

  return (
    <div className="bg-[#111118] border border-[#1e1e2e] rounded-2xl px-5 py-4">
      <div className="flex items-center justify-between mb-3">
        <h2 className="text-sm font-semibold text-white">Budget USDC</h2>
        <div className="flex gap-4 text-xs text-slate-500">
          <span>
            Spent: <span className="text-white font-mono">${spent.toFixed(4)}</span>
          </span>
          <span>
            Remaining: <span className="text-green-400 font-mono">${remaining.toFixed(4)}</span>
          </span>
        </div>
      </div>

      {/* Barra de progreso */}
      <div className="h-2 bg-[#1e1e2e] rounded-full overflow-hidden mb-3">
        <div
          className={`h-full rounded-full transition-all duration-500 ${color}`}
          style={{ width: `${pct}%` }}
        />
      </div>

      {/* Stats */}
      <div className="grid grid-cols-4 gap-3">
        {[
          { label: 'Total budget', value: `$${total.toFixed(2)}`, sub: 'USDC' },
          { label: 'Spent', value: `$${spent.toFixed(4)}`, sub: 'USDC' },
          { label: 'Transactions', value: txCount.toString(), sub: 'onchain' },
          { label: 'Avg tx', value: txCount ? `$${(spent / txCount).toFixed(5)}` : '$0.00', sub: 'USDC/tx' },
        ].map(s => (
          <div key={s.label} className="text-center">
            <div className="text-white font-bold font-mono text-sm">{s.value}</div>
            <div className="text-slate-600 text-[10px]">{s.sub}</div>
            <div className="text-slate-700 text-[10px]">{s.label}</div>
          </div>
        ))}
      </div>
    </div>
  )
}
