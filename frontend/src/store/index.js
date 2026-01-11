import { create } from 'zustand'

// Auth Store
export const useAuthStore = create((set) => ({
  isAuthenticated: false,
  user: null,
  loading: true,
  
  setAuth: (isAuthenticated, user) => set({ isAuthenticated, user, loading: false }),
  logout: () => set({ isAuthenticated: false, user: null }),
  setLoading: (loading) => set({ loading }),
}))

// Market Data Store
export const useMarketStore = create((set, get) => ({
  selectedInstrument: 'NSE_INDEX|Nifty 50',
  selectedInstrumentName: 'Nifty 50',
  selectedInterval: 'day',
  candles: [],
  rsi: [],
  signals: [],
  volume: [],
  ltp: {},
  streamStatus: 'disconnected',
  
  setSelectedInstrument: (instrument, displayName = null) => set({ 
    selectedInstrument: instrument,
    selectedInstrumentName: displayName || instrument?.split('|').pop() || instrument
  }),
  setSelectedInterval: (interval) => set({ selectedInterval: interval }),
  setCandles: (candles) => set({ candles }),
  setChartData: (data) => set({ 
    candles: data.candles || [], 
    volume: data.volume || [],
    rsi: data.rsi || [],
    signals: data.signals || [] 
  }),
  updateLTP: (instrumentKey, data) => set((state) => ({
    ltp: { ...state.ltp, [instrumentKey]: data }
  })),
  setStreamStatus: (status) => set({ streamStatus: status }),
}))

// Portfolio Store
export const usePortfolioStore = create((set) => ({
  holdings: [],
  positions: [],
  funds: {},
  
  setHoldings: (holdings) => set({ holdings }),
  setPositions: (positions) => set({ positions }),
  setFunds: (funds) => set({ funds }),
}))

// Order Store
export const useOrderStore = create((set) => ({
  orders: [],
  trades: [],
  gttOrders: [],
  
  setOrders: (orders) => set({ orders }),
  setTrades: (trades) => set({ trades }),
  setGttOrders: (gttOrders) => set({ gttOrders }),
  addOrder: (order) => set((state) => ({ orders: [order, ...state.orders] })),
  updateOrder: (orderId, updates) => set((state) => ({
    orders: state.orders.map(o => o.order_id === orderId ? { ...o, ...updates } : o)
  })),
}))

// Watchlist Store
export const useWatchlistStore = create((set) => ({
  items: [],
  
  setItems: (items) => set({ items }),
  addItem: (item) => set((state) => ({ items: [item, ...state.items] })),
  removeItem: (instrumentKey) => set((state) => ({
    items: state.items.filter(i => i.instrument_key !== instrumentKey)
  })),
  updateItem: (instrumentKey, data) => set((state) => ({
    items: state.items.map(i => i.instrument_key === instrumentKey ? { ...i, ...data } : i)
  })),
}))

// UI Store
// Default sidebar closed on mobile (screen width < 768px)
const isMobile = typeof window !== 'undefined' && window.innerWidth < 768

export const useUIStore = create((set) => ({
  activePanel: 'chart', // 'chart', 'orders', 'positions', 'holdings', 'options', 'pnl'
  sidebarOpen: !isMobile, // Closed on mobile, open on desktop
  orderPanelOpen: false,
  
  setActivePanel: (panel) => set({ activePanel: panel }),
  toggleSidebar: () => set((state) => ({ sidebarOpen: !state.sidebarOpen })),
  setSidebarOpen: (open) => set({ sidebarOpen: open }),
  setOrderPanelOpen: (open) => set({ orderPanelOpen: open }),
}))
