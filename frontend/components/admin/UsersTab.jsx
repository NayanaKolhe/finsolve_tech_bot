'use client'

import { useState, useEffect } from 'react'
import { getUsers, createUser, updateUser, deleteUser } from '../../lib/api'
import { getToken } from '../../lib/auth'
import UserModal from './UserModal'

const ROLE_COLOURS = {
  c_level:     'bg-purple-100 text-purple-800 dark:bg-purple-900 dark:text-purple-200',
  finance:     'bg-green-100  text-green-800  dark:bg-green-900  dark:text-green-200',
  engineering: 'bg-blue-100   text-blue-800   dark:bg-blue-900   dark:text-blue-200',
  marketing:   'bg-orange-100 text-orange-800 dark:bg-orange-900 dark:text-orange-200',
  hr:          'bg-pink-100   text-pink-800   dark:bg-pink-900   dark:text-pink-200',
  employee:    'bg-slate-100  text-slate-700  dark:bg-slate-700  dark:text-slate-200',
}

export default function UsersTab() {
  const [users, setUsers]     = useState([])
  const [loading, setLoading] = useState(true)
  const [modal, setModal]     = useState(null)   // null | { mode, user? }
  const [error, setError]     = useState('')

  // Load users on mount
  useEffect(() => { loadUsers() }, [])

  async function loadUsers() {
    setLoading(true)
    try {
      const data = await getUsers(getToken())
      setUsers(data)
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  async function handleSave(payload) {
    const token = getToken()
    if (modal.mode === 'create') {
      await createUser(token, payload)
    } else {
      await updateUser(token, modal.user.id, payload)
    }
    await loadUsers()
  }

  async function handleDelete(user) {
    if (!confirm(`Delete user "${user.username}"? This cannot be undone.`)) return
    try {
      await deleteUser(getToken(), user.id)
      await loadUsers()
    } catch (e) {
      setError(e.message)
    }
  }

  return (
    <div>
      {/* Header */}
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-base font-semibold text-[var(--text-primary)]">
          All Users ({users.length})
        </h2>
        <button
          onClick={() => setModal({ mode: 'create' })}
          className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold transition-colors"
        >
          + Create User
        </button>
      </div>

      {error && <p className="text-red-600 text-sm mb-3">{error}</p>}

      {loading ? (
        <p className="text-[var(--text-muted)] text-sm">Loading users…</p>
      ) : (
        <div className="overflow-x-auto rounded-xl border border-[var(--border)]">
          <table className="w-full text-sm">
            <thead>
              <tr className="bg-[var(--bg-panel)] border-b border-[var(--border)] text-[var(--text-muted)] text-xs uppercase tracking-wide">
                {['Username', 'Email', 'Role', 'Department', 'Status', 'Created', 'Actions'].map(h => (
                  <th key={h} className="px-4 py-3 text-left font-medium">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {users.map((u) => (
                <tr
                  key={u.id}
                  className="border-b border-[var(--border)] last:border-0 hover:bg-[var(--bg-panel)] transition-colors"
                >
                  <td className="px-4 py-3 font-medium text-[var(--text-primary)]">{u.username}</td>
                  <td className="px-4 py-3 text-[var(--text-muted)]">{u.email}</td>
                  <td className="px-4 py-3">
                    <span className={`px-2 py-0.5 rounded-full text-xs font-semibold ${ROLE_COLOURS[u.role] || ROLE_COLOURS.employee}`}>
                      {u.role}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-[var(--text-muted)]">{u.department}</td>
                  <td className="px-4 py-3">
                    <span className={`px-2 py-0.5 rounded-full text-xs font-semibold ${u.is_active ? 'bg-green-100 text-green-800 dark:bg-green-900 dark:text-green-200' : 'bg-red-100 text-red-700 dark:bg-red-900 dark:text-red-200'}`}>
                      {u.is_active ? 'Active' : 'Inactive'}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-[var(--text-muted)]">
                    {new Date(u.created_at).toLocaleDateString()}
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex gap-2">
                      <button
                        onClick={() => setModal({ mode: 'edit', user: u })}
                        className="text-xs px-2.5 py-1 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-700 dark:bg-slate-700 dark:text-slate-200 dark:hover:bg-slate-600 transition-colors"
                      >
                        Edit
                      </button>
                      <button
                        onClick={() => handleDelete(u)}
                        className="text-xs px-2.5 py-1 rounded-lg bg-red-50 hover:bg-red-100 text-red-700 dark:bg-red-900 dark:text-red-200 dark:hover:bg-red-800 transition-colors"
                      >
                        Delete
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Modal */}
      {modal && (
        <UserModal
          mode={modal.mode}
          user={modal.user}
          onSave={handleSave}
          onClose={() => setModal(null)}
        />
      )}
    </div>
  )
}
