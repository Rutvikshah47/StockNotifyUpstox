// Format currency
export function formatCurrency(value, decimals = 2) {
  if (value === null || value === undefined) return '-'
  const num = Number(value)
  if (isNaN(num)) return '-'
  
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(num)
}

// Format number with commas
export function formatNumber(value, decimals = 2) {
  if (value === null || value === undefined) return '-'
  const num = Number(value)
  if (isNaN(num)) return '-'
  
  return new Intl.NumberFormat('en-IN', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(num)
}

// Format percentage
export function formatPercent(value, decimals = 2) {
  if (value === null || value === undefined) return '-'
  const num = Number(value)
  if (isNaN(num)) return '-'
  
  const formatted = num.toFixed(decimals)
  const prefix = num > 0 ? '+' : ''
  return `${prefix}${formatted}%`
}

// Format quantity
export function formatQuantity(value) {
  if (value === null || value === undefined) return '-'
  const num = Number(value)
  if (isNaN(num)) return '-'
  
  return new Intl.NumberFormat('en-IN').format(Math.round(num))
}

// Format large numbers (K, L, Cr)
export function formatLargeNumber(value) {
  if (value === null || value === undefined) return '-'
  const num = Number(value)
  if (isNaN(num)) return '-'
  
  const absNum = Math.abs(num)
  
  if (absNum >= 10000000) {
    return (num / 10000000).toFixed(2) + ' Cr'
  } else if (absNum >= 100000) {
    return (num / 100000).toFixed(2) + ' L'
  } else if (absNum >= 1000) {
    return (num / 1000).toFixed(2) + ' K'
  }
  
  return formatNumber(num)
}

// Format date/time
export function formatDateTime(dateStr) {
  if (!dateStr) return '-'
  
  const date = new Date(dateStr)
  if (isNaN(date.getTime())) return '-'
  
  return new Intl.DateTimeFormat('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    hour12: true,
  }).format(date)
}

export function formatDate(dateStr) {
  if (!dateStr) return '-'
  
  const date = new Date(dateStr)
  if (isNaN(date.getTime())) return '-'
  
  return new Intl.DateTimeFormat('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  }).format(date)
}

export function formatTime(dateStr) {
  if (!dateStr) return '-'
  
  const date = new Date(dateStr)
  if (isNaN(date.getTime())) return '-'
  
  return new Intl.DateTimeFormat('en-IN', {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: true,
  }).format(date)
}

// Get price change class
export function getPriceClass(value) {
  if (value === null || value === undefined) return ''
  const num = Number(value)
  if (isNaN(num)) return ''
  
  if (num > 0) return 'price-up'
  if (num < 0) return 'price-down'
  return ''
}

// Truncate text
export function truncate(text, length = 20) {
  if (!text) return ''
  if (text.length <= length) return text
  return text.slice(0, length) + '...'
}

// Extract symbol name from instrument key
export function getSymbolName(instrumentKey) {
  if (!instrumentKey) return ''
  const parts = instrumentKey.split('|')
  return parts[parts.length - 1]
}

// Get exchange from instrument key
export function getExchange(instrumentKey) {
  if (!instrumentKey) return ''
  const parts = instrumentKey.split('|')
  if (parts.length < 2) return ''
  return parts[0].split('_')[0]
}
