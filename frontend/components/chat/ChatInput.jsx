'use client'

import { useState } from 'react'

/**
 * ChatInput — the question input bar at the bottom of the chat page.
 *
 * Props:
 *   onSend(question)  — called with the question string when user submits
 *   disabled          — true while waiting for a response
 */
export default function ChatInput({ onSend, disabled }) {
  const [value, setValue] = useState('')

  function handleSend() {
    const trimmed = value.trim()
    if (!trimmed || disabled) return
    onSend(trimmed)
    setValue('')
  }

  // Enter = send, Shift+Enter = newline
  function handleKeyDown(e) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }

  return (
    <div className="
      flex items-end gap-3
      px-5 py-4
      border-t border-[var(--border)]
      bg-[var(--bg-surface)]
    ">
      <textarea
        value={value}
        onChange={(e) => setValue(e.target.value)}
        onKeyDown={handleKeyDown}
        disabled={disabled}
        placeholder="Ask a question about FinSolve policies, financials, engineering docs…"
        rows={1}
        className="
          flex-1 resize-none rounded-xl px-4 py-2.5 text-sm
          border border-[var(--border)]
          bg-[var(--bg-page)] text-[var(--text-primary)]
          placeholder:text-[var(--text-muted)]
          focus:outline-none focus:ring-2 focus:ring-indigo-500
          disabled:opacity-50
          max-h-32 overflow-y-auto
        "
        style={{ lineHeight: '1.5' }}
      />

      <button
        onClick={handleSend}
        disabled={disabled || !value.trim()}
        className="
          flex items-center gap-1.5
          px-4 py-2.5 rounded-xl text-sm font-semibold
          bg-indigo-600 hover:bg-indigo-700 text-white
          disabled:opacity-40 disabled:cursor-not-allowed
          transition-colors shrink-0
        "
      >
        {disabled ? (
          <span className="animate-spin">⏳</span>
        ) : (
          <span>Send ↑</span>
        )}
      </button>
    </div>
  )
}
