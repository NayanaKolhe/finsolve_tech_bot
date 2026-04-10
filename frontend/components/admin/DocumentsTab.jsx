'use client'

import { useState, useEffect } from 'react'
import { getDocuments, scanDocuments, ingestDocuments, deleteDocument, uploadDocument } from '../../lib/api'
import { getToken } from '../../lib/auth'

const STATUS_COLOURS = {
  completed:  'bg-green-100 text-green-800 dark:bg-green-900 dark:text-green-200',
  processing: 'bg-blue-100  text-blue-800  dark:bg-blue-900  dark:text-blue-200',
  pending:    'bg-slate-100 text-slate-700 dark:bg-slate-700 dark:text-slate-200',
  failed:     'bg-red-100   text-red-700   dark:bg-red-900   dark:text-red-200',
}

export default function DocumentsTab() {
  const [docs, setDocs]             = useState([])
  const [scanResult, setScan]       = useState(null)
  const [loading, setLoading]       = useState(true)
  const [scanning, setScanning]     = useState(false)
  const [ingesting, setIngesting]   = useState(false)
  const [ingestMsg, setIngestMsg]   = useState('')
  const [error, setError]           = useState('')

  // ── Upload state ──────────────────────────────────────────────────────────
  const [uploadCollection, setUploadCollection] = useState('general')  // selected folder
  const [uploadFile, setUploadFile]             = useState(null)        // File object from <input>
  const [uploading, setUploading]               = useState(false)
  const [uploadMsg, setUploadMsg]               = useState('')

  useEffect(() => { loadDocs() }, [])

  async function loadDocs() {
    setLoading(true)
    try {
      const data = await getDocuments(getToken())
      setDocs(data.documents || [])
    } catch (e) { setError(e.message) }
    finally { setLoading(false) }
  }

  async function handleScan() {
    setScanning(true)
    setError('')
    try {
      const data = await scanDocuments(getToken())
      setScan(data)
    } catch (e) { setError(e.message) }
    finally { setScanning(false) }
  }

  async function handleIngest() {
    setIngesting(true)
    setIngestMsg('')
    setError('')
    try {
      const data = await ingestDocuments(getToken())
      setIngestMsg(data.message)
      await loadDocs()
    } catch (e) { setError(e.message) }
    finally { setIngesting(false) }
  }

  async function handleUpload(e) {
    e.preventDefault()
    if (!uploadFile) { setError('Please select a file to upload.'); return }
    setUploading(true)
    setUploadMsg('')
    setError('')
    try {
      const data = await uploadDocument(getToken(), uploadCollection, uploadFile)
      setUploadMsg(data.message)
      setUploadFile(null)
      // reset the hidden file input
      const input = document.getElementById('upload-file-input')
      if (input) input.value = ''
      await loadDocs()
    } catch (e) { setError(e.message) }
    finally { setUploading(false) }
  }

  async function handleDelete(doc) {
    if (!confirm(`Remove "${doc.original_filename}"? This deletes its vectors from Qdrant.`)) return
    try {
      await deleteDocument(getToken(), doc.id)
      await loadDocs()
    } catch (e) { setError(e.message) }
  }

  return (
    <div className="space-y-6">

      {/* Action bar */}
      <div className="flex flex-wrap gap-3">
        <button
          onClick={handleScan}
          disabled={scanning}
          className="px-4 py-2 rounded-lg bg-slate-100 hover:bg-slate-200 dark:bg-slate-700 dark:hover:bg-slate-600 text-slate-700 dark:text-slate-200 text-sm font-medium disabled:opacity-50 transition-colors"
        >
          {scanning ? '⏳ Scanning…' : '🔍 Scan DATA_DIR'}
        </button>
        <button
          onClick={handleIngest}
          disabled={ingesting}
          className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold disabled:opacity-50 transition-colors"
        >
          {ingesting ? '⏳ Ingesting…' : '⬆ Ingest All'}
        </button>
      </div>

      {/* ── Upload section ─────────────────────────────────────────────── */}
      <form
        onSubmit={handleUpload}
        className="flex flex-wrap items-end gap-3 p-4 rounded-xl border border-[var(--border)] bg-[var(--bg-panel)]"
      >
        <div className="flex flex-col gap-1">
          <label className="text-xs font-medium text-[var(--text-muted)]">Collection (folder)</label>
          <select
            value={uploadCollection}
            onChange={(e) => setUploadCollection(e.target.value)}
            className="px-3 py-2 rounded-lg border border-[var(--border)] bg-[var(--bg-surface)] text-[var(--text-primary)] text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
          >
            {['general', 'finance', 'engineering', 'marketing', 'hr'].map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>
        </div>

        <div className="flex flex-col gap-1 flex-1 min-w-[200px]">
          <label className="text-xs font-medium text-[var(--text-muted)]">
            File <span className="text-[var(--text-muted)] font-normal">(PDF, DOCX, TXT, CSV, MD, PPTX, XLSX)</span>
          </label>
          <input
            id="upload-file-input"
            type="file"
            accept=".pdf,.docx,.txt,.csv,.md,.pptx,.xlsx"
            onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
            className="text-sm text-[var(--text-primary)] file:mr-3 file:py-1.5 file:px-3 file:rounded-lg file:border-0 file:text-xs file:font-medium file:bg-indigo-50 file:text-indigo-700 hover:file:bg-indigo-100 dark:file:bg-indigo-900 dark:file:text-indigo-300"
          />
        </div>

        <button
          type="submit"
          disabled={uploading || !uploadFile}
          className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold disabled:opacity-50 transition-colors whitespace-nowrap"
        >
          {uploading ? '⏳ Uploading…' : '⬆ Upload File'}
        </button>
      </form>

      {error     && <p className="text-red-600 text-sm">{error}</p>}
      {uploadMsg && <p className="text-green-700 dark:text-green-400 text-sm">{uploadMsg}</p>}
      {ingestMsg && <p className="text-green-700 dark:text-green-400 text-sm">{ingestMsg}</p>}

      {/* Scan results */}
      {scanResult && (
        <div className="rounded-xl border border-[var(--border)] overflow-hidden">
          <div className="px-4 py-3 bg-[var(--bg-panel)] border-b border-[var(--border)] text-xs font-semibold uppercase tracking-wide text-[var(--text-muted)]">
            Scan Results — {scanResult.data_dir}
          </div>
          {Object.entries(scanResult.collections).map(([col, files]) => (
            <div key={col} className="px-4 py-3 border-b border-[var(--border)] last:border-0">
              <p className="text-xs font-semibold uppercase text-[var(--text-muted)] mb-1">{col}</p>
              {files.length === 0 ? (
                <p className="text-xs text-[var(--text-muted)]">No files</p>
              ) : files.map((f, i) => (
                <div key={i} className="flex items-center justify-between text-xs py-0.5">
                  <span className="text-[var(--text-primary)]">{f.filename}</span>
                  <span className="flex gap-2 text-[var(--text-muted)]">
                    <span>{f.size_kb} KB</span>
                    <span className={`px-1.5 py-0.5 rounded text-xs font-medium ${STATUS_COLOURS[f.status] || STATUS_COLOURS.pending}`}>
                      {f.status}
                    </span>
                  </span>
                </div>
              ))}
            </div>
          ))}
        </div>
      )}

      {/* Documents table */}
      <div>
        <h2 className="text-sm font-semibold text-[var(--text-primary)] mb-3">
          Ingested Documents ({docs.length})
        </h2>

        {loading ? (
          <p className="text-[var(--text-muted)] text-sm">Loading documents…</p>
        ) : (
          <div className="overflow-x-auto rounded-xl border border-[var(--border)]">
            <table className="w-full text-sm">
              <thead>
                <tr className="bg-[var(--bg-panel)] border-b border-[var(--border)] text-[var(--text-muted)] text-xs uppercase tracking-wide">
                  {['Filename', 'Collection', 'Status', 'Chunks', 'Ingested', 'Actions'].map(h => (
                    <th key={h} className="px-4 py-3 text-left font-medium">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {docs.map((d) => (
                  <tr key={d.id} className="border-b border-[var(--border)] last:border-0 hover:bg-[var(--bg-panel)] transition-colors">
                    <td className="px-4 py-3 font-medium text-[var(--text-primary)] max-w-xs truncate">{d.original_filename}</td>
                    <td className="px-4 py-3 text-[var(--text-muted)]">{d.collection}</td>
                    <td className="px-4 py-3">
                      <span className={`px-2 py-0.5 rounded-full text-xs font-semibold ${STATUS_COLOURS[d.status]}`}>
                        {d.status}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-[var(--text-muted)]">{d.chunk_count ?? '—'}</td>
                    <td className="px-4 py-3 text-[var(--text-muted)]">
                      {d.ingested_at ? new Date(d.ingested_at).toLocaleDateString() : '—'}
                    </td>
                    <td className="px-4 py-3">
                      <button
                        onClick={() => handleDelete(d)}
                        className="text-xs px-2.5 py-1 rounded-lg bg-red-50 hover:bg-red-100 text-red-700 dark:bg-red-900 dark:text-red-200 dark:hover:bg-red-800 transition-colors"
                      >
                        Delete
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}
