/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    screens: {
      'xs': '480px',
      'sm': '640px',
      'md': '768px',
      'lg': '1024px',
      'xl': '1280px',
      '2xl': '1536px',
    },
    extend: {
      colors: {
        'trading': {
          bg: '#0a0e17',
          card: '#131722',
          border: '#2a2e39',
          hover: '#363a45',
          text: '#d1d4dc',
          muted: '#787b86',
          green: '#26a69a',
          red: '#ef5350',
          blue: '#2962ff',
          yellow: '#f7931a',
        }
      },
      fontFamily: {
        mono: ['JetBrains Mono', 'SF Mono', 'Consolas', 'monospace'],
        sans: ['Inter', 'SF Pro Display', '-apple-system', 'sans-serif'],
      },
    },
  },
  plugins: [],
}
