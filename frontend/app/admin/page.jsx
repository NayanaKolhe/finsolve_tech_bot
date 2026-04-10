'use client'

import { useState, useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { getToken, getUser, isAdmin } from '../../lib/auth'
import Navbar from '../../components/Navbar'
import UsersTab from '../../components/admin/UsersTab'
import DocumentsTab from '../../components/admin/DocumentsTab'
import AnalysisTab from '../../components/admin/AnalysisTab'

const TABS = [
  { id: 'users',     label: '👤 Users' },
  { id: 'documents', label: '📄 Documents' },
  { id: 'analysis',  label: '📊 Analysis' },
]

export default function AdminPage() {
  const router = useRouter()
  const [user, setUser]         = useState(null)
  const [activeTab, setActiveTab] = useState('users')

  // On mount: check auth and admin role
  useEffect(() => {
    const token = getToken()
    if (!token) { router.replace('/login'); return }
    if (!isAdmin()) { router.replace('/chat'); return }
    setUser(getUser())
  }, [router])

  if (!user) return null  // waiting for auth check

  return (
    <div className="flex flex-col min-h-screen bg-[var(--bg-page)]">

      {/* ── Navbar ──────────────────────────────────────────────── */}
      <Navbar user={user} />

      {/* ── Page title ──────────────────────────────────────────── */}
      <div className="px-8 pt-6 pb-2">
        <h1 className="text-xl font-bold text-[var(--text-primary)]">Admin Panel</h1>
        <p className="text-sm text-[var(--text-muted)] mt-0.5">
          Manage users, documents, and view system analytics.
        </p>
      </div>

      {/* ── Tab bar ─────────────────────────────────────────────── */}
      <div className="px-8 pt-4">
        <div className="flex border-b border-[var(--border)] gap-0">
          {TABS.map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`
                px-5 py-2.5 text-sm font-medium border-b-2 transition-colors
                ${activeTab === tab.id
                  ? 'border-indigo-500 text-indigo-600 dark:text-indigo-400'
                  : 'border-transparent text-[var(--text-muted)] hover:text-[var(--text-primary)]'
                }
              `}
            >
              {tab.label}
            </button>
          ))}
        </div>
      </div>

      {/* ── Tab content ─────────────────────────────────────────── */}
      <div className="flex-1 px-8 py-6">
        <div className="max-w-6xl bg-[var(--bg-surface)] border border-[var(--border)] rounded-2xl p-6 shadow-sm">
          {activeTab === 'users'     && <UsersTab />}
          {activeTab === 'documents' && <DocumentsTab />}
          {activeTab === 'analysis'  && <AnalysisTab />}
        </div>
      </div>
    </div>
  )
}
