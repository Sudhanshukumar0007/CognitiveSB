import BookLanding from '../landingBook/components/LandingPage'
import '../landingBook/index.css'
import { useAuth } from '../hooks/useAuth'
import { Navigate, useLocation } from 'react-router-dom'
import { Loader2 } from 'lucide-react'

type LandingPageProps = {
  startAtAuth?: boolean
}

function AuthSpinner() {
  return (
    <div className="min-h-screen bg-[var(--bg-base)] flex items-center justify-center">
      <Loader2 className="animate-spin text-[var(--accent-purple)] w-8 h-8" />
    </div>
  )
}

export function LandingPage({ startAtAuth = false }: LandingPageProps) {
  const { session, loading } = useAuth()
  const location = useLocation()
  const openAuth = startAtAuth || Boolean(location.state?.openAuth)

  if (loading) return <AuthSpinner />

  if (session) {
    const redirectTo =
      (location.state?.from as { pathname?: string } | undefined)?.pathname || '/dashboard'
    return <Navigate to={redirectTo} replace />
  }

  return <BookLanding key={String(openAuth)} startAtAuth={openAuth} />
}

export function LoginPage() {
  return <LandingPage startAtAuth />
}
