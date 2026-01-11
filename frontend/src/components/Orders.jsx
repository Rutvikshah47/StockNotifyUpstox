import React, { useEffect, useState } from 'react'
import { RefreshCw, X, Edit2, Clock, CheckCircle, XCircle, AlertTriangle, MoreVertical } from 'lucide-react'
import { useOrderStore } from '../store'
import api from '../utils/api'
import { formatCurrency, formatNumber, formatDateTime, formatQuantity } from '../utils/format'
import clsx from 'clsx'

const STATUS_CONFIG = {
  'open': { icon: Clock, color: 'text-trading-yellow', bg: 'bg-trading-yellow/10' },
  'pending': { icon: Clock, color: 'text-trading-yellow', bg: 'bg-trading-yellow/10' },
  'complete': { icon: CheckCircle, color: 'text-trading-green', bg: 'bg-trading-green/10' },
  'rejected': { icon: XCircle, color: 'text-trading-red', bg: 'bg-trading-red/10' },
  'cancelled': { icon: XCircle, color: 'text-trading-muted', bg: 'bg-trading-hover' },
  'trigger pending': { icon: AlertTriangle, color: 'text-trading-yellow', bg: 'bg-trading-yellow/10' },
}

const TABS = [
  { id: 'orders', label: 'Orders' },
  { id: 'trades', label: 'Trades' },
  { id: 'gtt', label: 'GTT' },
]

function Orders() {
  const { orders, trades, gttOrders, setOrders, setTrades, setGttOrders } = useOrderStore()
  const [activeTab, setActiveTab] = useState('orders')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  useEffect(() => {
    fetchData()
  }, [activeTab])

  const fetchData = async () => {
    setLoading(true)
    setError(null)

    try {
      if (activeTab === 'orders') {
        const result = await api.getOrders()
        setOrders(result)
      } else if (activeTab === 'trades') {
        const result = await api.getTrades()
        setTrades(result)
      } else if (activeTab === 'gtt') {
        const result = await api.getGttOrders()
        setGttOrders(result)
      }
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  const handleCancelOrder = async (orderId) => {
    if (!confirm('Are you sure you want to cancel this order?')) return

    try {
      await api.cancelOrder(orderId)
      fetchData()
    } catch (err) {
      alert(`Failed to cancel order: ${err.message}`)
    }
  }

  const handleCancelGtt = async (gttOrderId) => {
    if (!confirm('Are you sure you want to cancel this GTT order?')) return

    try {
      await api.cancelGttOrder(gttOrderId)
      fetchData()
    } catch (err) {
      alert(`Failed to cancel GTT order: ${err.message}`)
    }
  }

  const getData = () => {
    if (activeTab === 'orders') return orders
    if (activeTab === 'trades') return trades
    if (activeTab === 'gtt') return gttOrders
    return []
  }

  const data = getData()

  return (
    <div className="flex-1 flex flex-col bg-trading-card">
      {/* Header */}
      <div className="h-12 border-b border-trading-border flex items-center justify-between px-4">
        <div className="flex items-center gap-4">
          {TABS.map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={clsx(
                'tab',
                activeTab === tab.id && 'tab-active'
              )}
            >
              {tab.label}
            </button>
          ))}
        </div>

        <button
          onClick={fetchData}
          className="p-2 hover:bg-trading-hover rounded-lg transition-colors"
        >
          <RefreshCw size={16} className={clsx('text-trading-muted', loading && 'animate-spin')} />
        </button>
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
            <p>No {activeTab} found</p>
          </div>
        ) : activeTab === 'orders' ? (
          <OrdersTable orders={orders} onCancel={handleCancelOrder} />
        ) : activeTab === 'trades' ? (
          <TradesTable trades={trades} />
        ) : (
          <GttTable gttOrders={gttOrders} onCancel={handleCancelGtt} />
        )}
      </div>
    </div>
  )
}

function OrdersTable({ orders, onCancel }) {
  return (
    <table className="w-full">
      <thead className="sticky top-0 bg-trading-card">
        <tr className="border-b border-trading-border">
          <th className="px-4 py-3 text-left table-header">Time</th>
          <th className="px-4 py-3 text-left table-header">Symbol</th>
          <th className="px-4 py-3 text-center table-header">Side</th>
          <th className="px-4 py-3 text-right table-header">Qty</th>
          <th className="px-4 py-3 text-right table-header">Price</th>
          <th className="px-4 py-3 text-right table-header">Avg Price</th>
          <th className="px-4 py-3 text-center table-header">Status</th>
          <th className="px-4 py-3 text-center table-header">Actions</th>
        </tr>
      </thead>
      <tbody>
        {orders.map((order, idx) => {
          const status = order.status?.toLowerCase() || 'pending'
          const statusConfig = STATUS_CONFIG[status] || STATUS_CONFIG.pending
          const StatusIcon = statusConfig.icon

          return (
            <tr key={idx} className="table-row">
              <td className="px-4 py-3 text-sm text-trading-muted">
                {formatDateTime(order.order_timestamp || order.exchange_timestamp)}
              </td>
              <td className="px-4 py-3">
                <div className="font-medium">{order.trading_symbol}</div>
                <div className="text-xs text-trading-muted">{order.order_type} • {order.product}</div>
              </td>
              <td className="px-4 py-3 text-center">
                <span className={clsx(
                  'px-2 py-1 rounded text-xs font-medium',
                  order.transaction_type === 'BUY' 
                    ? 'bg-trading-green/20 text-trading-green' 
                    : 'bg-trading-red/20 text-trading-red'
                )}>
                  {order.transaction_type}
                </span>
              </td>
              <td className="px-4 py-3 text-right font-mono">
                {formatQuantity(order.filled_quantity || 0)} / {formatQuantity(order.quantity)}
              </td>
              <td className="px-4 py-3 text-right font-mono">
                {order.price > 0 ? formatNumber(order.price) : 'Market'}
              </td>
              <td className="px-4 py-3 text-right font-mono">
                {order.average_price > 0 ? formatNumber(order.average_price) : '-'}
              </td>
              <td className="px-4 py-3 text-center">
                <span className={clsx('inline-flex items-center gap-1 px-2 py-1 rounded text-xs font-medium', statusConfig.bg, statusConfig.color)}>
                  <StatusIcon size={12} />
                  {order.status}
                </span>
              </td>
              <td className="px-4 py-3">
                <div className="flex items-center justify-center gap-1">
                  {['open', 'pending', 'trigger pending'].includes(status) && (
                    <>
                      <button className="p-1.5 hover:bg-trading-hover rounded transition-colors" title="Modify">
                        <Edit2 size={14} className="text-trading-muted" />
                      </button>
                      <button 
                        onClick={() => onCancel(order.order_id)}
                        className="p-1.5 hover:bg-trading-red/20 rounded transition-colors"
                        title="Cancel"
                      >
                        <X size={14} className="text-trading-red" />
                      </button>
                    </>
                  )}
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
  )
}

function TradesTable({ trades }) {
  return (
    <table className="w-full">
      <thead className="sticky top-0 bg-trading-card">
        <tr className="border-b border-trading-border">
          <th className="px-4 py-3 text-left table-header">Time</th>
          <th className="px-4 py-3 text-left table-header">Symbol</th>
          <th className="px-4 py-3 text-center table-header">Side</th>
          <th className="px-4 py-3 text-right table-header">Qty</th>
          <th className="px-4 py-3 text-right table-header">Price</th>
          <th className="px-4 py-3 text-left table-header">Trade ID</th>
          <th className="px-4 py-3 text-left table-header">Order ID</th>
        </tr>
      </thead>
      <tbody>
        {trades.map((trade, idx) => (
          <tr key={idx} className="table-row">
            <td className="px-4 py-3 text-sm text-trading-muted">
              {formatDateTime(trade.exchange_time)}
            </td>
            <td className="px-4 py-3">
              <div className="font-medium">{trade.trading_symbol}</div>
              <div className="text-xs text-trading-muted">{trade.order_type} • {trade.product}</div>
            </td>
            <td className="px-4 py-3 text-center">
              <span className={clsx(
                'px-2 py-1 rounded text-xs font-medium',
                trade.transaction_type === 'BUY' 
                  ? 'bg-trading-green/20 text-trading-green' 
                  : 'bg-trading-red/20 text-trading-red'
              )}>
                {trade.transaction_type}
              </span>
            </td>
            <td className="px-4 py-3 text-right font-mono">
              {formatQuantity(trade.quantity)}
            </td>
            <td className="px-4 py-3 text-right font-mono">
              {formatNumber(trade.average_price)}
            </td>
            <td className="px-4 py-3 text-sm text-trading-muted font-mono">
              {trade.trade_id}
            </td>
            <td className="px-4 py-3 text-sm text-trading-muted font-mono">
              {trade.order_id?.slice(0, 8)}...
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

function GttTable({ gttOrders, onCancel }) {
  return (
    <table className="w-full">
      <thead className="sticky top-0 bg-trading-card">
        <tr className="border-b border-trading-border">
          <th className="px-4 py-3 text-left table-header">Symbol</th>
          <th className="px-4 py-3 text-center table-header">Type</th>
          <th className="px-4 py-3 text-right table-header">Trigger</th>
          <th className="px-4 py-3 text-right table-header">Qty</th>
          <th className="px-4 py-3 text-right table-header">Price</th>
          <th className="px-4 py-3 text-center table-header">Status</th>
          <th className="px-4 py-3 text-center table-header">Actions</th>
        </tr>
      </thead>
      <tbody>
        {gttOrders.map((gtt, idx) => (
          <tr key={idx} className="table-row">
            <td className="px-4 py-3 font-medium">
              {gtt.trading_symbol || gtt.instrument_token}
            </td>
            <td className="px-4 py-3 text-center">
              <span className={clsx(
                'px-2 py-1 rounded text-xs font-medium',
                gtt.transaction_type === 'BUY' 
                  ? 'bg-trading-green/20 text-trading-green' 
                  : 'bg-trading-red/20 text-trading-red'
              )}>
                {gtt.transaction_type}
              </span>
            </td>
            <td className="px-4 py-3 text-right font-mono">
              {formatNumber(gtt.trigger_price)}
            </td>
            <td className="px-4 py-3 text-right font-mono">
              {formatQuantity(gtt.quantity)}
            </td>
            <td className="px-4 py-3 text-right font-mono">
              {gtt.price > 0 ? formatNumber(gtt.price) : 'Market'}
            </td>
            <td className="px-4 py-3 text-center">
              <span className="px-2 py-1 rounded text-xs font-medium bg-trading-yellow/10 text-trading-yellow">
                {gtt.status || 'Active'}
              </span>
            </td>
            <td className="px-4 py-3">
              <div className="flex items-center justify-center gap-1">
                <button 
                  onClick={() => onCancel(gtt.gtt_order_id)}
                  className="p-1.5 hover:bg-trading-red/20 rounded transition-colors"
                  title="Cancel"
                >
                  <X size={14} className="text-trading-red" />
                </button>
              </div>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

export default Orders
