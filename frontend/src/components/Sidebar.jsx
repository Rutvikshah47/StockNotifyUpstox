import React from 'react'
import { 
  BarChart3, ShoppingCart, Briefcase, Wallet, 
  ListOrdered, TrendingUp, DollarSign, Clock,
  ChevronRight, Activity
} from 'lucide-react'
import { useUIStore, usePortfolioStore, useOrderStore } from '../store'
import { formatCurrency, formatLargeNumber } from '../utils/format'
import clsx from 'clsx'

const menuItems = [
  { id: 'chart', label: 'Chart', icon: BarChart3 },
  { id: 'watchlist', label: 'Watchlist', icon: TrendingUp },
  { id: 'signals', label: 'Signals', icon: Activity },
  { id: 'orders', label: 'Orders', icon: ListOrdered },
  { id: 'positions', label: 'Positions', icon: Clock },
  { id: 'holdings', label: 'Holdings', icon: Briefcase },
]

function Sidebar() {
  const { activePanel, setActivePanel, sidebarOpen } = useUIStore()
  const { funds, positions, holdings } = usePortfolioStore()
  const { orders } = useOrderStore()

  // Calculate totals
  const totalPnL = positions.reduce((sum, p) => sum + (p.pnl || 0), 0)
  const openOrders = orders.filter(o => o.status === 'open').length
  const availableMargin = funds?.equity?.available_margin || 0

  if (!sidebarOpen) {
    return (
      <aside className="w-16 bg-trading-card border-r border-trading-border flex flex-col py-4">
        {menuItems.map((item) => {
          const Icon = item.icon
          const isActive = activePanel === item.id
          
          return (
            <button
              key={item.id}
              onClick={() => setActivePanel(item.id)}
              className={clsx(
                'w-full p-3 flex justify-center transition-colors relative',
                isActive ? 'text-trading-blue bg-trading-blue/10' : 'text-trading-muted hover:text-trading-text hover:bg-trading-hover/50'
              )}
              title={item.label}
            >
              <Icon size={20} />
              {isActive && (
                <div className="absolute left-0 top-1/2 -translate-y-1/2 w-0.5 h-6 bg-trading-blue rounded-r"></div>
              )}
            </button>
          )
        })}
      </aside>
    )
  }

  const handleMenuClick = (itemId) => {
    setActivePanel(itemId)
    // Close sidebar on mobile after selection
    if (window.innerWidth < 768) {
      useUIStore.getState().toggleSidebar()
    }
  }

  return (
    <aside className="w-64 bg-trading-card border-r border-trading-border flex flex-col h-full">
      {/* Account Summary */}
      <div className="p-4 border-b border-trading-border">
        <h3 className="text-xs uppercase text-trading-muted font-medium mb-3">Account</h3>
        
        <div className="space-y-3">
          <div className="flex justify-between items-center">
            <span className="text-sm text-trading-muted">Available Margin</span>
            <span className="font-mono text-sm font-medium">
              {formatCurrency(availableMargin)}
            </span>
          </div>
          
          <div className="flex justify-between items-center">
            <span className="text-sm text-trading-muted">Day P&L</span>
            <span className={clsx(
              'font-mono text-sm font-medium',
              totalPnL >= 0 ? 'text-trading-green' : 'text-trading-red'
            )}>
              {totalPnL >= 0 ? '+' : ''}{formatCurrency(totalPnL)}
            </span>
          </div>

          <div className="flex justify-between items-center">
            <span className="text-sm text-trading-muted">Open Orders</span>
            <span className="font-mono text-sm font-medium">{openOrders}</span>
          </div>
        </div>
      </div>

      {/* Navigation */}
      <nav className="flex-1 py-2">
        {menuItems.map((item) => {
          const Icon = item.icon
          const isActive = activePanel === item.id
          
          let badge = null
          if (item.id === 'orders' && openOrders > 0) {
            badge = openOrders
          } else if (item.id === 'positions' && positions.length > 0) {
            badge = positions.length
          } else if (item.id === 'holdings' && holdings.length > 0) {
            badge = holdings.length
          }

          return (
            <button
              key={item.id}
              onClick={() => handleMenuClick(item.id)}
              className={clsx(
                'w-full px-4 py-3 flex items-center gap-3 transition-colors relative',
                isActive ? 'text-trading-blue bg-trading-blue/10' : 'text-trading-muted hover:text-trading-text hover:bg-trading-hover/50'
              )}
            >
              <Icon size={18} />
              <span className="text-sm font-medium">{item.label}</span>
              
              {badge !== null && (
                <span className={clsx(
                  'ml-auto text-xs px-2 py-0.5 rounded-full',
                  isActive ? 'bg-trading-blue/20 text-trading-blue' : 'bg-trading-hover text-trading-muted'
                )}>
                  {badge}
                </span>
              )}
              
              {isActive && (
                <div className="absolute left-0 top-1/2 -translate-y-1/2 w-0.5 h-6 bg-trading-blue rounded-r"></div>
              )}
            </button>
          )
        })}
      </nav>

      {/* Quick Actions */}
      <div className="p-4 border-t border-trading-border">
        <button 
          onClick={() => useUIStore.getState().setOrderPanelOpen(true)}
          className="w-full btn-primary flex items-center justify-center gap-2"
        >
          <ShoppingCart size={16} />
          <span>Place Order</span>
        </button>
      </div>
    </aside>
  )
}

export default Sidebar
