'use client'

import { useState, useEffect } from 'react'

const ROLES = ['employee', 'finance', 'engineering', 'marketing', 'hr', 'c_level']

/**
 * UserModal — create or edit a user.
 *
 * Props:
 *   mode          — 'create' | 'edit'
 *   user          — existing user object (edit mode only)
 *   onSave(data)  — called with form data when saved
 *   onClose()     — called when the modal is dismissed
 */
export default function UserModal({ mode, user, onSave, onClose }) {
  const isEdit = mode === 'edit'

  // Form state — pre-filled when editing
  const [form, setForm] = useState({
    username:   '',
    email:      '',
    password:   '',
    role:       'employee',
    department: 'General',
  })
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)

  // Pre-fill form when editing an existing user
  useEffect(() => {
    if (isEdit && user) {
      setForm({
        username:   user.username,
        email:      user.email,
        password:   '',           // password blank in edit — only set if user types one
        role:       user.role,
        department: user.department,
      })
    }
  }, [isEdit, user])

  function handleChange(e) {
    setForm({ ...form, [e.target.name]: e.target.value })
  }

  async function handleSubmit(e) {
    e.preventDefault()
    setError('')
    setSaving(true)

    // Build payload — omit password in edit mode if left blank
    const payload = {
      email:      form.email,
      role:       form.role,
      department: form.department,
    }
    if (!isEdit) {
      payload.username = form.username
      payload.password = form.password
    }
    if (isEdit && form.password) {
      payload.password = form.password
    }

    try {
      await onSave(payload)
      onClose()
    } catch (err) {
      setError(err.message)
    } finally {
      setSaving(false)
    }
  }

  return (
    /* Backdrop */
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50"
      onClick={(e) => { if (e.target === e.currentTarget) onClose() }}
    >
      {/* Modal box */}
      <div className="
        w-full max-w-md mx-4 p-6 rounded-2xl shadow-2xl
        bg-[var(--bg-surface)] border border-[var(--border)]
      ">
        <h2 className="text-lg font-bold text-[var(--text-primary)] mb-4">
          {isEdit ? `Edit User — ${user?.username}` : 'Create New User'}
        </h2>

        <form onSubmit={handleSubmit} className="flex flex-col gap-3">

          {/* Username — create only */}
          {!isEdit && (
            <label className="flex flex-col gap-1 text-sm">
              <span className="font-medium text-[var(--text-primary)]">Username *</span>
              <input
                name="username"
                value={form.username}
                onChange={handleChange}
                required minLength={3}
                className="input-field"
                placeholder="john_doe"
              />
            </label>
          )}

          {/* Email */}
          <label className="flex flex-col gap-1 text-sm">
            <span className="font-medium text-[var(--text-primary)]">Email *</span>
            <input
              type="email"
              name="email"
              value={form.email}
              onChange={handleChange}
              required
              className="input-field"
              placeholder="john@finsolve.com"
            />
          </label>

          {/* Password */}
          <label className="flex flex-col gap-1 text-sm">
            <span className="font-medium text-[var(--text-primary)]">
              Password {isEdit ? '(leave blank to keep current)' : '*'}
            </span>
            <input
              type="password"
              name="password"
              value={form.password}
              onChange={handleChange}
              required={!isEdit}
              minLength={6}
              className="input-field"
              placeholder={isEdit ? 'Leave blank to keep current' : 'min 6 characters'}
            />
          </label>

          {/* Role */}
          <label className="flex flex-col gap-1 text-sm">
            <span className="font-medium text-[var(--text-primary)]">Role *</span>
            <select name="role" value={form.role} onChange={handleChange} className="input-field">
              {ROLES.map((r) => (
                <option key={r} value={r}>{r}</option>
              ))}
            </select>
          </label>

          {/* Department */}
          <label className="flex flex-col gap-1 text-sm">
            <span className="font-medium text-[var(--text-primary)]">Department</span>
            <input
              name="department"
              value={form.department}
              onChange={handleChange}
              className="input-field"
              placeholder="e.g. Finance"
            />
          </label>

          {/* Error message */}
          {error && (
            <p className="text-sm text-red-600 dark:text-red-400">{error}</p>
          )}

          {/* Buttons */}
          <div className="flex justify-end gap-2 mt-2">
            <button type="button" onClick={onClose} className="btn-secondary">
              Cancel
            </button>
            <button type="submit" disabled={saving} className="btn-primary">
              {saving ? 'Saving…' : isEdit ? 'Save Changes' : 'Create User'}
            </button>
          </div>
        </form>
      </div>

      {/* Utility classes as inline styles since Tailwind won't pick up dynamic strings */}
      <style jsx>{`
        .input-field {
          border: 1px solid var(--border);
          background: var(--bg-page);
          color: var(--text-primary);
          padding: 0.5rem 0.75rem;
          border-radius: 0.5rem;
          font-size: 0.875rem;
          outline: none;
        }
        .input-field:focus { outline: 2px solid #6366f1; outline-offset: 1px; }
        .btn-primary {
          background: #6366f1; color: white;
          padding: 0.5rem 1.25rem; border-radius: 0.5rem;
          font-size: 0.875rem; font-weight: 600;
          transition: background 0.15s;
        }
        .btn-primary:hover:not(:disabled) { background: #4f46e5; }
        .btn-primary:disabled { opacity: 0.5; cursor: not-allowed; }
        .btn-secondary {
          background: var(--bg-page); color: var(--text-primary);
          border: 1px solid var(--border);
          padding: 0.5rem 1.25rem; border-radius: 0.5rem;
          font-size: 0.875rem; font-weight: 500;
        }
        .btn-secondary:hover { background: var(--bg-surface); }
      `}</style>
    </div>
  )
}
