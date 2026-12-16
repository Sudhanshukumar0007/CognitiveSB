import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { toast } from 'sonner'
import { FileUploader } from '../components/ui/file-uploader'
import { getSessions, deleteSession, deleteAllMyData, errorMessage } from '../lib/api'
import type { Session } from '../lib/api'
import { Ghost, FileText, Trash2, Loader2, Sparkles, LogOut } from 'lucide-react'
import { useAuth } from '../hooks/useAuth'

export function Dashboard() {
  const navigate = useNavigate()
  const [sessions, setSessions] = useState<Session[]>([])
  const [loading, setLoading] = useState(true)
  const { user, signOut } = useAuth()

  const handleSignOut = async () => {
    await signOut()
    navigate('/')
  }

  useEffect(() => {
    getSessions()
      .then(data => setSessions(data.sessions.slice(0, 6)))
      .catch(err => toast.error(errorMessage(err, 'Could not load your sessions')))
      .finally(() => setLoading(false))
  }, [])

  const handleDelete = async (id: string, title: string) => {
    if (!window.confirm(`Delete "${title}" and everything generated from it?`)) return
    try {
      await deleteSession(id)
      setSessions(prev => prev.filter(s => s.id !== id))
    } catch (err) {
      toast.error(errorMessage(err, 'Could not delete the session'))
    }
  }

  // PRIV-01: one-click erasure of all study data.
  const handleDeleteAll = async () => {
    if (!window.confirm('Permanently delete ALL of your sessions, chats, notes, flashcards and quiz results? This cannot be undone.')) return
    try {
      const { deleted_sessions } = await deleteAllMyData()
      setSessions([])
      toast.success(`Deleted ${deleted_sessions} session${deleted_sessions === 1 ? '' : 's'}`)
    } catch (err) {
      toast.error(errorMessage(err, 'Could not delete your data'))
    }
  }

  return (
    <div className="min-h-screen bg-[var(--bg-base)] text-[var(--text-primary)] flex flex-col items-center py-12 px-4 relative overflow-hidden">
      <div className="absolute top-[-10%] left-[-10%] w-[40%] h-[40%] rounded-full bg-[var(--accent-purple-dim)] blur-[120px] pointer-events-none opacity-50" aria-hidden />
      <div className="absolute bottom-[-10%] right-[-10%] w-[40%] h-[40%] rounded-full bg-[var(--accent-gold-dim)] blur-[120px] pointer-events-none opacity-30" aria-hidden />

      <header className="flex flex-col items-center mb-12 relative z-10 text-center">
        <div className="flex items-center gap-3 mb-6">
          <div className="w-12 h-12 bg-[var(--bg-elevated)] border border-[var(--border)] rounded-full flex items-center justify-center">
            <Ghost size={24} className="text-[var(--accent-purple)]" aria-hidden />
          </div>
          <h1 className="text-3xl font-bold tracking-tight">Shadow<span className="text-[var(--accent-purple)]">Byte</span></h1>
        </div>

        {user && (
          <div className="flex items-center gap-4 mb-4">
            <span className="text-sm text-[var(--text-secondary)]">
              Signed in as <span className="font-medium text-[var(--text-primary)]">{user.user_metadata?.full_name || user.email}</span>
            </span>
            <button
              onClick={handleSignOut}
              className="flex items-center gap-2 px-3 py-1 text-sm rounded-full bg-[var(--bg-surface)] hover:bg-[var(--danger-dim)] text-[var(--text-secondary)] hover:text-[var(--danger)] border border-[var(--border)] transition-colors"
            >
              <LogOut size={14} aria-hidden />
              Logout
            </button>
          </div>
        )}

        <p className="text-[var(--text-secondary)] text-lg max-w-xl">
          Transform your study materials into interactive tutors, flashcards, and knowledge graphs.
        </p>
      </header>

      <div className="w-full relative z-10 mb-16">
        <FileUploader onSuccess={id => navigate(`/chat/${id}`)} />
      </div>

      <section className="w-full max-w-4xl relative z-10" aria-labelledby="recent-heading">
        <div className="flex items-center justify-between mb-6 border-b border-[var(--border)] pb-4">
          <h2 id="recent-heading" className="text-xl font-bold flex items-center gap-2">
            <FileText size={20} className="text-[var(--accent-purple)]" aria-hidden /> Recent Study Sessions
          </h2>
        </div>

        {loading ? (
          <div className="flex justify-center p-8"><Loader2 className="animate-spin text-[var(--text-secondary)]" aria-label="Loading sessions" /></div>
        ) : sessions.length === 0 ? (
          <div className="text-center p-12 border border-[var(--border)] border-dashed rounded-[var(--radius-lg)] bg-[var(--bg-surface)] text-[var(--text-secondary)]">
            <Sparkles size={32} className="mx-auto mb-4 opacity-50" aria-hidden />
            <p>Upload a file or paste a YouTube link to start your first session.</p>
          </div>
        ) : (
          <ul className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {sessions.map(s => (
              <li
                key={s.id}
                className="group bg-[var(--bg-surface)] border border-[var(--border)] rounded-[var(--radius-lg)] hover:border-[var(--accent-purple-border)] hover:bg-[var(--accent-purple-dim)] transition-all relative"
              >
                <button
                  onClick={() => navigate(`/chat/${s.id}`)}
                  className="w-full text-left p-5 pr-12 rounded-[var(--radius-lg)] focus-visible:outline focus-visible:outline-2 focus-visible:outline-[var(--accent-purple)]"
                >
                  <h3 className="font-medium text-[var(--text-primary)] truncate mb-1" title={s.title}>{s.title}</h3>
                  <div className="flex items-center gap-3 text-xs text-[var(--text-secondary)]">
                    <span>{new Date(s.created_at).toLocaleDateString()}</span>
                    <span aria-hidden>•</span>
                    <span>{s.status === 'processing' ? 'Processing…' : s.status === 'failed' ? 'Failed' : `${s.chunk_count} chunks`}</span>
                  </div>
                </button>
                <button
                  onClick={() => handleDelete(s.id, s.title)}
                  aria-label={`Delete ${s.title}`}
                  className="absolute top-4 right-4 p-2 text-[var(--text-muted)] hover:text-[var(--danger)] hover:bg-[var(--danger-dim)] rounded-full opacity-0 group-hover:opacity-100 focus-visible:opacity-100 transition-all"
                >
                  <Trash2 size={16} aria-hidden />
                </button>
              </li>
            ))}
          </ul>
        )}

        <div className="mt-12 text-center text-xs text-[var(--text-muted)]">
          <button onClick={handleDeleteAll} className="underline hover:text-[var(--danger)]">
            Delete all my data
          </button>
        </div>
      </section>
    </div>
  )
}
