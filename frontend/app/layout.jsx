'use client'

import './globals.css'
import { useEffect } from 'react'

export default function RootLayout({ children }) {
  // On first render, apply the saved theme to <html> so dark mode persists
  // across page refreshes without a flash of wrong theme.
  useEffect(() => {
    const saved = localStorage.getItem('theme')
    if (saved === 'dark') {
      document.documentElement.classList.add('dark')
    } else {
      document.documentElement.classList.remove('dark')
    }
  }, [])

  return (
    <html lang="en">
      <head>
        <title>FinSolve Tech BOT</title>
        <meta name="description" content="FinBot — Internal AI Q&A Assistant" />
      </head>
      <body>{children}</body>
    </html>
  )
}
