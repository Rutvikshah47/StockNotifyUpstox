import React, { useEffect, useState } from 'react'
import { useAuthStore, useMarketStore, usePortfolioStore, useOrderStore, useWatchlistStore, useUIStore } from './store'
import api from './utils/api'
import Header from './components/Header'
import Sidebar from './components/Sidebar'
import Chart from './components/Chart'
import OrderPanel from './components/OrderPanel'
import Portfolio from './components/Portfolio'
import Orders from './components/Orders'
import Watchlist from './components/Watchlist'
import SignalsDashboard from './components/SignalsDashboard'
import LoginScreen from './components/LoginScreen'
import MobileNav from './components/MobileNav'
import socketService from './services/socket'

function App() {
  const { isAuthenticated, user, loading, setAuth, setLoading } = useAuthStore()
  const { activePanel, sidebarOpen } = useUIStore()
  const [error, setError] = useState(null)

  // Check auth status on mount
  useEffect(() => {
    checkAuth()
  }, [])

  // Initialize WebSocket when authenticated
  useEffect(() => {
    if (isAuthenticated) {
      console.log('🔌 Initializing WebSocket connection...')
      socketService.connect()
      
      // Request notification permission
      if ('Notification' in window && Notification.permission === 'default') {
        Notification.requestPermission()
      }
    }
    
    return () => {
      // Keep connection alive - don't disconnect on unmount
    }
  }, [isAuthenticated])

  const checkAuth = async () => {
    try {
      setLoading(true)
      const status = await api.getAuthStatus()
      setAuth(status.authenticated, status.user)
      
      if (status.authenticated) {
        // Load initial data
        loadInitialData()
      }
    } catch (err) {
      console.error('Auth check failed:', err)
      setError(err.message)
      setAuth(false, null)
    }
  }

  const loadInitialData = async () => {
    try {
      // Load watchlist, positions, holdings in parallel
      const [watchlist, positions, holdings, funds] = await Promise.allSettled([
        api.getWatchlist(),
        api.getPositions(),
        api.getHoldings(),
        api.getFunds()
      ])

      if (watchlist.status === 'fulfilled') {
        useWatchlistStore.getState().setItems(watchlist.value)
      }
      if (positions.status === 'fulfilled') {
        usePortfolioStore.getState().setPositions(positions.value)
      }
      if (holdings.status === 'fulfilled') {
        usePortfolioStore.getState().setHoldings(holdings.value)
      }
      if (funds.status === 'fulfilled') {
        usePortfolioStore.getState().setFunds(funds.value)
      }
    } catch (err) {
      console.error('Failed to load initial data:', err)
    }
  }

  if (loading) {
    return (
      <div className="h-screen flex items-center justify-center bg-trading-bg">
        <div className="text-center">
          <div className="w-12 h-12 border-4 border-trading-blue border-t-transparent rounded-full animate-spin mx-auto mb-4"></div>
          <p className="text-trading-muted">Loading...</p>
        </div>
      </div>
    )
  }

  if (!isAuthenticated) {
    return <LoginScreen onLogin={checkAuth} />
  }

  return (
    <div className="h-screen h-[100dvh] flex flex-col bg-trading-bg overflow-hidden">
      <Header user={user} />
      
      <div className="flex-1 flex overflow-hidden relative">
        {/* Sidebar - Hidden on mobile, shown as overlay when open */}
        <div className="hidden md:block">
          <Sidebar />
        </div>
        
        {/* Mobile sidebar overlay */}
        {sidebarOpen && (
          <div className="md:hidden fixed inset-0 z-40">
            <div 
              className="absolute inset-0 bg-black/60" 
              onClick={() => useUIStore.getState().toggleSidebar()}
            />
            <div className="absolute left-0 top-0 h-full">
              <Sidebar />
            </div>
          </div>
        )}
        
        <main className="flex-1 flex flex-col overflow-hidden min-w-0 pb-14 md:pb-0">
          {activePanel === 'chart' && <Chart />}
          {activePanel === 'orders' && <Orders />}
          {activePanel === 'positions' && <Portfolio type="positions" />}
          {activePanel === 'holdings' && <Portfolio type="holdings" />}
          {activePanel === 'watchlist' && <Watchlist />}
          {activePanel === 'signals' && <SignalsDashboard />}
        </main>
        
        <OrderPanel />
      </div>
      
      {/* Mobile Bottom Navigation */}
      <MobileNav />
    </div>
  )
}

export default App
