/**
 * LeftPanel — scrollable list of questions asked in the current session.
 * Clicking a question scrolls to the matching answer in the right panel.
 *
 * Props:
 *   messages       — array of { id, question, response }
 *   activeId       — id of the currently focused message
 *   onSelect(id)   — callback when a question is clicked
 */
export default function LeftPanel({ messages, activeId, onSelect }) {
  return (
    <aside className="
      flex flex-col
      w-64 min-w-[200px] max-w-xs
      border-r border-[var(--border)]
      bg-[var(--bg-panel)]
      overflow-hidden
    ">
      {/* Header */}
      <div className="px-4 py-3 border-b border-[var(--border)]">
        <h2 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
          Chat History
        </h2>
      </div>

      {/* Question list */}
      <div className="flex-1 overflow-y-auto py-2">
        {messages.length === 0 ? (
          <p className="px-4 py-6 text-xs text-[var(--text-muted)] text-center">
            Your questions will appear here.
          </p>
        ) : (
          // Show newest questions at the top
          [...messages].reverse().map((msg) => (
            <button
              key={msg.id}
              onClick={() => onSelect(msg.id)}
              className={`
                w-full text-left px-4 py-2.5 text-sm
                border-b border-[var(--border)] last:border-0
                hover:bg-[var(--bg-surface)] transition-colors
                ${activeId === msg.id
                  ? 'bg-indigo-50 dark:bg-indigo-900/30 text-indigo-700 dark:text-indigo-300 font-medium'
                  : 'text-[var(--text-primary)]'
                }
              `}
            >
              {/* Truncate long questions to one line */}
              <span className="line-clamp-2 leading-snug">{msg.question}</span>
            </button>
          ))
        )}
      </div>

      {/* Footer: session question count */}
      <div className="px-4 py-2 border-t border-[var(--border)] text-xs text-[var(--text-muted)]">
        {messages.length} / 20 questions used
      </div>
    </aside>
  )
}
