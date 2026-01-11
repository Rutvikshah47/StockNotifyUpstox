import React, { useEffect, useState } from 'react'
import { RefreshCw, Trash2, TrendingUp, TrendingDown, Bell, AlertTriangle, Activity, Radio } from 'lucide-react'
import api from '../utils/api'
import { useMarketStore } from '../store'
import clsx from 'clsx'

function SignalsDashboard() {
  const [signals, setSignals] = useState([])
  const [loading, setLoading] = useState(false)
  const [scannerStatus, setScannerStatus] = useState({ running: false })
  const { setSelectedInstrument } = useMarketStore()

  useEffect(() => {
    fetchSignals()
    fetchScannerStatus()
    
    // Auto-refresh every 30 seconds
    const interval = setInterval(() => {
      fetchSignals()
      fetchScannerStatus()
    }, 30000)
    
    return () => clearInterval(interval)
  }, [])

  const fetchSignals = async () => {
    setLoading(true)
    try {
      const result = await api.getRecentSignals()
      setSignals(result || [])
    } catch (err) {
      console.error('Failed to fetch signals:', err)
    } finally {
      setLoading(false)
    }
  }

  const fetchScannerStatus = async () => {
    try {
      const status = await api.getScannerStatus()
      setScannerStatus(status)
    } catch (err) {
      console.error('Failed to fetch scanner status:', err)
    }
  }

  const toggleScanner = async () => {
    try {
      if (scannerStatus.running) {
        await api.stopScanner()
      } else {
        await api.startScanner()
      }
      fetchScannerStatus()
    } catch (err) {
      console.error('Failed to toggle scanner:', err)
    }
  }

  const clearSignals = async () => {
    try {
      await api.clearSignals()
      setSignals([])
    } catch (err) {
      console.error('Failed to clear signals:', err)
    }
  }

  const handleSignalClick = (signal) => {
    if (signal.instrument_key) {
      setSelectedInstrument(signal.instrument_key, signal.name)
    }
  }

  const getSignalIcon = (type) => {
    if (type === 'BUY') return <TrendingUp className="text-emerald-400" size={16} />
    if (type === 'SELL') return <TrendingDown className="text-red-400" size={16} />
    return <AlertTriangle className="text-yellow-400" size={16} />
  }

  const getStrategyLabel = (strategy) => {
    const labels = {
      'rsi_cross_30': 'RSI Cross 30',
      'rsi_cross_70': 'RSI Cross 70',
      'range_breakout': 'Range Breakout',
      'ema_crossover': 'EMA Cross',
    }
    return labels[strategy] || strategy
  }

  const formatTime = (isoString) => {
    if (!isoString) return ''
    const date = new Date(isoString)
    return date.toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })
  }

  return (
    <div className="flex-1 flex flex-col bg-trading-card">
      {/* Header */}
      <div className="h-12 border-b border-trading-border flex items-center justify-between px-4">
        <div className="flex items-center gap-2">
          <Activity size={18} className="text-trading-blue" />
          <h2 className="font-medium">Signal Dashboard</h2>
          <span className="text-sm text-trading-muted">({signals.length})</span>
        </div>

        <div className="flex items-center gap-2">
          {/* Scanner Status */}
          <button
            onClick={toggleScanner}
            className={clsx(
              'flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-sm transition-colors',
              scannerStatus.running
                ? 'bg-emerald-500/20 text-emerald-400 hover:bg-emerald-500/30'
                : 'bg-trading-hover text-trading-muted hover:text-white'
            )}
          >
            <Radio size={14} className={scannerStatus.running ? 'animate-pulse' : ''} />
            {scannerStatus.running ? 'Scanner ON' : 'Scanner OFF'}
          </button>
          
          <button
            onClick={clearSignals}
            className="p-2 hover:bg-trading-hover rounded-lg transition-colors"
            title="Clear all signals"
          >
            <Trash2 size={16} className="text-trading-muted" />
          </button>
          <button
            onClick={fetchSignals}
            className="p-2 hover:bg-trading-hover rounded-lg transition-colors"
          >
            <RefreshCw size={16} className={clsx('text-trading-muted', loading && 'animate-spin')} />
          </button>
        </div>
      </div>

      {/* Content */}
      <div className="flex-1 overflow-auto">
        {loading && signals.length === 0 ? (
          <div className="flex items-center justify-center h-full">
            <div className="w-8 h-8 border-2 border-trading-blue border-t-transparent rounded-full animate-spin"></div>
          </div>
        ) : signals.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-full text-trading-muted">
            <Bell size={48} className="mb-4 opacity-30" />
            <p className="mb-2">No signals yet</p>
            <p className="text-sm text-center max-w-xs">
              {scannerStatus.running 
                ? 'Waiting for signals from watchlist instruments...'
                : 'Start the scanner to receive signals'}
            </p>
          </div>
        ) : (
          <div className="divide-y divide-trading-border/50">
            {signals.map((signal, idx) => (
              <button
                key={idx}
                onClick={() => handleSignalClick(signal)}
                className="w-full px-4 py-3 hover:bg-trading-hover/30 transition-colors text-left"
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-3">
                    {getSignalIcon(signal.type)}
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-medium">{signal.name || 'Unknown'}</span>
                        <span className={clsx(
                          'px-1.5 py-0.5 text-xs font-medium rounded',
                          signal.type === 'BUY' ? 'bg-emerald-500/20 text-emerald-400' : 'bg-red-500/20 text-red-400'
                        )}>
                          {signal.type}
                        </span>
                      </div>
                      <div className="flex items-center gap-2 text-sm text-trading-muted">
                        <span>{getStrategyLabel(signal.strategy)}</span>
                        <span>•</span>
                        <span>₹{typeof signal.price === 'number' ? signal.price.toFixed(2) : signal.price}</span>
                      </div>
                    </div>
                  </div>
                  
                  <div className="text-right">
                    <p className="text-sm text-trading-muted">{formatTime(signal.notified_at)}</p>
                  </div>
                </div>
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Scanner Info */}
      {scannerStatus.running && (
        <div className="p-3 border-t border-trading-border bg-emerald-500/5">
          <div className="flex items-center justify-between text-sm">
            <div className="flex items-center gap-2 text-emerald-400">
              <Radio size={14} className="animate-pulse" />
              <span>Scanner active - checking every 60s</span>
            </div>
            <span className="text-trading-muted">{scannerStatus.recent_signals_count || 0} signals today</span>
          </div>
        </div>
      )}
    </div>
  )
}

export default SignalsDashboard
