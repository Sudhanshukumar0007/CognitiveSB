import { useState, useEffect } from 'react'
import { getSessions, deleteSession, errorMessage } from '../../lib/api'
import type { Session } from '../../lib/api'
import { Plus, Trash2, Loader2 } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { toast } from 'sonner'

const DOTS = ['bg-purple-500', 'bg-teal-500', 'bg-blue-500', 'bg-pink-500', 'bg-amber-500']

export function ChatSidebar({ activeSessionId }: { activeSessionId?: string }) {
  const [sessions, setSessions] = useState<Session[]>([])
  const [loading, setLoading] = useState(true)
  const navigate = useNavigate()

  // PERF-05: mastery comes back with the session list (one request, not one per session).
  useEffect(() => {
    getSessions()
      .then(data => setSessions(data.sessions))
      .catch(err => toast.error(errorMessage(err, 'Could not load your sessions')))
      .finally(() => setLoading(false))
  }, [])

  const handleDelete = async (id: string, title: string) => {
    if (!window.confirm(`Delete "${title}" and everything generated from it?`)) return
    try {
      await deleteSession(id)
      setSessions(prev => prev.filter(s => s.id !== id))
      if (activeSessionId === id) navigate('/dashboard')
    } catch (err) {
      toast.error(errorMessage(err, 'Could not delete the session'))
    }
  }

  return (
    <nav aria-label="Study sessions" className="w-64 h-full bg-[var(--bg-base)] border-r border-[var(--border)] flex flex-col">
      <div className="p-4 border-b border-[var(--border)]">
        <button
          onClick={() => navigate('/dashboard')}
          className="w-full flex items-center justify-center gap-2 bg-[var(--accent-purple)] text-white py-2 px-4 rounded-[var(--radius)] font-medium hover:opacity-90 transition-opacity"
        >
          <Plus size={16} aria-hidden /> New Study Session
        </button>
      </div>

      <div className="flex-1 overflow-y-auto p-2 space-y-1">
        {loading ? (
          <div className="flex justify-center p-4"><Loader2 className="animate-spin text-[var(--text-secondary)]" size={20} aria-label="Loading sessions" /></div>
        ) : sessions.length === 0 ? (
          <p className="text-center text-xs text-[var(--text-muted)] p-4">No recent sessions</p>
        ) : (
          <>
            <div className="px-4 py-2 mt-4 mb-1 text-xs font-bold text-[var(--text-muted)] tracking-widest uppercase">Recent</div>
            <ul className="space-y-1">
              {sessions.map((s, i) => (
                <li
                  key={s.id}
                  className={`group flex items-center justify-between mx-2 rounded-[var(--radius)] transition-colors
                    ${s.id === activeSessionId
                      ? 'bg-[var(--accent-purple-dim)] border border-[var(--accent-purple-border)] text-white'
                      : 'border border-transparent text-[var(--text-secondary)] hover:bg-[var(--bg-elevated)]'}`}
                >
                  {/* FE-09: a real button, reachable by keyboard and announced by screen readers. */}
                  <button
                    onClick={() => navigate(`/chat/${s.id}`)}
                    aria-current={s.id === activeSessionId ? 'page' : undefined}
                    className="flex-1 flex items-center gap-3 overflow-hidden p-3 text-left rounded-[var(--radius)] focus-visible:outline focus-visible:outline-2 focus-visible:outline-[var(--accent-purple)]"
                  >
                    <div className={`w-2.5 h-2.5 rounded-sm ${DOTS[i % DOTS.length]} shrink-0 opacity-80`} aria-hidden />
                    <div className="truncate w-full">
                      <p className="text-sm font-medium truncate">{s.title}</p>
                      <p className="text-[11px] opacity-60 truncate mt-0.5">
                        {s.status === 'processing' ? 'Processing…' : s.status === 'failed' ? 'Failed to process' :
                          new Date(s.created_at).toLocaleDateString(undefined, { month: 'short', day: 'numeric' })}
                      </p>
                      <div className="mt-1.5 h-1 w-full bg-white/10 rounded-full overflow-hidden" role="progressbar"
                        aria-label="Flashcard mastery" aria-valuenow={s.mastery_pct ?? 0} aria-valuemin={0} aria-valuemax={100}>
                        <div className="h-full bg-purple-400 rounded-full transition-all" style={{ width: `${s.mastery_pct ?? 0}%` }} />
                      </div>
                    </div>
                  </button>
                  <button
                    onClick={() => handleDelete(s.id, s.title)}
                    aria-label={`Delete ${s.title}`}
                    className="opacity-0 group-hover:opacity-100 focus-visible:opacity-100 p-1.5 mr-1 hover:bg-[var(--danger-dim)] hover:text-[var(--danger)] rounded-[var(--radius)] transition-all"
                  >
                    <Trash2 size={14} aria-hidden />
                  </button>
                </li>
              ))}
            </ul>
          </>
        )}
      </div>
    </nav>
  )
}
