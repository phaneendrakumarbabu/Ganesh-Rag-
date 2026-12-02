/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        bg: 'var(--color-bg)',
        surface: 'var(--color-surface)',
        raised: 'var(--color-raised)',
        overlay: 'var(--color-overlay)',
        border: 'var(--color-border)',
        'border-strong': 'var(--color-border-strong)',
        'text-main': 'var(--color-text)',
        'text-muted': 'var(--color-text-2)',
        'text-faint': 'var(--color-text-3)',
        'accent-code': 'var(--color-accent-code)',
        'accent-paper': 'var(--color-accent-paper)',
        success: 'var(--color-success)',
        warn: 'var(--color-warn)',
        danger: 'var(--color-danger)',
        dense: 'var(--color-dense)',
        bm25: 'var(--color-bm25)',
        rerank: 'var(--color-rerank)',
      },
      fontFamily: {
        sans: ['Inter Variable', 'sans-serif'],
        mono: ['JetBrains Mono Variable', 'monospace'],
        serif: ['Source Serif 4 Variable', 'serif'],
      },
    },
  },
  plugins: [],
}
