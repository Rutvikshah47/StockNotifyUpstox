import { io } from 'socket.io-client'
import { useMarketStore, useOrderStore, usePortfolioStore } from '../store'

class SocketService {
  constructor() {
    this.socket = null
    this.isConnected = false
    this.reconnectAttempts = 0
    this.maxReconnectAttempts = 5
    this.subscribedInstruments = new Set()
  }

  connect() {
    if (this.socket?.connected) {
      console.log('Socket already connected')
      return
    }

    const serverUrl = window.location.origin
    console.log('Connecting to WebSocket:', serverUrl)

    this.socket = io(serverUrl, {
      transports: ['websocket', 'polling'],
      reconnection: true,
      reconnectionAttempts: this.maxReconnectAttempts,
      reconnectionDelay: 1000,
      reconnectionDelayMax: 5000,
    })

    this.setupEventListeners()
  }

  setupEventListeners() {
    // Connection events
    this.socket.on('connect', () => {
      console.log('✅ WebSocket connected:', this.socket.id)
      this.isConnected = true
      this.reconnectAttempts = 0
      useMarketStore.getState().setStreamStatus('connected')
      
      // Resubscribe to instruments if any
      if (this.subscribedInstruments.size > 0) {
        this.subscribe(Array.from(this.subscribedInstruments))
      }
    })

    this.socket.on('disconnect', (reason) => {
      console.log('❌ WebSocket disconnected:', reason)
      this.isConnected = false
      useMarketStore.getState().setStreamStatus('disconnected')
    })

    this.socket.on('connect_error', (error) => {
      console.error('WebSocket connection error:', error)
      this.reconnectAttempts++
      useMarketStore.getState().setStreamStatus('error')
    })

    // Market data events
    this.socket.on('market_data', (data) => {
      // Update LTP in store
      useMarketStore.getState().updateLTP(data.instrument_key, {
        ltp: data.ltp,
        change: data.change,
        change_percent: data.change_percent,
        volume: data.volume,
        timestamp: data.timestamp,
      })
    })

    this.socket.on('stream_status', (data) => {
      console.log('Stream status:', data.status)
      useMarketStore.getState().setStreamStatus(data.status)
    })

    this.socket.on('stream_error', (data) => {
      console.error('Stream error:', data.error)
    })

    // Portfolio events
    this.socket.on('portfolio_update', (data) => {
      console.log('Portfolio update:', data)
      
      if (data.type === 'order') {
        // Update order in store
        const { orders } = useOrderStore.getState()
        const existingIndex = orders.findIndex(o => o.order_id === data.order_id)
        if (existingIndex >= 0) {
          useOrderStore.getState().updateOrder(data.order_id, data)
        } else {
          useOrderStore.getState().addOrder(data)
        }
        
        // Show notification for order updates
        if (data.status === 'complete') {
          this.showNotification(`Order ${data.transaction_type}: ${data.trading_symbol} @ ₹${data.average_price}`)
        }
      } else if (data.type === 'position') {
        // Refresh positions
        // Could trigger a position refresh here
      }
    })

    this.socket.on('portfolio_stream_status', (data) => {
      console.log('Portfolio stream status:', data.status)
    })

    // Custom events
    this.socket.on('connected', (data) => {
      console.log('Server acknowledged connection:', data)
    })

    this.socket.on('subscribed', (data) => {
      console.log('Subscribed to instruments:', data.instruments)
    })
  }

  subscribe(instruments, mode = 'full') {
    if (!this.socket?.connected) {
      console.warn('Socket not connected, queuing subscription')
      instruments.forEach(i => this.subscribedInstruments.add(i))
      return
    }

    console.log('Subscribing to:', instruments)
    this.socket.emit('subscribe', { instruments, mode })
    instruments.forEach(i => this.subscribedInstruments.add(i))
  }

  unsubscribe(instruments) {
    if (!this.socket?.connected) return

    console.log('Unsubscribing from:', instruments)
    this.socket.emit('unsubscribe', { instruments })
    instruments.forEach(i => this.subscribedInstruments.delete(i))
  }

  disconnect() {
    if (this.socket) {
      this.socket.disconnect()
      this.socket = null
      this.isConnected = false
      this.subscribedInstruments.clear()
    }
  }

  showNotification(message) {
    // Browser notification if permitted
    if ('Notification' in window && Notification.permission === 'granted') {
      new Notification('StockNotify', { body: message, icon: '/favicon.ico' })
    }
    
    // Store notification for UI
    const stored = localStorage.getItem('notifications')
    const notifications = stored ? JSON.parse(stored) : []
    notifications.unshift({
      type: 'ORDER',
      message,
      time: new Date().toLocaleTimeString(),
      read: false,
    })
    localStorage.setItem('notifications', JSON.stringify(notifications.slice(0, 50)))
  }

  getStatus() {
    return {
      connected: this.isConnected,
      socketId: this.socket?.id,
      subscribedInstruments: Array.from(this.subscribedInstruments),
    }
  }
}

// Singleton instance
const socketService = new SocketService()

export default socketService
