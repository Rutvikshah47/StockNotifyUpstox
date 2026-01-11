import { useEffect, useRef } from 'react'
import socketService from '../services/socket'
import { useMarketStore } from '../store'

/**
 * Hook to manage WebSocket connection and subscriptions
 */
export function useSocket() {
  const { streamStatus } = useMarketStore()
  
  useEffect(() => {
    // Connect on mount
    socketService.connect()
    
    // Request notification permission
    if ('Notification' in window && Notification.permission === 'default') {
      Notification.requestPermission()
    }
    
    // Cleanup on unmount
    return () => {
      // Don't disconnect - keep connection alive across component remounts
    }
  }, [])
  
  return {
    status: streamStatus,
    subscribe: socketService.subscribe.bind(socketService),
    unsubscribe: socketService.unsubscribe.bind(socketService),
    disconnect: socketService.disconnect.bind(socketService),
    getStatus: socketService.getStatus.bind(socketService),
  }
}

/**
 * Hook to subscribe to specific instruments
 */
export function useMarketData(instruments = []) {
  const prevInstruments = useRef([])
  
  useEffect(() => {
    if (!instruments.length) return
    
    // Subscribe to new instruments
    const newInstruments = instruments.filter(i => !prevInstruments.current.includes(i))
    if (newInstruments.length > 0) {
      socketService.subscribe(newInstruments)
    }
    
    // Unsubscribe from removed instruments
    const removedInstruments = prevInstruments.current.filter(i => !instruments.includes(i))
    if (removedInstruments.length > 0) {
      socketService.unsubscribe(removedInstruments)
    }
    
    prevInstruments.current = instruments
    
    return () => {
      // Don't unsubscribe on unmount - keep subscriptions active
    }
  }, [instruments.join(',')])
}

export default useSocket
