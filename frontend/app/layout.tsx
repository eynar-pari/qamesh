import type { Metadata } from 'next'
import './globals.css'

export const metadata: Metadata = {
  title: 'QAMesh — Self-paying QA Agents',
  description: 'Marketplace of AI agents for software testing with onchain payments via Circle Nanopayments on Arc L1.',
}

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="bg-mesh min-h-screen">
        <header className="border-b border-[#1e1e2e] px-6 py-3 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-7 h-7 rounded-md bg-green-500/20 border border-green-500/40 flex items-center justify-center text-green-400 text-sm font-bold">
              Q
            </div>
            <span className="font-bold text-white tracking-tight">QAMesh</span>
            <span className="text-xs text-slate-500 hidden sm:block">
              QA Agents · Pay-per-bug · Arc L1
            </span>
          </div>
          <div className="flex items-center gap-4 text-xs text-slate-500">
            <a href="/marketplace" className="hover:text-slate-300 transition-colors">
              Marketplace
            </a>
            <span className="flex items-center gap-1.5">
              <span className="w-1.5 h-1.5 rounded-full bg-green-500 animate-pulse" />
              Testnet
            </span>
            <span>Circle Nanopayments</span>
          </div>
        </header>
        <main>{children}</main>
      </body>
    </html>
  )
}
