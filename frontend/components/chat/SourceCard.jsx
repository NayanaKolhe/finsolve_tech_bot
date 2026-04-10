/**
 * SourceCard — a small chip showing one source document citation.
 *
 * Props:
 *   source — { document, page, section, collection, score }
 */
export default function SourceCard({ source }) {
  return (
    <span className="
      inline-flex items-center gap-1
      px-2.5 py-1 rounded-full text-xs font-medium
      bg-indigo-50 text-indigo-700 border border-indigo-200
      dark:bg-indigo-900/40 dark:text-indigo-300 dark:border-indigo-700
    ">
      📄 {source.document}
      {source.page && <span className="opacity-70">· p.{source.page}</span>}
      {source.score && (
        <span className="opacity-50 ml-1">{(source.score * 100).toFixed(0)}%</span>
      )}
    </span>
  )
}
