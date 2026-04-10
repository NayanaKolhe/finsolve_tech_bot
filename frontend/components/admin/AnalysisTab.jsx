'use client'

import { useState, useEffect } from 'react'
import { getStats, getUsers } from '../../lib/api'
import { getToken } from '../../lib/auth'
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid,
  Tooltip, ResponsiveContainer, Cell
} from 'recharts'

// Colours for each department bar
const BAR_COLOURS = ['#6366f1', '#10b981', '#3b82f6', '#f59e0b', '#ec4899', '#64748b']

export default function AnalysisTab() {
  const [stats, setStats]   = useState(null)
  const [users, setUsers]   = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError]   = useState('')

  useEffect(() => { loadAll() }, [])

  async function loadAll() {
    setLoading(true)
    try {
      const [s, u] = await Promise.all([
        getStats(getToken()),
        getUsers(getToken()),
      ])
      setStats(s)
      setUsers(u)
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  if (loading) return <p className="text-[var(--text-muted)] text-sm">Loading analytics…</p>
  if (error)   return <p className="text-red-600 text-sm">{error}</p>

  // ── Build department chart data from users list ──────────────────────
  const deptCounts = {}
  users.forEach((u) => {
    const dept = u.department || 'Unknown'
    deptCounts[dept] = (deptCounts[dept] || 0) + 1
  })
  const deptChartData = Object.entries(deptCounts).map(([name, count]) => ({ name, count }))

  // ── Queries-per-user chart data ──────────────────────────────────────
  const queryChartData = (stats?.queries_per_user || [])
    .slice(0, 10)                                   // top 10 users
    .sort((a, b) => b.query_count - a.query_count)
    .map((u) => ({ name: u.username, count: u.query_count }))

  return (
    <div className="space-y-8">

      {/* ── Stat cards ─────────────────────────────────────────────── */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        {[
          { label: 'Total Users',     value: stats?.total_users     ?? 0, icon: '👤' },
          { label: 'Total Documents', value: stats?.total_documents ?? 0, icon: '📄' },
          { label: 'Total Queries',   value: stats?.total_queries   ?? 0, icon: '💬' },
        ].map(({ label, value, icon }) => (
          <div
            key={label}
            className="
              flex items-center gap-4 px-5 py-4 rounded-xl
              bg-[var(--bg-surface)] border border-[var(--border)]
            "
          >
            <span className="text-3xl">{icon}</span>
            <div>
              <p className="text-2xl font-bold text-[var(--text-primary)]">{value}</p>
              <p className="text-xs text-[var(--text-muted)]">{label}</p>
            </div>
          </div>
        ))}
      </div>

      {/* ── Users by Department bar chart ──────────────────────────── */}
      <div className="bg-[var(--bg-surface)] border border-[var(--border)] rounded-xl p-5">
        <h3 className="text-sm font-semibold text-[var(--text-primary)] mb-4">
          Users by Department
        </h3>
        {deptChartData.length === 0 ? (
          <p className="text-[var(--text-muted)] text-sm">No data.</p>
        ) : (
          <ResponsiveContainer width="100%" height={250}>
            <BarChart data={deptChartData} margin={{ top: 5, right: 20, left: 0, bottom: 5 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
              <XAxis dataKey="name" tick={{ fontSize: 12, fill: 'var(--text-muted)' }} />
              <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: 'var(--text-muted)' }} />
              <Tooltip
                contentStyle={{ background: 'var(--bg-surface)', border: '1px solid var(--border)', borderRadius: 8 }}
                labelStyle={{ color: 'var(--text-primary)', fontWeight: 600 }}
                itemStyle={{ color: 'var(--text-muted)' }}
              />
              <Bar dataKey="count" name="Users" radius={[6, 6, 0, 0]}>
                {deptChartData.map((_, i) => (
                  <Cell key={i} fill={BAR_COLOURS[i % BAR_COLOURS.length]} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        )}
      </div>

      {/* ── Top users by query count ────────────────────────────────── */}
      <div className="bg-[var(--bg-surface)] border border-[var(--border)] rounded-xl p-5">
        <h3 className="text-sm font-semibold text-[var(--text-primary)] mb-4">
          Top 10 Users by Query Count
        </h3>
        {queryChartData.length === 0 ? (
          <p className="text-[var(--text-muted)] text-sm">No queries yet.</p>
        ) : (
          <ResponsiveContainer width="100%" height={250}>
            <BarChart data={queryChartData} margin={{ top: 5, right: 20, left: 0, bottom: 5 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
              <XAxis dataKey="name" tick={{ fontSize: 11, fill: 'var(--text-muted)' }} />
              <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: 'var(--text-muted)' }} />
              <Tooltip
                contentStyle={{ background: 'var(--bg-surface)', border: '1px solid var(--border)', borderRadius: 8 }}
                labelStyle={{ color: 'var(--text-primary)', fontWeight: 600 }}
              />
              <Bar dataKey="count" name="Queries" fill="#6366f1" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        )}
      </div>

      {/* ── Documents by collection ─────────────────────────────────── */}
      {stats?.documents_by_collection && (
        <div className="bg-[var(--bg-surface)] border border-[var(--border)] rounded-xl p-5">
          <h3 className="text-sm font-semibold text-[var(--text-primary)] mb-3">
            Documents by Collection
          </h3>
          <div className="flex flex-wrap gap-3">
            {Object.entries(stats.documents_by_collection).map(([col, cnt], i) => (
              <div
                key={col}
                className="flex flex-col items-center px-5 py-3 rounded-xl border border-[var(--border)]"
                style={{ borderLeftColor: BAR_COLOURS[i % BAR_COLOURS.length], borderLeftWidth: 4 }}
              >
                <span className="text-lg font-bold text-[var(--text-primary)]">{cnt}</span>
                <span className="text-xs text-[var(--text-muted)]">{col}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
