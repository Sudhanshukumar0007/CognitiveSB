import { lazy, Suspense } from 'react'
import { BrowserRouter, Routes, Route, Navigate, useParams } from 'react-router-dom'
import { Toaster } from 'sonner'
import { Loader2 } from 'lucide-react'
import { AuthProvider } from './contexts/AuthContext'
import { ProtectedRoute } from './components/ProtectedRoute'
import { ErrorBoundary } from './components/ErrorBoundary'

// PERF-06: each route is its own chunk, so the landing animation, force-graph and
// markdown/highlighting code are only downloaded when actually needed.
const LandingPage = lazy(() => import('./pages/LandingPage').then(m => ({ default: m.LandingPage })))
const LoginPage = lazy(() => import('./pages/LandingPage').then(m => ({ default: m.LoginPage })))
const ResetPassword = lazy(() => import('./pages/ResetPassword'))
const Privacy = lazy(() => import('./pages/Privacy'))
const Dashboard = lazy(() => import('./pages/Dashboard').then(m => ({ default: m.Dashboard })))
const StudyChat = lazy(() => import('./pages/StudyChat').then(m => ({ default: m.StudyChat })))
const KnowledgeGraph = lazy(() => import('./components/ui/knowledge-graph').then(m => ({ default: m.KnowledgeGraph })))
const FlashcardDecks = lazy(() => import('./components/ui/flashcard-decks').then(m => ({ default: m.FlashcardDecks })))
const QuizPanel = lazy(() => import('./components/ui/quiz-panel').then(m => ({ default: m.QuizPanel })))

function PageSpinner() {
  return (
    <div className="min-h-screen bg-[var(--bg-base)] flex items-center justify-center">
      <Loader2 className="animate-spin text-[var(--accent-purple)] w-8 h-8" aria-label="Loading" />
    </div>
  )
}

function GraphPage() {
  const { sessionId } = useParams<{ sessionId: string }>()
  if (!sessionId) return <Navigate to="/dashboard" replace />
  return (
    <div className="h-screen bg-[var(--bg-base)] p-4 flex flex-col">
      <h2 className="text-xl font-bold text-[var(--text-primary)] mb-4">Knowledge Graph</h2>
      <div className="flex-1 rounded-[var(--radius-lg)] overflow-hidden border border-[var(--border)]">
        <KnowledgeGraph key={sessionId} sessionId={sessionId} />
      </div>
    </div>
  )
}

function FlashcardsPage() {
  const { sessionId } = useParams<{ sessionId: string }>()
  if (!sessionId) return <Navigate to="/dashboard" replace />
  return (
    <div className="min-h-screen bg-[var(--bg-base)] p-4 flex flex-col items-center pt-12">
      <h2 className="text-2xl font-bold text-[var(--text-primary)] mb-8">Flashcards Review</h2>
      <FlashcardDecks key={sessionId} sessionId={sessionId} />
    </div>
  )
}

function QuizPage() {
  const { sessionId } = useParams<{ sessionId: string }>()
  if (!sessionId) return <Navigate to="/dashboard" replace />
  return (
    <div className="min-h-screen bg-[var(--bg-base)] p-4 flex flex-col items-center pt-12">
      <h2 className="text-2xl font-bold text-[var(--text-primary)] mb-8">Quiz</h2>
      <div className="w-full max-w-3xl">
        <QuizPanel key={sessionId} sessionId={sessionId} />
      </div>
    </div>
  )
}

function App() {
  return (
    <ErrorBoundary label="ShadowByte">
      <Toaster
        theme="dark"
        position="bottom-right"
        toastOptions={{
          style: { background: 'var(--bg-elevated)', borderColor: 'var(--border)', color: 'var(--text-primary)' },
        }}
      />
      <AuthProvider>
        <BrowserRouter>
          <Suspense fallback={<PageSpinner />}>
            <Routes>
              <Route path="/" element={<LandingPage />} />
              <Route path="/login" element={<LoginPage />} />
              <Route path="/reset-password" element={<ResetPassword />} />
              <Route path="/privacy" element={<Privacy />} />
              <Route path="/dashboard" element={<ProtectedRoute><Dashboard /></ProtectedRoute>} />
              <Route path="/chat/:sessionId" element={<ProtectedRoute><StudyChat /></ProtectedRoute>} />
              <Route path="/graph/:sessionId" element={<ProtectedRoute><GraphPage /></ProtectedRoute>} />
              <Route path="/flashcards/:sessionId" element={<ProtectedRoute><FlashcardsPage /></ProtectedRoute>} />
              <Route path="/quiz/:sessionId" element={<ProtectedRoute><QuizPage /></ProtectedRoute>} />
              <Route path="*" element={<Navigate to="/" />} />
            </Routes>
          </Suspense>
        </BrowserRouter>
      </AuthProvider>
    </ErrorBoundary>
  )
}

export default App
