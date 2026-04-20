'use client'

import { Bug, AGENT_META, SEVERITY_COLOR, SEVERITY_DOT } from '@/lib/types'
import clsx from 'clsx'

interface Props {
  bug: Bug
  index: number
}

const TYPE_ICONS: Record<string, string> = {
  UI: '🖥️',
  SECURITY: '🔒',
  PERFORMANCE: '⚡',
  LOGIC: '🧠',
}

export default function BugCard({ bug, index }: Props) {
  const agent = AGENT_META[bug.detected_by]

  return (
    <div className={clsx(
      'animate-fade-in border rounded-xl p-4 transition-all',
      SEVERITY_COLOR[bug.severity]
    )}>
      <div className="flex items-start gap-3">

        {/* Numero + severidad dot */}
        <div className="flex flex-col items-center gap-1.5 pt-0.5">
          <span className="text-slate-600 text-xs font-mono">#{index + 1}</span>
          <span className={clsx('w-2 h-2 rounded-full shrink-0', SEVERITY_DOT[bug.severity])} />
        </div>

        {/* Contenido */}
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 flex-wrap mb-1">
            <span className="text-sm">{TYPE_ICONS[bug.type]}</span>
            <h3 className="text-sm font-semibold text-white leading-tight">{bug.title}</h3>
            <span className="text-xs px-1.5 py-0.5 rounded font-mono border opacity-80">
              {bug.severity}
            </span>
          </div>

          <p className="text-xs text-slate-400 mb-2 leading-relaxed">{bug.description}</p>

          <div className="flex items-center gap-3 flex-wrap text-[10px]">
            {/* URL */}
            <span className="text-slate-600 font-mono truncate max-w-[200px]" title={bug.url}>
              {bug.url.replace(/^https?:\/\//, '').slice(0, 40)}
            </span>

            {/* Agente */}
            <span className="flex items-center gap-1 text-slate-500">
              {agent?.icon} {agent?.label}
            </span>

            {/* Confianza */}
            <span className="text-slate-600">
              {Math.round(bug.confidence * 100)}% confidence
            </span>

            {/* Recompensa */}
            {bug.reward_usdc > 0 && (
              <span className="text-green-400 font-mono">
                +${bug.reward_usdc.toFixed(4)} USDC
              </span>
            )}
          </div>

          {/* Elemento afectado */}
          {bug.element && (
            <div className="mt-2">
              <code className="text-[10px] bg-black/30 rounded px-2 py-0.5 text-slate-500 font-mono">
                {bug.element.slice(0, 80)}
              </code>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
