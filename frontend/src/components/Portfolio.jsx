import React, { useEffect, useState } from 'react'
import { RefreshCw, ArrowUp, ArrowDown, ExternalLink, MoreVertical } from 'lucide-react'
import { usePortfolioStore, useMarketStore } from '../store'
import api from '../utils/api'
import { formatCurrency, formatNumber, formatPercent, formatQuantity, getPriceClass, getSymbolName } from '../utils/format'
import clsx from 'clsx'

function Portfolio({ type = 'positions' }) {
  const { positions, holdings, setPositions, setHoldings } = usePortfolioStore()
  const { setSelectedInstrument } = useMarketStore()
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  const data = type === 'positions' ? positions : holdings

  useEffect(() => {
    fetchData()
  }, [type])

  const fetchData = async () => {
    setLoading(true)
    setError(null)

    try {
      if (type === 'positions') {
        const result = await api.getPositions()
        setPositions(result)
      } else {
        const result = await api.getHoldings()
        setHoldings(result)
      }
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  const handleSelectSymbol = (item) => {
    setSelectedInstrument(item.instrument_key, item.trading_symbol || item.symbol)
  }

  // Calculate totals
  const totalPnL = data.reduce((sum, item) => sum + (item.pnl || 0), 0)
  const totalValue = data.reduce((sum, item) => {
    if (type === 'positions') {
      return sum + ((item.last_price || 0) * Math.abs(item.quantity || 0))
    }
    return sum + ((item.last_price || 0) * (item.quantity || 0))
  }, 0)

  return (
    <div className="flex-1 flex flex-col bg-trading-card">
      {/* Header */}
      <div className="h-12 border-b border-trading-border flex items-center justify-between px-4">
        <div className="flex items-center gap-4">
          <h2 className="font-medium capitalize">{type}</h2>
          <span className="text-sm text-trading-muted">({data.length})</span>
        </div>

        <div className="flex items-center gap-4">
          {/* Summary */}
          <div className="flex items-center gap-4 text-sm">
            <span className="text-trading-muted">
              Total Value: <span className="font-mono text-trading-text">{formatCurrency(totalValue)}</span>
            </span>
            <span className="text-trading-muted">
              P&L: <span className={clsx('font-mono', getPriceClass(totalPnL))}>
                {totalPnL >= 0 ? '+' : ''}{formatCurrency(totalPnL)}
              </span>
            </span>
          </div>

          <button
            onClick={fetchData}
            className="p-2 hover:bg-trading-hover rounded-lg transition-colors"
          >
            <RefreshCw size={16} className={clsx('text-trading-muted', loading && 'animate-spin')} />
          </button>
        </div>
      </div>

      {/* Content */}
      <div className="flex-1 overflow-auto">
        {loading && data.length === 0 ? (
          <div className="flex items-center justify-center h-full">
            <div className="w-8 h-8 border-2 border-trading-blue border-t-transparent rounded-full animate-spin"></div>
          </div>
        ) : error ? (
          <div className="flex items-center justify-center h-full">
            <p className="text-trading-red">{error}</p>
          </div>
        ) : data.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-full text-trading-muted">
            <p>No {type} found</p>
          </div>
        ) : (
          <table className="w-full">
            <thead className="sticky top-0 bg-trading-card">
              <tr className="border-b border-trading-border">
                <th className="px-4 py-3 text-left table-header">Symbol</th>
                <th className="px-4 py-3 text-right table-header">Qty</th>
                <th className="px-4 py-3 text-right table-header">Avg Price</th>
                <th className="px-4 py-3 text-right table-header">LTP</th>
                <th className="px-4 py-3 text-right table-header">P&L</th>
                <th className="px-4 py-3 text-right table-header">Change %</th>
                <th className="px-4 py-3 text-center table-header">Actions</th>
              </tr>
            </thead>
            <tbody>
              {data.map((item, idx) => {
                const pnlPercent = item.average_price > 0 
                  ? ((item.last_price - item.average_price) / item.average_price * 100)
                  : 0

                return (
                  <tr key={idx} className="table-row">
                    <td className="px-4 py-3">
                      <button
                        onClick={() => handleSelectSymbol({...item, instrument_key: item.instrument_token})}
                        className="text-left hover:text-trading-blue transition-colors"
                      >
                        <div className="font-medium">{item.trading_symbol || getSymbolName(item.instrument_token)}</div>
                        {type === 'positions' && (
                          <div className="text-xs text-trading-muted">{item.product} • {item.exchange}</div>
                        )}
                        {type === 'holdings' && item.company_name && (
                          <div className="text-xs text-trading-muted truncate max-w-[200px]">{item.company_name}</div>
                        )}
                      </button>
                    </td>
                    <td className="px-4 py-3 text-right font-mono">
                      <span className={clsx(
                        type === 'positions' && (item.quantity >= 0 ? 'text-trading-green' : 'text-trading-red')
                      )}>
                        {formatQuantity(item.quantity)}
                      </span>
                      {type === 'holdings' && item.t1_quantity > 0 && (
                        <div className="text-xs text-trading-muted">T1: {formatQuantity(item.t1_quantity)}</div>
                      )}
                    </td>
                    <td className="px-4 py-3 text-right font-mono">
                      {formatNumber(item.average_price)}
                    </td>
                    <td className="px-4 py-3 text-right font-mono">
                      {formatNumber(item.last_price)}
                    </td>
                    <td className={clsx('px-4 py-3 text-right font-mono font-medium', getPriceClass(item.pnl))}>
                      {item.pnl >= 0 ? '+' : ''}{formatCurrency(item.pnl)}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <span className={clsx(
                        'px-2 py-0.5 rounded text-xs font-medium',
                        pnlPercent >= 0 ? 'bg-trading-green/20 text-trading-green' : 'bg-trading-red/20 text-trading-red'
                      )}>
                        {pnlPercent >= 0 ? '+' : ''}{pnlPercent.toFixed(2)}%
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center justify-center gap-1">
                        <button 
                          onClick={() => handleSelectSymbol({...item, instrument_key: item.instrument_token})}
                          className="p-1.5 hover:bg-trading-hover rounded transition-colors"
                          title="View Chart"
                        >
                          <ExternalLink size={14} className="text-trading-muted" />
                        </button>
                        <button className="p-1.5 hover:bg-trading-hover rounded transition-colors">
                          <MoreVertical size={14} className="text-trading-muted" />
                        </button>
                      </div>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        )}
      </div>

      {/* Footer Summary */}
      {data.length > 0 && (
        <div className="h-12 border-t border-trading-border flex items-center justify-between px-4 bg-trading-bg/50">
          <span className="text-sm text-trading-muted">
            {data.length} {type}
          </span>
          <div className="flex items-center gap-6 text-sm">
            <span>
              Investment: <span className="font-mono font-medium">{formatCurrency(
                data.reduce((sum, item) => sum + (item.average_price * Math.abs(item.quantity)), 0)
              )}</span>
            </span>
            <span>
              Current: <span className="font-mono font-medium">{formatCurrency(totalValue)}</span>
            </span>
            <span className={getPriceClass(totalPnL)}>
              P&L: <span className="font-mono font-medium">
                {totalPnL >= 0 ? '+' : ''}{formatCurrency(totalPnL)}
              </span>
            </span>
          </div>
        </div>
      )}
    </div>
  )
}

export default Portfolio
