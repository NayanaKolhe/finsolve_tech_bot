'use client'

import { useEffect, useRef } from 'react'
import Image from 'next/image'
import GuardrailBanner from './GuardrailBanner'
import SourceCard from './SourceCard'

// Role-specific welcome messages shown when no questions have been asked yet.
// Each role maps to: { hint: short suggestion text, topics: list of example topics }
const ROLE_HINTS = {
  employee: {
    hint: 'Ask a question about FinSolve general policies or which role can access which types of documents',
    topics: ['Company policies', 'Role-based document access', 'General FAQs'],
  },
  finance: {
    hint: 'Ask about budgets, revenue reports, financial projections, or expense policies',
    topics: ['Budget reports', 'Revenue forecasts', 'Expense guidelines', 'General policies'],
  },
  engineering: {
    hint: 'Ask about architecture docs, technical specs, deployment guides, or coding standards',
    topics: ['System architecture', 'API documentation', 'Deployment runbooks', 'General policies'],
  },
  marketing: {
    hint: 'Ask about brand guidelines, campaign reports, market research, or product positioning',
    topics: ['Brand guidelines', 'Campaign metrics', 'Market analysis', 'General policies'],
  },
  hr: {
    hint: 'Ask about employee records, leave policies, onboarding procedures, or HR guidelines',
    topics: ['Leave policies', 'Onboarding docs', 'Employee handbook', 'General policies'],
  },
  c_level: {
    hint: 'Ask about any department — financials, engineering, HR, marketing, or company-wide policies',
    topics: ['Executive summaries', 'Cross-department reports', 'Strategic documents', 'All collections'],
  },
}

/**
 * RightPanel — displays all Q&A messages for the current session.
 *
 * Props:
 *   messages   — array of { id, question, response, loading }
 *   activeId   — id of the message to scroll into view
 *   user       — logged-in user object { username, role, ... } from localStorage
 */
export default function RightPanel({ messages, activeId, user }) {
  const bottomRef = useRef(null)
  const msgRefs   = useRef({})   // { [id]: DOM element }

  // Scroll to the active message when it changes (clicked from LeftPanel)
  useEffect(() => {
    if (activeId && msgRefs.current[activeId]) {
      msgRefs.current[activeId].scrollIntoView({ behavior: 'smooth', block: 'start' })
    }
  }, [activeId])

  // Auto-scroll to bottom when a new message is added
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages.length])

  return (
    <main className="flex-1 overflow-y-auto px-6 py-4 space-y-6">

      {/* Empty state — shows a role-specific welcome hint */}
      {messages.length === 0 && (
        <div className="flex flex-col items-center justify-center h-full text-center gap-4 py-20">
          <Image
            src="/mascot.png"
            alt="FinBot Mascot"
            width={96}
            height={96}
            className="object-contain"
          />
          <h3 className="text-xl font-semibold text-[var(--text-primary)]">
            Welcome, {user?.username || 'there'}!
          </h3>

          {/* Role-aware hint — falls back to a generic message for unknown roles */}
          <p className="text-[var(--text-muted)] max-w-sm">
            {ROLE_HINTS[user?.role]?.hint ||
              'Type a question about company policies, financials, engineering docs, or HR records — based on your role.'}
          </p>

          {/* Example topic chips for the logged-in role */}
          {ROLE_HINTS[user?.role] && (
            <div className="flex flex-wrap justify-center gap-2 mt-2">
              {ROLE_HINTS[user.role].topics.map((topic) => (
                <span
                  key={topic}
                  className="
                    px-3 py-1 rounded-full text-xs font-medium
                    bg-[var(--bg-surface)] border border-[var(--border)]
                    text-[var(--text-muted)]
                  "
                >
                  {topic}
                </span>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Messages */}
      {messages.map((msg) => (
        <div
          key={msg.id}
          ref={(el) => { msgRefs.current[msg.id] = el }}
          className="flex flex-col gap-3"
        >
          {/* ── User question bubble ─────────────────────────── */}
          <div className="flex justify-end">
            <div className="
              max-w-2xl px-4 py-2.5 rounded-2xl rounded-tr-sm text-sm
              bg-indigo-600 text-white
            ">
              {msg.question}
            </div>
          </div>

          {/* ── Bot answer area ──────────────────────────────── */}
          <div className="flex justify-start">
            <div className="max-w-3xl w-full">

              {/* Loading spinner */}
              {msg.loading ? (
                <div className="flex items-center gap-2 px-4 py-3 rounded-2xl bg-[var(--bg-surface)] border border-[var(--border)] text-[var(--text-muted)] text-sm">
                  <span className="animate-spin">⏳</span> FinBot is thinking…
                </div>
              ) : (
                <div className="
                  px-4 py-3 rounded-2xl rounded-tl-sm
                  bg-[var(--bg-surface)] border border-[var(--border)]
                ">
                  {/* Guardrail warning banner (if triggered) */}
                  {msg.response?.guardrail_triggered && (
                    <GuardrailBanner message={msg.response.guardrail_message} />
                  )}

                  {/* Answer text */}
                  <p className="text-sm text-[var(--text-primary)] leading-relaxed whitespace-pre-wrap">
                    {msg.response?.answer}
                  </p>

                  {/* Source citations */}
                  {msg.response?.sources?.length > 0 && (
                    <div className="flex flex-wrap gap-1.5 mt-3">
                      {msg.response.sources.map((src, i) => (
                        <SourceCard key={i} source={src} />
                      ))}
                    </div>
                  )}

                  {/* Metadata row: route · collections · role */}
                  {msg.response && (
                    <div className="mt-3 pt-3 border-t border-[var(--border)] flex flex-wrap gap-x-4 gap-y-1 text-xs text-[var(--text-muted)]">
                      <span>🔀 Route: <span className="font-medium">{msg.response.route}</span></span>
                      <span>📂 Collections: <span className="font-medium">{msg.response.collections_searched?.join(', ') || '—'}</span></span>
                      <span>👤 Role: <span className="font-medium">{msg.response.user_role}</span></span>
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        </div>
      ))}

      {/* Invisible anchor to scroll to bottom */}
      <div ref={bottomRef} />
    </main>
  )
}
