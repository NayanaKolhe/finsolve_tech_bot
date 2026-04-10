'use client'

import { useState } from 'react'
import { useRouter } from 'next/navigation'
import Image from 'next/image'
import { loginUser } from '../../lib/api'
import { saveToken } from '../../lib/auth'
import ThemeToggle from '../../components/ThemeToggle'

// Map backend HTTP status / error text to a user-friendly message.
function friendlyError(err) {
  const msg = (err.message || '').toLowerCase()

  if (msg.includes('401') || msg.includes('incorrect') || msg.includes('invalid') || msg.includes('wrong')) {
    return 'Incorrect username or password. Please try again.'
  }
  if (msg.includes('user') && (msg.includes('not found') || msg.includes('does not exist'))) {
    return 'No account found with that username. Please check and try again.'
  }
  if (msg.includes('disabled') || msg.includes('inactive')) {
    return 'Your account has been deactivated. Please contact your admin.'
  }
  if (msg.includes('network') || msg.includes('fetch') || msg.includes('failed to fetch')) {
    return 'Cannot reach the server. Make sure the backend is running on port 8000.'
  }
  // fallback — show whatever the backend sent
  return err.message || 'Login failed. Please check your credentials and try again.'
}

export default function LoginPage() {
  const router = useRouter()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError]       = useState('')
  const [loading, setLoading]   = useState(false)

  // Track which field(s) to highlight red when there is an auth error
  const hasError = Boolean(error)

  async function handleSubmit(e) {
    e.preventDefault()
    setError('')

    // Basic client-side validation before hitting the server
    if (!username.trim()) {
      setError('Please enter your username.')
      return
    }
    if (!password) {
      setError('Please enter your password.')
      return
    }

    setLoading(true)
    try {
      const data = await loginUser(username.trim(), password)
      // data = { access_token, token_type, user }
      saveToken(data.access_token, data.user)
      router.push('/chat')
    } catch (err) {
      setError(friendlyError(err))
    } finally {
      setLoading(false)
    }
  }

  // Clear error when user starts typing again
  function handleUsernameChange(e) {
    setUsername(e.target.value)
    if (error) setError('')
  }
  function handlePasswordChange(e) {
    setPassword(e.target.value)
    if (error) setError('')
  }

  // CSS classes for input fields — red border on error
  const inputBase = `
    px-4 py-2.5 rounded-xl border
    bg-[var(--bg-page)] text-[var(--text-primary)]
    placeholder:text-[var(--text-muted)]
    focus:outline-none focus:ring-2
    text-sm transition-colors
  `
  const inputNormal = `${inputBase} border-[var(--border)] focus:ring-indigo-500`
  const inputError  = `${inputBase} border-red-400 dark:border-red-600 focus:ring-red-400`

  return (
    <div className="min-h-screen flex flex-col bg-[var(--bg-page)]">

      {/* Theme toggle — top right */}
      <div className="flex justify-end p-4">
        <ThemeToggle />
      </div>

      {/* Centred login card */}
      <div className="flex-1 flex items-center justify-center px-4">
        <div className="w-full max-w-sm">

          {/* Logo / title */}
          <div className="text-center mb-8">
            <div className="mb-3 flex justify-center">
              <Image
                src="/logo.png"
                alt="FinSolve Bot Logo"
                width={320}
                height={320}
                priority
                className="object-contain"
              />
            </div>
            <p className="text-sm text-[var(--text-muted)] mt-1">Sign in to access FinBot</p>
          </div>

          {/* Card */}
          <div className="bg-[var(--bg-surface)] border border-[var(--border)] rounded-2xl shadow-lg p-8">
            <form onSubmit={handleSubmit} className="flex flex-col gap-4">

              {/* ── Error banner — shown at top of form ── */}
              {error && (
                <div className="
                  flex items-start gap-2 px-4 py-3 rounded-xl
                  bg-red-50 border border-red-300 text-red-700
                  dark:bg-red-900/30 dark:border-red-700 dark:text-red-300
                  text-sm
                ">
                  <span className="text-base leading-none mt-0.5">❌</span>
                  <span>{error}</span>
                </div>
              )}

              {/* Username */}
              <label className="flex flex-col gap-1">
                <span className="text-sm font-medium text-[var(--text-primary)]">Username</span>
                <input
                  type="text"
                  value={username}
                  onChange={handleUsernameChange}
                  autoFocus
                  placeholder="Enter your username"
                  className={hasError ? inputError : inputNormal}
                />
              </label>

              {/* Password */}
              <label className="flex flex-col gap-1">
                <span className="text-sm font-medium text-[var(--text-primary)]">Password</span>
                <input
                  type="password"
                  value={password}
                  onChange={handlePasswordChange}
                  placeholder="Enter your password"
                  className={hasError ? inputError : inputNormal}
                />
              </label>

              <button
                type="submit"
                disabled={loading}
                className="
                  mt-1 py-2.5 rounded-xl text-sm font-semibold text-white
                  bg-indigo-600 hover:bg-indigo-700
                  disabled:opacity-50 disabled:cursor-not-allowed
                  transition-colors
                "
              >
                {loading ? 'Signing in…' : 'Sign In'}
              </button>
            </form>
          </div>

          {/* Hint */}
          <p className="text-xs text-center text-[var(--text-muted)] mt-5">
            Contact your admin for login credentials.
          </p>
        </div>
      </div>
    </div>
  )
}
