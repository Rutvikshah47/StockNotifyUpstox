import React, { useEffect, useRef, useState, useCallback } from 'react'
import { createChart } from 'lightweight-charts'
import { RefreshCw, Maximize2, Minus, Plus, Grid, Settings, ChevronDown, Target, TrendingUp, TrendingDown, Activity, Focus, Expand, Wifi } from 'lucide-react'
import { useMarketStore, useUIStore } from '../store'
import api from '../utils/api'
import { formatNumber, getSymbolName } from '../utils/format'
import clsx from 'clsx'
import socketService from '../services/socket'

const INTERVALS = [
  { label: '1m', value: '1minute' },
  { label: '5m', value: '5minute' },
  { label: '15m', value: '15minute' },
  { label: '30m', value: '30minute' },
  { label: '1H', value: '1hour' },
  { label: '1D', value: 'day' },
  { label: '1W', value: 'week' },
  { label: '1M', value: 'month' },
]


function Chart() {
  const chartContainerRef = useRef(null)
  const chartRef = useRef(null)
  const candleSeriesRef = useRef(null)
  const volumeSeriesRef = useRef(null)
  const rsiSeriesRef = useRef(null)
  
  const { selectedInstrument, selectedInstrumentName, selectedInterval, candles, volume, rsi, signals, setSelectedInterval, setChartData, ltp, streamStatus } = useMarketStore()
  const { setOrderPanelOpen } = useUIStore()
  
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [priceInfo, setPriceInfo] = useState({})
  const [showGrid, setShowGrid] = useState(true)
  const [showStrategies, setShowStrategies] = useState(false)
  const [strategies, setStrategies] = useState({})
  const [tooltip, setTooltip] = useState({ visible: false, x: 0, y: 0, content: '', type: '', strategy: '', price: 0 })
  
  // Auto-dismiss tooltip after 3 seconds
  useEffect(() => {
    if (tooltip.visible) {
      const timer = setTimeout(() => {
        setTooltip({ visible: false, x: 0, y: 0, content: '', type: '', strategy: '', price: 0 })
      }, 3000)
      return () => clearTimeout(timer)
    }
  }, [tooltip.visible, tooltip.x, tooltip.y])
  
  // Dismiss tooltip on click outside (anywhere on chart)
  const dismissTooltip = useCallback(() => {
    if (tooltip.visible) {
      setTooltip({ visible: false, x: 0, y: 0, content: '', type: '', strategy: '', price: 0 })
    }
  }, [tooltip.visible])
  const strategiesRef = useRef(strategies)

  // Keep strategiesRef in sync
  useEffect(() => {
    strategiesRef.current = strategies
  }, [strategies])

  // Subscribe to selected instrument for real-time updates
  useEffect(() => {
    if (selectedInstrument && streamStatus === 'connected') {
      console.log('📡 Subscribing to chart instrument:', selectedInstrument)
      socketService.subscribe([selectedInstrument])
    }
  }, [selectedInstrument, streamStatus])

  // Update chart with real-time tick data
  useEffect(() => {
    const liveTick = ltp[selectedInstrument]
    if (liveTick && candleSeriesRef.current && candles.length > 0) {
      // Update the last candle with live price
      const lastCandle = candles[candles.length - 1]
      if (lastCandle) {
        const updatedCandle = {
          time: lastCandle.time,
          open: lastCandle.open,
          high: Math.max(lastCandle.high, liveTick.ltp),
          low: Math.min(lastCandle.low, liveTick.ltp),
          close: liveTick.ltp,
        }
        candleSeriesRef.current.update(updatedCandle)
      }
    }
  }, [ltp, selectedInstrument, candles])

  // Initialize chart
  useEffect(() => {
    if (!chartContainerRef.current) return

    const chart = createChart(chartContainerRef.current, {
      layout: {
        background: { type: 'solid', color: '#0d1117' },
        textColor: '#8b949e',
        fontFamily: "'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif",
      },
      grid: {
        vertLines: { color: '#21262d' },
        horzLines: { color: '#21262d' },
      },
      crosshair: {
        mode: 0,
        vertLine: {
          width: 1,
          color: '#484f58',
          style: 0,
          labelVisible: true,
          labelBackgroundColor: '#30363d',
        },
        horzLine: {
          width: 1,
          color: '#484f58',
          style: 0,
          labelVisible: true,
          labelBackgroundColor: '#30363d',
        },
      },
      rightPriceScale: {
        borderColor: '#21262d',
        scaleMargins: { top: 0.02, bottom: 0.25 },
      },
      timeScale: {
        borderColor: '#21262d',
        timeVisible: true,
        secondsVisible: false,
      },
      width: chartContainerRef.current.clientWidth,
      height: chartContainerRef.current.clientHeight,
    })

    // Candle series - using consistent green (#3fb98d)
    const candleSeries = chart.addCandlestickSeries({
      upColor: '#3fb98d',
      downColor: '#f85149',
      borderUpColor: '#3fb98d',
      borderDownColor: '#f85149',
      wickUpColor: '#3fb98d',
      wickDownColor: '#f85149',
      lastValueVisible: true,
      priceLineVisible: true,
    })

    // Volume series
    const volumeSeries = chart.addHistogramSeries({
      priceFormat: { type: 'volume' },
      priceScaleId: 'volume',
      crosshairMarkerVisible: true,
    })
    chart.priceScale('volume').applyOptions({
      scaleMargins: { top: 0.85, bottom: 0.02 },
      drawTicks: false,
    })

    // RSI series
    const rsiSeries = chart.addLineSeries({
      color: '#a371f7',
      lineWidth: 2,
      priceScaleId: 'rsi',
      crosshairMarkerVisible: true,
      crosshairMarkerRadius: 4,
    })
    chart.priceScale('rsi').applyOptions({
      scaleMargins: { top: 0.78, bottom: 0.12 },
      borderVisible: false,
      drawTicks: false,
    })
    
    // RSI reference lines (70 and 30) in yellow
    rsiSeries.createPriceLine({
      price: 70,
      color: '#f7b731',
      lineWidth: 1,
      lineStyle: 2, // Dashed
      axisLabelVisible: true,
      title: '70',
    })
    rsiSeries.createPriceLine({
      price: 30,
      color: '#f7b731',
      lineWidth: 1,
      lineStyle: 2, // Dashed
      axisLabelVisible: true,
      title: '30',
    })

    chartRef.current = chart
    candleSeriesRef.current = candleSeries
    volumeSeriesRef.current = volumeSeries
    rsiSeriesRef.current = rsiSeries

    // Crosshair move handler
    chart.subscribeCrosshairMove((param) => {
      if (param.time) {
        const candle = param.seriesData.get(candleSeries)
        const vol = param.seriesData.get(volumeSeries)
        const rsiVal = param.seriesData.get(rsiSeries)
        
        if (candle) {
          setPriceInfo({
            open: candle.open,
            high: candle.high,
            low: candle.low,
            close: candle.close,
            volume: vol?.value,
            rsi: rsiVal?.value,
            change: candle.open ? ((candle.close - candle.open) / candle.open * 100).toFixed(2) : '0.00',
          })
        }
        
        // Check for signal at this time
        const currentSignals = useMarketStore.getState().signals
        const currentStrategies = strategiesRef.current
        const paramTime = typeof param.time === 'object' ? param.time.timestamp : param.time
        
        const signalAtTime = currentSignals.find(s => {
          const sigTime = typeof s.time === 'object' ? s.time.timestamp : s.time
          if (sigTime !== paramTime) return false
          
          const strategyKey = s.strategy || ''
          if (currentStrategies && currentStrategies[strategyKey]) {
            return currentStrategies[strategyKey].enabled === true
          }
          return false
        })
        
        if (signalAtTime && param.point) {
          setTooltip({
            visible: true,
            x: param.point.x,
            y: param.point.y,
            content: signalAtTime.label || `${signalAtTime.type} @ ${typeof signalAtTime.price === 'number' ? signalAtTime.price.toFixed(2) : 'N/A'}`,
            type: signalAtTime.type,
            strategy: signalAtTime.strategy,
            price: signalAtTime.price
          })
        } else {
          setTooltip({ visible: false, x: 0, y: 0, content: '', type: '', strategy: '', price: 0 })
        }
      } else {
        setTooltip({ visible: false, x: 0, y: 0, content: '', type: '', strategy: '', price: 0 })
      }
    })

    // Click handler for mobile tooltip (tap to show/hide)
    chart.subscribeClick((param) => {
      if (param.time && param.point) {
        const currentSignals = useMarketStore.getState().signals
        const currentStrategies = strategiesRef.current
        const paramTime = typeof param.time === 'object' ? param.time.timestamp : param.time
        
        const signalAtTime = currentSignals.find(s => {
          const sigTime = typeof s.time === 'object' ? s.time.timestamp : s.time
          if (Math.abs(sigTime - paramTime) > 60) return false // Allow 1 minute tolerance for tap
          
          const strategyKey = s.strategy || ''
          if (currentStrategies && currentStrategies[strategyKey]) {
            return currentStrategies[strategyKey].enabled === true
          }
          return false
        })
        
        if (signalAtTime) {
          setTooltip({
            visible: true,
            x: param.point.x,
            y: param.point.y,
            content: signalAtTime.label || `${signalAtTime.type} @ ${typeof signalAtTime.price === 'number' ? signalAtTime.price.toFixed(2) : 'N/A'}`,
            type: signalAtTime.type,
            strategy: signalAtTime.strategy,
            price: signalAtTime.price
          })
        }
      }
    })

    // Resize handler
    const handleResize = () => {
      if (chartContainerRef.current && chart) {
        chart.applyOptions({
          width: chartContainerRef.current.clientWidth,
          height: chartContainerRef.current.clientHeight,
        })
      }
    }

    // Use ResizeObserver to detect container size changes (e.g., sidebar toggle)
    const resizeObserver = new ResizeObserver((entries) => {
      if (entries[0]) {
        handleResize()
      }
    })
    
    if (chartContainerRef.current) {
      resizeObserver.observe(chartContainerRef.current)
    }

    window.addEventListener('resize', handleResize)

    return () => {
      window.removeEventListener('resize', handleResize)
      resizeObserver.disconnect()
      chart.remove()
    }
  }, [])

  // Load strategies on mount
  useEffect(() => {
    fetchStrategies()
  }, [])
  
  // Fetch data when instrument or interval changes
  useEffect(() => {
    fetchChartData()
  }, [selectedInstrument, selectedInterval])
  
  const fetchStrategies = async () => {
    try {
      const data = await api.getStrategies()
      if (data && typeof data === 'object') {
        setStrategies(data)
      }
    } catch (err) {
      console.error('Failed to load strategies:', err)
      setStrategies({
        'RSI_CROSS_30': { name: 'RSI Cross 30', description: 'Buy when RSI crosses above 30', type: 'BUY', enabled: true },
        'RSI_CROSS_70': { name: 'RSI Cross 70', description: 'Sell when RSI crosses below 70', type: 'SELL', enabled: true },
      })
    }
  }
  
  const toggleStrategy = async (key, currentEnabled) => {
    try {
      await api.updateStrategy(key, !currentEnabled)
      setStrategies(prev => ({
        ...prev,
        [key]: { ...prev[key], enabled: !currentEnabled }
      }))
      fetchChartData()
    } catch (err) {
      console.error('Failed to toggle strategy:', err)
    }
  }

  // Update chart data
  useEffect(() => {
    if (!candleSeriesRef.current || !volumeSeriesRef.current || !rsiSeriesRef.current) return

    // Clear old data first
    candleSeriesRef.current.setData([])
    volumeSeriesRef.current.setData([])
    rsiSeriesRef.current.setData([])
    candleSeriesRef.current.setMarkers([])

    if (candles.length > 0) {
      setTimeout(() => {
        if (!candleSeriesRef.current) return
        
        candleSeriesRef.current.setData(candles)
        
        // Filter signals based on enabled strategies
        const enabledSignals = signals.filter(s => {
          const strategyKey = s.strategy || ''
          if (strategyKey && strategies[strategyKey]) {
            return strategies[strategyKey].enabled === true
          }
          return false
        })
        
        // Set markers
        const markers = enabledSignals.map(s => ({
          time: s.time,
          position: s.type === 'BUY' ? 'belowBar' : 'aboveBar',
          color: s.type === 'BUY' ? '#3fb98d' : '#f85149',
          shape: s.type === 'BUY' ? 'arrowUp' : 'arrowDown',
          text: s.type === 'BUY' ? 'B' : 'S',
          id: `${s.time}-${s.type}`,
        }))
        candleSeriesRef.current.setMarkers(markers)
        
        if (volume.length > 0 && volumeSeriesRef.current) {
          volumeSeriesRef.current.setData(volume)
        }

        if (rsi.length > 0 && rsiSeriesRef.current) {
          rsiSeriesRef.current.setData(rsi)
        }
        
        // Default view: 80 candles for optimal visibility
        if (chartRef.current && candles.length > 0) {
          const optimalCandles = 80  // Good for all intervals
          
          if (candles.length > optimalCandles) {
            const startIdx = candles.length - optimalCandles
            const fromCandle = candles[startIdx]
            const toCandle = candles[candles.length - 1]
            
            if (fromCandle && toCandle) {
              chartRef.current.timeScale().setVisibleRange({
                from: fromCandle.time,
                to: toCandle.time
              })
            }
          } else {
            chartRef.current.timeScale().fitContent()
          }
        }
      }, 50)
    }

    // Update price info
    if (candles.length > 0) {
      const last = candles[candles.length - 1]
      const lastVol = volume[volume.length - 1]
      const lastRsi = rsi[rsi.length - 1]
      
      setPriceInfo({
        open: last.open,
        high: last.high,
        low: last.low,
        close: last.close,
        volume: lastVol?.value,
        rsi: lastRsi?.value,
        change: last.open ? ((last.close - last.open) / last.open * 100).toFixed(2) : '0.00',
      })
    }
  }, [candles, volume, rsi, signals, strategies])

  const fetchChartData = async () => {
    if (!selectedInstrument) return

    setLoading(true)
    setError(null)
    setChartData({ candles: [], volume: [], rsi: [], signals: [] })

    try {
      const data = await api.getCandles(selectedInstrument, selectedInterval)
      
      if (data.error) {
        setError(data.error)
        return
      }
      
      const chartData = {
        candles: data.candles || data || [],
        volume: data.volume || [],
        rsi: data.rsi || [],
        signals: data.signals || []
      }
      
      if (chartData.candles.length === 0) {
        setError('No data available for this interval')
      }
      
      setChartData(chartData)
    } catch (err) {
      console.error('Failed to fetch chart data:', err)
      setError(err.message || 'Failed to load chart data')
    } finally {
      setLoading(false)
    }
  }

  const handleIntervalChange = (interval) => {
    setSelectedInterval(interval)
  }

  const toggleGrid = () => {
    setShowGrid(!showGrid)
    if (chartRef.current) {
      chartRef.current.applyOptions({
        grid: {
          vertLines: { visible: !showGrid },
          horzLines: { visible: !showGrid },
        }
      })
    }
  }

  const zoomIn = () => {
    if (chartRef.current) {
      const range = chartRef.current.timeScale().getVisibleRange()
      if (range) {
        const span = range.to - range.from
        chartRef.current.timeScale().setVisibleRange({
          from: range.from + span / 4,
          to: range.to - span / 4,
        })
      }
    }
  }

  const zoomOut = () => {
    if (chartRef.current) {
      const range = chartRef.current.timeScale().getVisibleRange()
      if (range) {
        const span = range.to - range.from
        chartRef.current.timeScale().setVisibleRange({
          from: range.from - span / 2,
          to: range.to + span / 2,
        })
      }
    }
  }

  const fitToScreen = () => {
    // Show optimal number of candles (80) for clear visibility
    if (chartRef.current && candles.length > 0) {
      const optimalCandles = 80
      const startIdx = Math.max(0, candles.length - optimalCandles)
      const fromCandle = candles[startIdx]
      const toCandle = candles[candles.length - 1]
      
      if (fromCandle && toCandle) {
        chartRef.current.timeScale().setVisibleRange({
          from: fromCandle.time,
          to: toCandle.time
        })
      }
    }
  }

  const resetZoom = () => {
    // Show all data
    if (chartRef.current) {
      chartRef.current.timeScale().fitContent()
    }
  }

  const changePercent = priceInfo.change || 0
  const isPositive = changePercent >= 0

  return (
    <div className="flex-1 flex flex-col bg-[#0d1117]">
      {/* Header - Responsive */}
      <div className="border-b border-[#21262d]">
        {/* Row 1: Symbol, Price, Timeframes, Tools */}
        <div className="min-h-[48px] flex flex-wrap items-center justify-between px-2 sm:px-4 py-2 gap-2">
          {/* Left: Symbol & Price */}
          <div className="flex items-center gap-2 sm:gap-3 min-w-0">
            <span className="text-sm sm:text-base font-semibold text-white truncate max-w-[120px] sm:max-w-none">{selectedInstrumentName || getSymbolName(selectedInstrument)}</span>
            {/* Connection indicator - hidden on mobile */}
            {streamStatus === 'connected' && (
              <span className="hidden sm:flex items-center gap-1 px-1.5 py-0.5 bg-blue-500/20 text-blue-400 text-[10px] rounded-full" title="WebSocket connected - real-time updates enabled">
                <Wifi size={8} />
              </span>
            )}
            {(() => {
              // Use live price if available, otherwise use chart price
              const liveTick = ltp[selectedInstrument]
              const displayPrice = liveTick?.ltp || priceInfo.close
              const displayChange = liveTick?.change_percent ?? changePercent
              const isLivePositive = displayChange >= 0
              
              return displayPrice ? (
                <div className="flex items-center gap-1 sm:gap-2">
                  <span className={clsx('text-sm sm:text-lg font-bold', liveTick ? 'text-white' : 'text-white/80')}>
                    {formatNumber(displayPrice)}
                  </span>
                  <span className={clsx(
                    'flex items-center gap-0.5 sm:gap-1 px-1 sm:px-1.5 py-0.5 rounded text-[10px] sm:text-xs font-semibold',
                    isLivePositive ? 'bg-[#238636]/20 text-[#3fb98d]' : 'bg-[#da3633]/20 text-[#f85149]'
                  )}>
                    {isLivePositive ? <TrendingUp size={10} /> : <TrendingDown size={10} />}
                    {isLivePositive ? '+' : ''}{typeof displayChange === 'number' && !isNaN(displayChange) ? displayChange.toFixed(2) : '0.00'}%
                  </span>
                </div>
              ) : null
            })()}
          </div>

          {/* Right: Timeframes + Tools */}
          <div className="flex items-center gap-1 sm:gap-2">
            {/* Timeframe Pills - Scrollable on mobile */}
            <div className="flex items-center bg-[#161b22] rounded-lg p-0.5 sm:p-1 border border-[#21262d] overflow-x-auto max-w-[200px] sm:max-w-none">
              {INTERVALS.map((interval) => (
                <button
                  key={interval.value}
                  onClick={() => handleIntervalChange(interval.value)}
                  className={clsx(
                    'px-1.5 sm:px-2.5 py-0.5 sm:py-1 text-[10px] sm:text-xs font-medium rounded-md transition-all whitespace-nowrap',
                    selectedInterval === interval.value
                      ? 'bg-[#238636] text-white shadow-sm'
                      : 'text-[#8b949e] hover:text-white hover:bg-[#21262d]'
                  )}
                >
                  {interval.label}
                </button>
              ))}
            </div>

            {/* Tool Buttons - Hidden on small mobile */}
            <div className="hidden xs:flex items-center gap-0.5 sm:gap-1 border-l border-[#21262d] pl-1 sm:pl-3">
              <button onClick={zoomOut} className="p-1 sm:p-1.5 hover:bg-[#21262d] rounded-md transition-colors" title="Zoom Out">
                <Minus size={12} className="sm:w-3.5 sm:h-3.5 text-[#8b949e]" />
              </button>
              <button onClick={zoomIn} className="p-1 sm:p-1.5 hover:bg-[#21262d] rounded-md transition-colors" title="Zoom In">
                <Plus size={12} className="sm:w-3.5 sm:h-3.5 text-[#8b949e]" />
              </button>
              <button onClick={fitToScreen} className="p-1 sm:p-1.5 hover:bg-[#21262d] rounded-md transition-colors bg-[#238636]/10" title="Fit to Screen (Best View)">
                <Focus size={12} className="sm:w-3.5 sm:h-3.5 text-[#3fb98d]" />
              </button>
              <button onClick={resetZoom} className="hidden sm:block p-1.5 hover:bg-[#21262d] rounded-md transition-colors" title="Show All Data">
                <Expand size={14} className="text-[#8b949e]" />
              </button>
              <button onClick={toggleGrid} className={clsx(
                'p-1.5 rounded-md transition-colors',
                showGrid ? 'bg-[#238636]/20 text-[#3fb98d]' : 'text-[#8b949e] hover:bg-[#21262d]'
              )} title="Grid">
                <Grid size={14} />
              </button>
              
              {/* Strategies Dropdown */}
              <div className="relative">
                <button 
                  onClick={() => setShowStrategies(!showStrategies)} 
                  className={clsx(
                    'p-1.5 rounded-md transition-colors flex items-center gap-1',
                    showStrategies ? 'bg-[#a371f7]/20 text-[#a371f7]' : 'text-[#8b949e] hover:bg-[#21262d]'
                  )} 
                  title="Strategies"
                >
                  <Target size={14} />
                  <ChevronDown size={10} className={clsx('transition-transform', showStrategies && 'rotate-180')} />
                </button>
                
                {showStrategies && (
                  <div className="absolute right-0 top-full mt-2 w-80 bg-[#161b22] border border-[#21262d] rounded-xl shadow-2xl z-50 overflow-hidden">
                    <div className="p-4 border-b border-[#21262d] bg-gradient-to-r from-[#a371f7]/10 to-transparent">
                      <h4 className="text-sm font-semibold text-white flex items-center gap-2">
                        <Target size={16} className="text-[#a371f7]" />
                        Trading Strategies
                      </h4>
                      <p className="text-xs text-[#8b949e] mt-1">Toggle signals on chart</p>
                    </div>
                    <div className="p-2 max-h-72 overflow-y-auto">
                      {Object.keys(strategies).length === 0 ? (
                        <p className="text-sm text-[#8b949e] text-center py-6">Loading...</p>
                      ) : (
                        Object.entries(strategies).map(([key, strategy]) => (
                          <button
                            key={key}
                            onClick={() => toggleStrategy(key, strategy.enabled)}
                            className="w-full p-3 rounded-lg hover:bg-[#21262d] transition-all flex items-center justify-between group"
                          >
                            <div className="text-left flex-1">
                              <div className="flex items-center gap-2">
                                <span className={clsx(
                                  'w-2 h-2 rounded-full transition-all',
                                  strategy.enabled ? 'bg-[#3fb98d] shadow-[0_0_8px_rgba(63,185,80,0.5)]' : 'bg-[#484f58]'
                                )} />
                                <span className="text-sm font-medium text-white">{strategy.name}</span>
                                <span className={clsx(
                                  'text-[10px] px-1.5 py-0.5 rounded font-semibold',
                                  strategy.type === 'BUY' ? 'bg-[#238636]/30 text-[#3fb98d]' : 'bg-[#da3633]/30 text-[#f85149]'
                                )}>
                                  {strategy.type}
                                </span>
                              </div>
                              <p className="text-xs text-[#8b949e] ml-4 mt-0.5">{strategy.description}</p>
                            </div>
                            <div className={clsx(
                              'w-9 h-5 rounded-full transition-all relative',
                              strategy.enabled ? 'bg-[#238636]' : 'bg-[#484f58]'
                            )}>
                              <div className={clsx(
                                'absolute top-0.5 w-4 h-4 rounded-full bg-white transition-all shadow-sm',
                                strategy.enabled ? 'left-4' : 'left-0.5'
                              )} />
                            </div>
                          </button>
                        ))
                      )}
                    </div>
                  </div>
                )}
              </div>
              
              <button onClick={fetchChartData} className="p-1.5 hover:bg-[#21262d] rounded-md transition-colors" title="Refresh">
                <RefreshCw size={14} className={clsx('text-[#8b949e]', loading && 'animate-spin')} />
              </button>
            </div>

            {/* Trade Button */}
            <button
              onClick={() => setOrderPanelOpen(true)}
              className="ml-2 px-3 py-1 bg-[#238636] text-white text-xs font-semibold rounded-lg hover:bg-[#2ea043] transition-all"
            >
              Trade
            </button>
          </div>
        </div>
        
        {/* Row 2: OHLC Data - Scrollable on mobile */}
        <div className="h-7 sm:h-8 flex items-center px-2 sm:px-4 bg-[#161b22]/50 border-t border-[#21262d]/50 overflow-x-auto">
          <div className="flex items-center gap-2 sm:gap-4 text-[10px] sm:text-xs font-mono whitespace-nowrap">
            <div className="flex items-center gap-0.5 sm:gap-1">
              <span className="text-[#8b949e]">O</span>
              <span className="text-white">{formatNumber(priceInfo.open)}</span>
            </div>
            <div className="flex items-center gap-0.5 sm:gap-1">
              <span className="text-[#8b949e]">H</span>
              <span className="text-[#3fb98d]">{formatNumber(priceInfo.high)}</span>
            </div>
            <div className="flex items-center gap-0.5 sm:gap-1">
              <span className="text-[#8b949e]">L</span>
              <span className="text-[#f85149]">{formatNumber(priceInfo.low)}</span>
            </div>
            <div className="flex items-center gap-0.5 sm:gap-1">
              <span className="text-[#8b949e]">C</span>
              <span className={isPositive ? 'text-[#3fb98d]' : 'text-[#f85149]'}>{formatNumber(priceInfo.close)}</span>
            </div>
            {priceInfo.rsi != null && !isNaN(priceInfo.rsi) && (
              <div className="flex items-center gap-0.5 sm:gap-1 border-l border-[#21262d] pl-2 sm:pl-4">
                <Activity size={10} className="text-[#a371f7]" />
                <span className="text-[#8b949e]">RSI</span>
                <span className={clsx(
                  'font-semibold',
                  priceInfo.rsi > 70 ? 'text-[#f85149]' : priceInfo.rsi < 30 ? 'text-[#3fb98d]' : 'text-[#a371f7]'
                )}>{formatNumber(priceInfo.rsi, 1)}</span>
              </div>
            )}
            {priceInfo.volume != null && typeof priceInfo.volume === 'number' && priceInfo.volume > 0 && (
              <div className="flex items-center gap-0.5 sm:gap-1 border-l border-[#21262d] pl-2 sm:pl-4">
                <span className="text-[#8b949e]">Vol</span>
                <span className="text-white">{(priceInfo.volume / 1000).toFixed(1)}K</span>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Chart Container */}
      <div className="flex-1 flex flex-col relative">
        {loading && (
          <div className="absolute inset-0 bg-[#0d1117]/90 flex items-center justify-center z-10 backdrop-blur-sm">
            <div className="flex flex-col items-center gap-3">
              <div className="w-10 h-10 border-2 border-[#238636] border-t-transparent rounded-full animate-spin"></div>
              <span className="text-sm text-[#8b949e]">Loading chart data...</span>
            </div>
          </div>
        )}
        
        {error && (
          <div className="absolute top-4 left-1/2 -translate-x-1/2 px-4 py-2 bg-[#da3633]/20 border border-[#f85149]/30 rounded-lg text-[#f85149] text-sm z-10 backdrop-blur-sm">
            {error}
          </div>
        )}

        {/* Compact Signal Tooltip - Auto-dismiss after 3 seconds */}
        {tooltip.visible && tooltip.content && (
          <div 
            className="absolute z-50 pointer-events-auto animate-in fade-in duration-100"
            style={{ 
              left: Math.max(8, Math.min(tooltip.x - 60, window.innerWidth - 140)), 
              top: Math.max(8, tooltip.y - 50),
            }}
          >
            <div className={clsx(
              'rounded-lg shadow-lg overflow-hidden text-[11px]',
              'backdrop-blur-sm border',
              tooltip.type === 'BUY' 
                ? 'bg-[#238636]/90 border-[#3fb98d]/40' 
                : 'bg-[#da3633]/90 border-[#f85149]/40'
            )}>
              <div className="px-2.5 py-1.5 flex items-center gap-1.5">
                <span className={clsx(
                  'w-4 h-4 rounded-full flex items-center justify-center text-white font-bold text-[10px]',
                  tooltip.type === 'BUY' ? 'bg-[#3fb98d]' : 'bg-[#f85149]'
                )}>
                  {tooltip.type === 'BUY' ? 'B' : 'S'}
                </span>
                <div className="text-white">
                  <span className="font-medium">{tooltip.strategy?.replace(/_/g, ' ')}</span>
                  {typeof tooltip.price === 'number' && tooltip.price > 0 && (
                    <span className="ml-1.5 font-bold">₹{tooltip.price.toFixed(2)}</span>
                  )}
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Chart Area - Click to dismiss tooltip */}
        <div 
          ref={chartContainerRef} 
          className="flex-1 w-full" 
          onClick={dismissTooltip}
          onTouchStart={dismissTooltip}
        />
      </div>
    </div>
  )
}

export default Chart
