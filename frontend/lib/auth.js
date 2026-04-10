// auth.js — helpers for storing and reading the JWT token and user info.
// Everything lives in localStorage so it persists across page refreshes.

const TOKEN_KEY = 'finbot_token'
const USER_KEY  = 'finbot_user'

/** Save the token and user object after a successful login. */
export function saveToken(token, user) {
  localStorage.setItem(TOKEN_KEY, token)
  localStorage.setItem(USER_KEY, JSON.stringify(user))
}

/** Get the raw JWT string, or null if not logged in. */
export function getToken() {
  return localStorage.getItem(TOKEN_KEY)
}

/** Get the logged-in user object, or null if not logged in. */
export function getUser() {
  const raw = localStorage.getItem(USER_KEY)
  if (!raw) return null
  try { return JSON.parse(raw) } catch { return null }
}

/** Remove token and user — used on logout. */
export function clearAuth() {
  localStorage.removeItem(TOKEN_KEY)
  localStorage.removeItem(USER_KEY)
}

/** Returns true if the current user has the c_level (admin) role. */
export function isAdmin() {
  const user = getUser()
  return user?.role === 'c_level'
}
