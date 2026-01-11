import React from 'react'
import { BarChart3, ListOrdered, TrendingUp, Activity, Briefcase } from 'lucide-react'
import { useUIStore } from '../store'
import clsx from 'clsx'

const navItems = [
  { id: 'chart', label: 'Chart', icon: BarChart3 },
  { id: 'watchlist', label: 'Watch', icon: TrendingUp },
  { id: 'signals', label: 'Signals', icon: Activity },
  { id: 'orders', label: 'Orders', icon: ListOrdered },
  { id: 'holdings', label: 'Portfolio', icon: Briefcase },
]

function MobileNav() {
  const { activePanel, setActivePanel } = useUIStore()

  return (
    <nav className="md:hidden fixed bottom-0 left-0 right-0 bg-trading-card border-t border-trading-border z-30 safe-bottom">
      <div className="flex items-center justify-around h-14">
        {navItems.map((item) => {
          const Icon = item.icon
          const isActive = activePanel === item.id
          
          return (
            <button
              key={item.id}
              onClick={() => setActivePanel(item.id)}
              className={clsx(
                'flex flex-col items-center gap-0.5 px-3 py-2 transition-colors',
                isActive ? 'text-trading-blue' : 'text-trading-muted'
              )}
            >
              <Icon size={20} />
              <span className="text-[10px] font-medium">{item.label}</span>
            </button>
          )
        })}
      </div>
    </nav>
  )
}

export default MobileNav
