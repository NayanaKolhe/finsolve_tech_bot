'use client'

import { useEffect, useState } from 'react'

/**
 * ThemeToggle — a button that switches between light and dark mode.
 * It toggles the "dark" class on <html> and saves the preference to localStorage.
 */
export default function ThemeToggle() {
  // Track whether dark mode is currently active
  const [isDark, setIsDark] = useState(false)

  // On first load, read the saved theme from localStorage
  useEffect(() => {
    setIsDark(document.documentElement.classList.contains('dark'))
  }, [])

  function toggle() {
    const html = document.documentElement
    if (isDark) {
      html.classList.remove('dark')
      localStorage.setItem('theme', 'light')
      setIsDark(false)
    } else {
      html.classList.add('dark')
      localStorage.setItem('theme', 'dark')
      setIsDark(true)
    }
  }

  return (
    <button
      onClick={toggle}
      title={isDark ? 'Switch to light mode' : 'Switch to dark mode'}
      className="
        flex items-center gap-1 px-3 py-1.5 rounded-lg text-sm font-medium
        bg-slate-100 hover:bg-slate-200 text-slate-700
        dark:bg-slate-700 dark:hover:bg-slate-600 dark:text-slate-200
        transition-colors
      "
    >
      {/* Sun icon for light mode, moon for dark */}
      {isDark ? '☀️ Light' : '🌙 Dark'}
    </button>
  )
}
