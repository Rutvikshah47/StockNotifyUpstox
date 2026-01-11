import React, { useState, useEffect } from 'react'
import { X, ArrowUp, ArrowDown, Calculator } from 'lucide-react'
import { useUIStore, useMarketStore, useOrderStore } from '../store'
import api from '../utils/api'
import { formatNumber, getSymbolName } from '../utils/format'
import clsx from 'clsx'

const PRODUCTS = [
  { value: 'I', label: 'Intraday' },
  { value: 'D', label: 'Delivery' },
]

const ORDER_TYPES = [
  { value: 'MARKET', label: 'Market' },
  { value: 'LIMIT', label: 'Limit' },
  { value: 'SL', label: 'Stop Loss' },
  { value: 'SL-M', label: 'SL-Market' },
]

const VALIDITY = [
  { value: 'DAY', label: 'Day' },
  { value: 'IOC', label: 'IOC' },
]

function OrderPanel() {
  const { orderPanelOpen, setOrderPanelOpen } = useUIStore()
  const { selectedInstrument, ltp } = useMarketStore()
  const { addOrder } = useOrderStore()

  const [side, setSide] = useState('BUY')
  const [quantity, setQuantity] = useState(1)
  const [price, setPrice] = useState('')
  const [triggerPrice, setTriggerPrice] = useState('')
  const [product, setProduct] = useState('I')
  const [orderType, setOrderType] = useState('MARKET')
  const [validity, setValidity] = useState('DAY')
  const [disclosedQty, setDisclosedQty] = useState(0)
  const [isAmo, setIsAmo] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [brokerage, setBrokerage] = useState(null)

  const currentPrice = ltp[selectedInstrument]?.ltp || 0

  useEffect(() => {
    if (currentPrice && !price && orderType === 'LIMIT') {
      setPrice(currentPrice.toString())
    }
  }, [currentPrice, orderType])

  useEffect(() => {
    if (orderType === 'MARKET') {
      setPrice('')
      setTriggerPrice('')
    }
  }, [orderType])

  const calculateBrokerage = async () => {
    if (!quantity || !currentPrice) return

    try {
      const result = await api.getBrokerage({
        instrument_key: selectedInstrument,
        quantity,
        product,
        transaction_type: side,
        price: price || currentPrice,
      })
      setBrokerage(result)
    } catch (err) {
      console.error('Failed to calculate brokerage:', err)
    }
  }

  const handlePlaceOrder = async () => {
    setLoading(true)
    setError(null)

    try {
      const orderData = {
        instrument_key: selectedInstrument,
        quantity: parseInt(quantity),
        side,
        order_type: orderType,
        price: orderType !== 'MARKET' ? parseFloat(price) : 0,
        trigger_price: ['SL', 'SL-M'].includes(orderType) ? parseFloat(triggerPrice) : 0,
        product,
        validity,
        disclosed_quantity: parseInt(disclosedQty) || 0,
        is_amo: isAmo,
      }

      const result = await api.placeOrder(orderData)
      
      if (result.success) {
        // Add to order store
        addOrder({
          order_id: result.order_id,
          ...orderData,
          status: 'pending',
          trading_symbol: getSymbolName(selectedInstrument),
        })

        // Close panel
        setOrderPanelOpen(false)
        
        // Reset form
        setQuantity(1)
        setPrice('')
        setTriggerPrice('')
      } else {
        setError(result.error || 'Failed to place order')
      }
    } catch (err) {
      setError(err.message || 'Failed to place order')
    } finally {
      setLoading(false)
    }
  }

  if (!orderPanelOpen) return null

  const estimatedValue = quantity * (parseFloat(price) || currentPrice)

  return (
    <>
      {/* Mobile Overlay */}
      <div 
        className="md:hidden fixed inset-0 bg-black/60 z-40"
        onClick={() => setOrderPanelOpen(false)}
      />
      
      {/* Order Panel */}
      <div className="fixed md:relative inset-x-0 bottom-0 md:inset-auto md:w-80 max-h-[85vh] md:max-h-none bg-trading-card border-t md:border-t-0 md:border-l border-trading-border flex flex-col z-50 rounded-t-2xl md:rounded-none">
        {/* Header */}
        <div className="h-12 border-b border-trading-border flex items-center justify-between px-4">
          {/* Mobile drag handle */}
          <div className="md:hidden absolute top-2 left-1/2 -translate-x-1/2 w-10 h-1 bg-trading-border rounded-full" />
          <span className="font-medium">Place Order</span>
          <button 
            onClick={() => setOrderPanelOpen(false)}
            className="p-1 hover:bg-trading-hover rounded transition-colors"
          >
            <X size={18} className="text-trading-muted" />
          </button>
        </div>

      {/* Content */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {/* Symbol */}
        <div>
          <label className="text-xs text-trading-muted uppercase">Symbol</label>
          <div className="mt-1 p-2 bg-trading-bg rounded-lg">
            <span className="font-medium">{getSymbolName(selectedInstrument)}</span>
            {currentPrice > 0 && (
              <span className="ml-2 text-sm text-trading-muted">₹{formatNumber(currentPrice)}</span>
            )}
          </div>
        </div>

        {/* Buy/Sell Toggle */}
        <div className="grid grid-cols-2 gap-2">
          <button
            onClick={() => setSide('BUY')}
            className={clsx(
              'py-3 rounded-lg font-medium flex items-center justify-center gap-2 transition-all',
              side === 'BUY'
                ? 'bg-trading-green text-white'
                : 'bg-trading-green/10 text-trading-green border border-trading-green/30'
            )}
          >
            <ArrowUp size={16} />
            BUY
          </button>
          <button
            onClick={() => setSide('SELL')}
            className={clsx(
              'py-3 rounded-lg font-medium flex items-center justify-center gap-2 transition-all',
              side === 'SELL'
                ? 'bg-trading-red text-white'
                : 'bg-trading-red/10 text-trading-red border border-trading-red/30'
            )}
          >
            <ArrowDown size={16} />
            SELL
          </button>
        </div>

        {/* Product */}
        <div>
          <label className="text-xs text-trading-muted uppercase">Product</label>
          <div className="mt-1 flex gap-2">
            {PRODUCTS.map((p) => (
              <button
                key={p.value}
                onClick={() => setProduct(p.value)}
                className={clsx(
                  'flex-1 py-2 rounded-lg text-sm font-medium transition-colors',
                  product === p.value
                    ? 'bg-trading-blue text-white'
                    : 'bg-trading-bg text-trading-muted hover:text-trading-text'
                )}
              >
                {p.label}
              </button>
            ))}
          </div>
        </div>

        {/* Order Type */}
        <div>
          <label className="text-xs text-trading-muted uppercase">Order Type</label>
          <div className="mt-1 grid grid-cols-2 gap-2">
            {ORDER_TYPES.map((o) => (
              <button
                key={o.value}
                onClick={() => setOrderType(o.value)}
                className={clsx(
                  'py-2 rounded-lg text-sm font-medium transition-colors',
                  orderType === o.value
                    ? 'bg-trading-blue text-white'
                    : 'bg-trading-bg text-trading-muted hover:text-trading-text'
                )}
              >
                {o.label}
              </button>
            ))}
          </div>
        </div>

        {/* Quantity */}
        <div>
          <label className="text-xs text-trading-muted uppercase">Quantity</label>
          <input
            type="number"
            value={quantity}
            onChange={(e) => setQuantity(e.target.value)}
            className="input w-full mt-1"
            min="1"
          />
        </div>

        {/* Price (for LIMIT orders) */}
        {orderType !== 'MARKET' && (
          <div>
            <label className="text-xs text-trading-muted uppercase">Price</label>
            <input
              type="number"
              value={price}
              onChange={(e) => setPrice(e.target.value)}
              className="input w-full mt-1"
              step="0.05"
              placeholder={currentPrice ? currentPrice.toFixed(2) : '0.00'}
            />
          </div>
        )}

        {/* Trigger Price (for SL orders) */}
        {['SL', 'SL-M'].includes(orderType) && (
          <div>
            <label className="text-xs text-trading-muted uppercase">Trigger Price</label>
            <input
              type="number"
              value={triggerPrice}
              onChange={(e) => setTriggerPrice(e.target.value)}
              className="input w-full mt-1"
              step="0.05"
            />
          </div>
        )}

        {/* Validity */}
        <div>
          <label className="text-xs text-trading-muted uppercase">Validity</label>
          <div className="mt-1 flex gap-2">
            {VALIDITY.map((v) => (
              <button
                key={v.value}
                onClick={() => setValidity(v.value)}
                className={clsx(
                  'flex-1 py-2 rounded-lg text-sm font-medium transition-colors',
                  validity === v.value
                    ? 'bg-trading-blue text-white'
                    : 'bg-trading-bg text-trading-muted hover:text-trading-text'
                )}
              >
                {v.label}
              </button>
            ))}
          </div>
        </div>

        {/* AMO */}
        <label className="flex items-center gap-2 cursor-pointer">
          <input
            type="checkbox"
            checked={isAmo}
            onChange={(e) => setIsAmo(e.target.checked)}
            className="w-4 h-4 rounded border-trading-border bg-trading-bg text-trading-blue focus:ring-trading-blue"
          />
          <span className="text-sm">After Market Order (AMO)</span>
        </label>

        {/* Calculate Brokerage */}
        <button
          onClick={calculateBrokerage}
          className="w-full btn-secondary flex items-center justify-center gap-2"
        >
          <Calculator size={16} />
          Calculate Charges
        </button>

        {/* Brokerage Info */}
        {brokerage && (
          <div className="p-3 bg-trading-bg rounded-lg text-sm space-y-2">
            <div className="flex justify-between">
              <span className="text-trading-muted">Brokerage</span>
              <span>₹{formatNumber(brokerage.total?.brokerage || 0)}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-trading-muted">Taxes</span>
              <span>₹{formatNumber(brokerage.total?.taxes || 0)}</span>
            </div>
            <div className="flex justify-between font-medium border-t border-trading-border pt-2">
              <span>Total Charges</span>
              <span>₹{formatNumber((brokerage.total?.brokerage || 0) + (brokerage.total?.taxes || 0))}</span>
            </div>
          </div>
        )}

        {/* Error */}
        {error && (
          <div className="p-3 bg-trading-red/10 border border-trading-red/30 rounded-lg text-trading-red text-sm">
            {error}
          </div>
        )}
      </div>

      {/* Footer */}
      <div className="p-4 border-t border-trading-border space-y-3">
        {/* Estimated Value */}
        <div className="flex justify-between text-sm">
          <span className="text-trading-muted">Estimated Value</span>
          <span className="font-mono font-medium">₹{formatNumber(estimatedValue)}</span>
        </div>

        {/* Place Order Button */}
        <button
          onClick={handlePlaceOrder}
          disabled={loading || !quantity}
          className={clsx(
            'w-full py-3 rounded-lg font-medium transition-all flex items-center justify-center gap-2',
            side === 'BUY'
              ? 'bg-trading-green hover:bg-green-600 text-white'
              : 'bg-trading-red hover:bg-red-600 text-white',
            'disabled:opacity-50 disabled:cursor-not-allowed'
          )}
        >
          {loading ? (
            <div className="w-5 h-5 border-2 border-white border-t-transparent rounded-full animate-spin"></div>
          ) : (
            <>
              {side === 'BUY' ? <ArrowUp size={18} /> : <ArrowDown size={18} />}
              {side} {quantity} @ {orderType === 'MARKET' ? 'Market' : `₹${price || currentPrice}`}
            </>
          )}
        </button>
      </div>
    </div>
    </>
  )
}

export default OrderPanel
