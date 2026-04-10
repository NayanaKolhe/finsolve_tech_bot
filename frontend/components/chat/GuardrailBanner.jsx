/**
 * GuardrailBanner — yellow warning shown when the backend blocks or flags a query.
 *
 * Props:
 *   message — the guardrail_message string from the API response
 */
export default function GuardrailBanner({ message }) {
  if (!message) return null

  return (
    <div className="
      flex items-start gap-2
      px-4 py-3 mb-3 rounded-lg
      bg-amber-50 border border-amber-300 text-amber-800
      dark:bg-amber-900/30 dark:border-amber-700 dark:text-amber-200
      text-sm
    ">
      {/* Warning icon */}
      <span className="text-lg leading-none mt-0.5">⚠️</span>
      <span>{message}</span>
    </div>
  )
}
