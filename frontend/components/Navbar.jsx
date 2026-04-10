'use client'

import { useRouter } from 'next/navigation'
import Image from 'next/image'
import { clearAuth } from '../lib/auth'
import ThemeToggle from './ThemeToggle'

// Colour for each role badge
const ROLE_COLOURS = {
  c_level:     'bg-purple-100 text-purple-800 dark:bg-purple-900 dark:text-purple-200',
  finance:     'bg-green-100  text-green-800  dark:bg-green-900  dark:text-green-200',
  engineering: 'bg-blue-100   text-blue-800   dark:bg-blue-900   dark:text-blue-200',
  marketing:   'bg-orange-100 text-orange-800 dark:bg-orange-900 dark:text-orange-200',
  hr:          'bg-pink-100   text-pink-800   dark:bg-pink-900   dark:text-pink-200',
  employee:    'bg-slate-100  text-slate-700  dark:bg-slate-700  dark:text-slate-200',
}

/**
 * Navbar — top bar shown on every authenticated page.
 *
 * Props:
 *   user  — the logged-in user object { username, role, accessible_collections }
 */
export default function Navbar({ user }) {
  const router = useRouter()

  function handleLogout() {
    clearAuth()
    router.push('/login')
  }

  const roleColour = ROLE_COLOURS[user?.role] || ROLE_COLOURS.employee

  return (
    <header
      className="
        flex items-center justify-between
        px-5 py-3
        border-b border-[var(--border)]
        bg-[var(--bg-surface)]
        shadow-sm
      "
    >
      {/* ── Left: Logo ──────────────────────────────────── */}
      <div className="flex items-center gap-3">
        {/* Bot mascot icon */}
        <Image
          src="/mascot.png"
          alt="FinBot Mascot"
          width={86}
          height={86}
          className="object-contain"
        />
        <span className="font-bold text-lg tracking-tight text-[var(--text-primary)]">
          FinSolve Technologies BOT
        </span>
      </div>

      {/* ── Right: role badge + theme + logout ──────────── */}
      <div className="flex items-center gap-3">

        {/* Role + accessible collections */}
        {user && (
          <div className="hidden sm:flex flex-col items-end text-xs">
            <span className={`px-2 py-0.5 rounded-full font-semibold ${roleColour}`}>
              {user.role}
            </span>
            <span className="text-[var(--text-muted)] mt-0.5">
              {user.accessible_collections?.join(', ')}
            </span>
          </div>
        )}

        {/* Admin link — only visible for c_level */}
        {user?.role === 'c_level' && (
          <button
            onClick={() => router.push('/admin')}
            className="
              text-sm px-3 py-1.5 rounded-lg font-medium
              bg-indigo-50 text-indigo-700 hover:bg-indigo-100
              dark:bg-indigo-900 dark:text-indigo-200 dark:hover:bg-indigo-800
              transition-colors
            "
          >
            Admin Panel
          </button>
        )}

        {/* Chat link — always visible */}
        <button
          onClick={() => router.push('/chat')}
          className="
            text-sm px-3 py-1.5 rounded-lg font-medium
            bg-slate-100 text-slate-700 hover:bg-slate-200
            dark:bg-slate-700 dark:text-slate-200 dark:hover:bg-slate-600
            transition-colors
          "
        >
          Chat
        </button>

        <ThemeToggle />

        <button
          onClick={handleLogout}
          className="
            text-sm px-3 py-1.5 rounded-lg font-medium
            bg-red-50 text-red-700 hover:bg-red-100
            dark:bg-red-900 dark:text-red-200 dark:hover:bg-red-800
            transition-colors
          "
        >
          Logout
        </button>
      </div>
    </header>
  )
}
