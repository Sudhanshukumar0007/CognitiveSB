import { Component } from 'react'
import type { ErrorInfo, ReactNode } from 'react'

type Props = {
  children: ReactNode
  /** Short label shown in the fallback, e.g. "the quiz". */
  label?: string
  /** Render a compact inline fallback instead of a full-page one. */
  inline?: boolean
}

type State = { error: Error | null }

/**
 * FE-04: a render error (e.g. unexpected data in one panel) shows a recoverable
 * message instead of white-screening the whole app.
 */
export class ErrorBoundary extends Component<Props, State> {
  state: State = { error: null }

  static getDerivedStateFromError(error: Error): State {
    return { error }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    // Hook point for an error tracker (Sentry etc.).
    console.error('UI error', error, info.componentStack)
  }

  reset = () => this.setState({ error: null })

  render() {
    if (!this.state.error) return this.props.children
    const what = this.props.label ?? 'this page'
    if (this.props.inline) {
      return (
        <div role="alert" className="p-6 text-center border border-[var(--border)] rounded-[var(--radius-lg)] bg-[var(--bg-surface)]">
          <p className="text-[var(--text-primary)] font-medium mb-2">Something went wrong while showing {what}.</p>
          <button onClick={this.reset} className="text-sm text-[var(--accent-purple)] underline">Try again</button>
        </div>
      )
    }
    return (
      <div role="alert" className="min-h-screen bg-[var(--bg-base)] text-[var(--text-primary)] flex flex-col items-center justify-center gap-4 p-8 text-center">
        <h1 className="text-2xl font-bold">Something went wrong</h1>
        <p className="text-[var(--text-secondary)] max-w-md">An unexpected error occurred while showing {what}. Your data is safe.</p>
        <div className="flex gap-3">
          <button onClick={this.reset} className="px-4 py-2 rounded-[var(--radius)] bg-[var(--accent-purple)] text-white">Try again</button>
          <a href="/dashboard" className="px-4 py-2 rounded-[var(--radius)] border border-[var(--border)]">Go to dashboard</a>
        </div>
      </div>
    )
  }
}
