const API_BASE = '/api'

class ApiClient {
  async request(endpoint, options = {}) {
    const url = `${API_BASE}${endpoint}`
    const config = {
      headers: {
        'Content-Type': 'application/json',
        ...options.headers,
      },
      ...options,
    }

    if (config.body && typeof config.body === 'object') {
      config.body = JSON.stringify(config.body)
    }

    try {
      const response = await fetch(url, config)
      
      // Handle non-JSON responses
      const contentType = response.headers.get('content-type')
      let data
      if (contentType && contentType.includes('application/json')) {
        data = await response.json()
      } else {
        const text = await response.text()
        data = { error: text || `HTTP ${response.status}` }
      }
      
      if (!response.ok) {
        throw new Error(data.error || `HTTP ${response.status}`)
      }
      
      return data
    } catch (error) {
      // Network errors (server down, CORS, etc.)
      if (error.name === 'TypeError' && error.message === 'Failed to fetch') {
        console.error(`API Error [${endpoint}]: Server unreachable or CORS error`)
        throw new Error('Server is not responding. Please check if the server is running.')
      }
      console.error(`API Error [${endpoint}]:`, error)
      throw error
    }
  }

  // Auth
  async getAuthStatus() {
    return this.request('/auth/status')
  }

  async login() {
    return this.request('/auth/login')
  }

  async logout() {
    return this.request('/auth/logout')
  }

  // User
  async getProfile() {
    return this.request('/user/profile')
  }

  async getFunds(segment) {
    const params = segment ? `?segment=${segment}` : ''
    return this.request(`/user/funds${params}`)
  }

  // Portfolio
  async getHoldings() {
    return this.request('/portfolio/holdings')
  }

  async getPositions() {
    return this.request('/portfolio/positions')
  }

  async convertPosition(data) {
    return this.request('/portfolio/convert', { method: 'POST', body: data })
  }

  // Orders
  async getOrders() {
    return this.request('/orders')
  }

  async placeOrder(data) {
    return this.request('/orders', { method: 'POST', body: data })
  }

  async modifyOrder(orderId, data) {
    return this.request(`/orders/${orderId}`, { method: 'PUT', body: data })
  }

  async cancelOrder(orderId) {
    return this.request(`/orders/${orderId}`, { method: 'DELETE' })
  }

  async getOrderHistory(orderId) {
    return this.request(`/orders/${orderId}/history`)
  }

  async exitAllPositions(segment) {
    return this.request('/orders/exit-all', { method: 'POST', body: { segment } })
  }

  async getTrades() {
    return this.request('/trades')
  }

  // GTT Orders
  async getGttOrders() {
    return this.request('/gtt')
  }

  async placeGttOrder(data) {
    return this.request('/gtt', { method: 'POST', body: data })
  }

  async cancelGttOrder(gttOrderId) {
    return this.request(`/gtt/${gttOrderId}`, { method: 'DELETE' })
  }

  // Market Data
  async getQuotes(symbols) {
    return this.request(`/market/quotes?symbols=${symbols.join(',')}`)
  }

  async getLTP(symbols) {
    return this.request(`/market/ltp?symbols=${symbols.join(',')}`)
  }

  async getOHLC(symbols, interval = '1d') {
    return this.request(`/market/ohlc?symbols=${symbols.join(',')}&interval=${interval}`)
  }

  async getCandles(instrumentKey, interval, toDate, fromDate, limit) {
    const params = new URLSearchParams({ interval })
    if (toDate) params.append('to_date', toDate)
    if (fromDate) params.append('from_date', fromDate)
    if (limit) params.append('limit', limit)
    return this.request(`/market/candles/${instrumentKey}?${params}`)
  }

  async getIntradayCandles(instrumentKey, interval = '1minute') {
    return this.request(`/market/intraday/${instrumentKey}?interval=${interval}`)
  }

  // Options
  async getOptionChain(instrumentKey, expiry) {
    return this.request(`/options/chain/${instrumentKey}?expiry=${expiry}`)
  }

  async getOptionContracts(instrumentKey, expiry) {
    const params = expiry ? `?expiry=${expiry}` : ''
    return this.request(`/options/contracts/${instrumentKey}${params}`)
  }

  // Market Info
  async getMarketStatus(exchange = 'NSE') {
    return this.request(`/market/status?exchange=${exchange}`)
  }

  async getHolidays(date) {
    const params = date ? `?date=${date}` : ''
    return this.request(`/market/holidays${params}`)
  }

  async getTimings(date) {
    return this.request(`/market/timings?date=${date}`)
  }

  // Charges
  async getBrokerage(params) {
    const query = new URLSearchParams(params)
    return this.request(`/charges/brokerage?${query}`)
  }

  // P&L
  async getPnlSummary(segment, fy, fromDate, toDate) {
    const params = new URLSearchParams({ segment, fy })
    if (fromDate) params.append('from_date', fromDate)
    if (toDate) params.append('to_date', toDate)
    return this.request(`/pnl/summary?${params}`)
  }

  async getPnlDetails(segment, fy, page = 1, pageSize = 100) {
    const params = new URLSearchParams({ segment, fy, page, page_size: pageSize })
    return this.request(`/pnl/details?${params}`)
  }

  // Watchlist
  async getWatchlist() {
    return this.request('/watchlist')
  }

  async addToWatchlist(data) {
    return this.request('/watchlist', { method: 'POST', body: data })
  }

  async removeFromWatchlist(instrumentKey) {
    return this.request(`/watchlist/${instrumentKey}`, { method: 'DELETE' })
  }

  // Watchlist Settings
  async getWatchlistSettings() {
    return this.request('/watchlist/settings')
  }

  async getWatchlistItemSettings(instrumentKey) {
    return this.request(`/watchlist/settings/${instrumentKey}`)
  }

  async updateWatchlistItemSettings(instrumentKey, settings) {
    return this.request(`/watchlist/settings/${instrumentKey}`, { method: 'PUT', body: settings })
  }

  // Signals
  async getRecentSignals() {
    return this.request('/signals/recent')
  }

  async clearSignals() {
    return this.request('/signals/clear', { method: 'POST' })
  }

  // Scanner
  async getScannerStatus() {
    return this.request('/scanner/status')
  }

  async startScanner() {
    return this.request('/scanner/start', { method: 'POST' })
  }

  async stopScanner() {
    return this.request('/scanner/stop', { method: 'POST' })
  }

  // Search
  async search(query, segment) {
    const params = new URLSearchParams({ q: query })
    if (segment) params.append('segment', segment)
    return this.request(`/search?${params}`)
  }
  
  // Strategies
  async getStrategies() {
    return this.request('/strategies')
  }
  
  async updateStrategy(strategy, enabled) {
    return this.request('/strategies', { method: 'POST', body: { strategy, enabled } })
  }

  // Streaming
  async startStream(instruments, mode = 'full') {
    return this.request('/stream/start', { method: 'POST', body: { instruments, mode } })
  }

  async stopStream() {
    return this.request('/stream/stop', { method: 'POST' })
  }

  async subscribeStream(instruments, mode = 'full') {
    return this.request('/stream/subscribe', { method: 'POST', body: { instruments, mode } })
  }

  async unsubscribeStream(instruments) {
    return this.request('/stream/unsubscribe', { method: 'POST', body: { instruments } })
  }
}

export const api = new ApiClient()
export default api
