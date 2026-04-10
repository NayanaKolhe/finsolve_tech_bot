// api.js — all fetch calls to the FinBot FastAPI backend.
// BASE_URL is set in .env.local as NEXT_PUBLIC_API_URL.

const BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'

// Helper: build the Authorization header object.
function authHeader(token) {
  return { Authorization: `Bearer ${token}` }
}

// Helper: throw a readable error from a failed response.
async function handleResponse(res) {
  if (!res.ok) {
    let msg = `HTTP ${res.status}`
    try {
      const body = await res.json()
      if (Array.isArray(body.detail)) {
        // FastAPI 422 validation errors — each item has a 'msg' field
        msg = body.detail.map((e) => e.msg).join(', ')
      } else {
        msg = body.detail || JSON.stringify(body)
      }
    } catch {}
    throw new Error(msg)
  }
  return res.json()
}

// ─── Auth ────────────────────────────────────────────────────────────────────

/**
 * Login with username + password.
 * Returns { access_token, token_type, user }
 */
export async function loginUser(username, password) {
  const res = await fetch(`${BASE}/auth/login/json`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password }),
  })
  return handleResponse(res)
}

/**
 * Fetch the currently logged-in user's profile.
 * Returns UserResponse.
 */
export async function getMe(token) {
  const res = await fetch(`${BASE}/auth/me`, {
    headers: authHeader(token),
  })
  return handleResponse(res)
}

// ─── Chat ────────────────────────────────────────────────────────────────────

/**
 * Send a question to the RAG pipeline.
 * Returns ChatResponse { answer, sources, route, collections_searched,
 *   guardrail_triggered, guardrail_message, user_role, accessible_collections }
 */
export async function sendChat(token, query) {
  const res = await fetch(`${BASE}/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...authHeader(token) },
    body: JSON.stringify({ query }),
  })
  return handleResponse(res)
}

// ─── Admin — Users ────────────────────────────────────────────────────────────

/** Get the full list of users. Returns List[UserResponse]. */
export async function getUsers(token) {
  const res = await fetch(`${BASE}/admin/users?limit=200`, {
    headers: authHeader(token),
  })
  return handleResponse(res)
}

/** Create a new user. data = { username, email, password, role, department } */
export async function createUser(token, data) {
  const res = await fetch(`${BASE}/admin/users`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...authHeader(token) },
    body: JSON.stringify(data),
  })
  return handleResponse(res)
}

/** Update an existing user. data = { email?, role?, department?, is_active?, password? } */
export async function updateUser(token, id, data) {
  const res = await fetch(`${BASE}/admin/users/${id}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json', ...authHeader(token) },
    body: JSON.stringify(data),
  })
  return handleResponse(res)
}

/** Permanently delete a user. */
export async function deleteUser(token, id) {
  const res = await fetch(`${BASE}/admin/users/${id}`, {
    method: 'DELETE',
    headers: authHeader(token),
  })
  return handleResponse(res)
}

/** Get system stats (total users, docs, queries, per-user counts, etc.). */
export async function getStats(token) {
  const res = await fetch(`${BASE}/admin/stats`, {
    headers: authHeader(token),
  })
  return handleResponse(res)
}

// ─── Admin — Documents ────────────────────────────────────────────────────────

/** List all documents visible to the current user. */
export async function getDocuments(token) {
  const res = await fetch(`${BASE}/documents?limit=200`, {
    headers: authHeader(token),
  })
  return handleResponse(res)
}

/**
 * Upload a single file to a specific collection folder.
 * Uses multipart/form-data — do NOT set Content-Type manually (browser sets it with boundary).
 * collection: 'general' | 'finance' | 'engineering' | 'marketing' | 'hr'
 */
export async function uploadDocument(token, collection, file) {
  const form = new FormData()
  form.append('collection', collection)
  form.append('file', file)

  const res = await fetch(`${BASE}/documents/upload`, {
    method: 'POST',
    headers: authHeader(token),   // no Content-Type here — FormData sets it automatically
    body: form,
  })
  return handleResponse(res)
}

/** Scan the DATA_DIR and show files with their ingestion status. */
export async function scanDocuments(token) {
  const res = await fetch(`${BASE}/documents/scan`, {
    headers: authHeader(token),
  })
  return handleResponse(res)
}

/**
 * Trigger ingestion of un-ingested files.
 * Pass collection name to limit to one folder, or omit for all.
 */
export async function ingestDocuments(token, collection) {
  const url = collection
    ? `${BASE}/documents/ingest?collection=${collection}`
    : `${BASE}/documents/ingest`
  const res = await fetch(url, {
    method: 'POST',
    headers: authHeader(token),
  })
  return handleResponse(res)
}

/** Delete a document record and its Qdrant vectors. */
export async function deleteDocument(token, id) {
  const res = await fetch(`${BASE}/documents/${id}`, {
    method: 'DELETE',
    headers: authHeader(token),
  })
  return handleResponse(res)
}
