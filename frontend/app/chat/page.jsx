'use client'

import { useState, useEffect, useCallback } from 'react'
import { useRouter } from 'next/navigation'
import { getToken, getUser } from '../../lib/auth'
import { sendChat } from '../../lib/api'
import Navbar from '../../components/Navbar'
import LeftPanel from '../../components/chat/LeftPanel'
import RightPanel from '../../components/chat/RightPanel'
import ChatInput from '../../components/chat/ChatInput'

// Each message has this shape:
// { id: number, question: string, response: ChatResponse|null, loading: boolean }

export default function ChatPage() {
  const router   = useRouter()
  const [user, setUser]         = useState(null)
  const [messages, setMessages] = useState([])
  const [activeId, setActiveId] = useState(null)
  const [sending, setSending]   = useState(false)

  // On mount: check auth, load user from storage
  useEffect(() => {
    const token = getToken()
    if (!token) { router.replace('/login'); return }
    const u = getUser()
    if (!u) { router.replace('/login'); return }
    setUser(u)
  }, [router])

  // Called by ChatInput when the user submits a question
  const handleSend = useCallback(async (question) => {
    const token = getToken()
    if (!token || sending) return

    // Check session limit
    if (messages.length >= 20) {
      alert('You have reached the limit of 20 questions per session. Please refresh to start a new session.')
      return
    }

    const id = Date.now()
    const loadingMsg = { id, question, response: null, loading: true }

    // Immediately show the question with a loading state
    setMessages((prev) => [...prev, loadingMsg])
    setActiveId(id)
    setSending(true)

    try {
      const response = await sendChat(token, question)
      // Replace the loading message with the real response
      setMessages((prev) =>
        prev.map((m) => m.id === id ? { ...m, response, loading: false } : m)
      )
    } catch (err) {
      // Show the error as the answer text
      setMessages((prev) =>
        prev.map((m) =>
          m.id === id
            ? { ...m, response: { answer: `Error: ${err.message}`, sources: [], guardrail_triggered: false }, loading: false }
            : m
        )
      )
    } finally {
      setSending(false)
    }
  }, [messages.length, sending])

  if (!user) return null  // waiting for auth check

  return (
    <div className="flex flex-col h-screen overflow-hidden bg-[var(--bg-page)]">

      {/* ── Top bar ───────────────────────────────────────────────── */}
      <Navbar user={user} />

      {/* ── Main area: left panel + right panel ───────────────────── */}
      <div className="flex flex-1 overflow-hidden">
        <LeftPanel
          messages={messages}
          activeId={activeId}
          onSelect={setActiveId}
        />
        <RightPanel
          messages={messages}
          activeId={activeId}
          user={user}
        />
      </div>

      {/* ── Input bar — full width at bottom ──────────────────────── */}
      <ChatInput onSend={handleSend} disabled={sending} />
    </div>
  )
}
