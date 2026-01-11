import React, { useState } from 'react'
import { ExternalLink, Shield, TrendingUp, Zap, Lock } from 'lucide-react'
import api from '../utils/api'

function LoginScreen({ onLogin }) {
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  const handleLogin = async () => {
    setLoading(true)
    setError(null)

    try {
      const result = await api.login()
      
      if (result.auth_url) {
        // Open auth URL in same window
        window.location.href = result.auth_url
      } else if (result.success) {
        onLogin()
      }
    } catch (err) {
      setError(err.message || 'Login failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-trading-bg flex">
      {/* Left Section - Branding */}
      <div className="hidden lg:flex lg:w-1/2 bg-gradient-to-br from-trading-blue/20 via-purple-900/20 to-trading-bg relative overflow-hidden">
        <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_top_right,_var(--tw-gradient-stops))] from-trading-blue/10 via-transparent to-transparent"></div>
        
        <div className="relative z-10 flex flex-col justify-center px-16">
          <div className="flex items-center gap-3 mb-8">
            <div className="w-12 h-12 bg-gradient-to-br from-emerald-500 to-teal-600 rounded-xl flex items-center justify-center shadow-lg">
              <span className="text-white font-bold text-2xl">S</span>
            </div>
            <div className="flex flex-col">
              <span className="text-3xl font-bold">StockNotify</span>
              <span className="text-sm text-trading-muted">Connect via Upstox</span>
            </div>
          </div>

          <h1 className="text-5xl font-bold leading-tight mb-6">
            Smart Trading<br />
            <span className="text-emerald-400">Alerts & Signals</span>
          </h1>

          <p className="text-xl text-trading-muted mb-12 max-w-md">
            Get notified on the best trading opportunities with real-time signals, 
            advanced charting, and intelligent strategy alerts.
          </p>

          <div className="space-y-4">
            {[
              { icon: TrendingUp, text: 'Real-time market data & charts' },
              { icon: Zap, text: 'Instant trading signal alerts' },
              { icon: Shield, text: 'Multiple strategy support' },
            ].map((feature, idx) => (
              <div key={idx} className="flex items-center gap-3 text-trading-muted">
                <div className="w-8 h-8 rounded-lg bg-emerald-500/10 flex items-center justify-center">
                  <feature.icon size={16} className="text-emerald-400" />
                </div>
                <span>{feature.text}</span>
              </div>
            ))}
          </div>
        </div>

        {/* Decorative Elements */}
        <div className="absolute bottom-0 right-0 w-96 h-96 bg-trading-blue/5 rounded-full blur-3xl"></div>
        <div className="absolute top-20 right-20 w-64 h-64 bg-purple-500/5 rounded-full blur-3xl"></div>
      </div>

      {/* Right Section - Login */}
      <div className="flex-1 flex items-center justify-center px-8">
        <div className="w-full max-w-md">
          <div className="text-center mb-8 lg:hidden">
            <div className="w-16 h-16 bg-gradient-to-br from-emerald-500 to-teal-600 rounded-2xl flex items-center justify-center mx-auto mb-4 shadow-lg">
              <span className="text-white font-bold text-3xl">S</span>
            </div>
            <h1 className="text-2xl font-bold">StockNotify</h1>
            <p className="text-sm text-trading-muted">Connect via Upstox</p>
          </div>

          <div className="card p-8">
            <h2 className="text-2xl font-bold mb-2">Welcome to StockNotify</h2>
            <p className="text-trading-muted mb-8">
              Connect your Upstox account to get started
            </p>

            {error && (
              <div className="mb-6 p-4 bg-trading-red/10 border border-trading-red/30 rounded-lg text-trading-red text-sm">
                {error}
              </div>
            )}

            <button
              onClick={handleLogin}
              disabled={loading}
              className="w-full bg-gradient-to-r from-emerald-500 to-teal-600 hover:from-emerald-600 hover:to-teal-700 text-white py-3 text-lg flex items-center justify-center gap-3 rounded-lg font-medium transition-all"
            >
              {loading ? (
                <>
                  <div className="w-5 h-5 border-2 border-white border-t-transparent rounded-full animate-spin"></div>
                  <span>Connecting...</span>
                </>
              ) : (
                <>
                  <Lock size={20} />
                  <span>Connect Upstox Account</span>
                  <ExternalLink size={16} className="ml-auto opacity-50" />
                </>
              )}
            </button>

            <p className="mt-6 text-center text-sm text-trading-muted">
              Secure OAuth authentication via Upstox
            </p>
          </div>

          <div className="mt-8 flex items-center justify-center gap-6 text-sm text-trading-muted">
            <a href="#" className="hover:text-trading-text transition-colors">Privacy Policy</a>
            <span>•</span>
            <a href="#" className="hover:text-trading-text transition-colors">Terms of Service</a>
          </div>
        </div>
      </div>
    </div>
  )
}

export default LoginScreen
