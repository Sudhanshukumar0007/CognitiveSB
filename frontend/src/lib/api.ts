import { supabase } from './supabase'
import { SSEParser } from './sse'

export const BASE_URL = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/$/, '')

export interface Node {
  id: string
  label: string
  group?: string
  [key: string]: unknown
}

export interface Link {
  source: string
  target: string
  label?: string
}

export interface Flashcard {
  id: string
  front: string
  back: string
  explanation?: string
  hint?: string
  mastery: number
  next_review: string
}

export interface MCQ {
  id: string
  question: string
  options: string[]
  answer: number
  difficulty?: 'easy' | 'medium' | 'hard' | string
  explanation?: string
}

export interface ShortAnswer {
  id: string
  question: string
  sample_answer: string
}

export interface Quiz {
  mcq: MCQ[]
  short_answer: ShortAnswer[]
}

export interface GradeResult {
  score: number
  feedback: string
  correct_concepts: string[]
  missed_concepts: string[]
  study_tip?: string
}

export interface Session {
  id: string
  title: string
  original_filename?: string
  created_at: string
  chunk_count: number
  status?: 'processing' | 'ready' | 'failed'
  mastery_pct?: number
}

export interface NotePoint {
  bullet: string
  explanation: string
  example?: string
  importance?: string
}

export interface NotesResponse {
  points?: NotePoint[]
}

export interface Citation {
  text: string
  page?: number | string | null
  source?: string
}

export interface StoredMessage {
  id: number
  role: 'user' | 'assistant'
  content: string
  created_at: string
}

export interface TaskResponse {
  task_id: string
  status: 'processing'
}

export interface UploadResponse {
  session_id: string
  task_id?: string
  title: string
  chunk_count?: number
  status?: 'ready' | 'processing'
}

export type ChatMode = 'simple' | 'technical' | 'exam' | 'teachback'

export class ApiError extends Error {
  status: number
  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

// SEC-01: identity is the verified Supabase access token only. The old
// X-User-Id header was trusted by the server and allowed impersonation.
async function getAuthHeaders(): Promise<Record<string, string>> {
  const { data: { session } } = await supabase.auth.getSession()
  return session?.access_token ? { Authorization: `Bearer ${session.access_token}` } : {}
}

async function handleResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    let message = response.statusText || 'Request failed'
    try {
      const errorData = await response.json()
      message = errorData.message || errorData.error || message
    } catch {
      // non-JSON error body
    }
    if (response.status === 429) message = 'You are doing that too often. Please wait a moment and try again.'
    throw new ApiError(message, response.status)
  }
  return response.json()
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = { ...(await getAuthHeaders()), ...(init.headers as Record<string, string> | undefined) }
  return handleResponse<T>(await fetch(`${BASE_URL}${path}`, { ...init, headers }))
}

function postJson<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  return request<T>(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
    signal,
  })
}

function isTaskResponse(value: unknown): value is TaskResponse {
  return typeof value === 'object' && value !== null && 'task_id' in value && 'status' in value
}

const sleep = (ms: number, signal?: AbortSignal) =>
  new Promise<void>((resolve, reject) => {
    const timer = setTimeout(() => {
      signal?.removeEventListener('abort', abort)
      resolve()
    }, ms)
    function abort() {
      clearTimeout(timer)
      reject(new DOMException('Aborted', 'AbortError'))
    }
    if (signal?.aborted) abort()
    else signal?.addEventListener('abort', abort, { once: true })
  })

/**
 * FE-03: poll a background task with exponential backoff (1s -> 5s), auth headers,
 * cancellation, and a timeout long enough for large documents.
 */
export async function waitForTaskResult<T>(
  taskId: string,
  { timeoutMs = 16 * 60_000, signal }: { timeoutMs?: number; signal?: AbortSignal } = {},
): Promise<T> {
  const started = Date.now()
  let delay = 1000
  while (Date.now() - started < timeoutMs) {
    const data = await request<{ state: string; result?: T; error?: string }>(`/task/${taskId}`, { signal })
    if (data.state === 'success') return data.result as T
    if (data.state === 'failure') throw new ApiError(data.error || 'Processing failed', 500)
    await sleep(delay, signal)
    delay = Math.min(5000, Math.round(delay * 1.5))
  }
  throw new ApiError('Processing is taking longer than expected. Please check back in a few minutes.', 504)
}

async function resolveGenerated<T>(response: T | TaskResponse, signal?: AbortSignal): Promise<T> {
  return isTaskResponse(response) ? waitForTaskResult<T>(response.task_id, { signal }) : response
}

/** FE-02: real upload progress via XMLHttpRequest (fetch has no upload progress events). */
export async function uploadFile(file: File, onProgress?: (fraction: number) => void): Promise<UploadResponse> {
  const headers = await getAuthHeaders()
  const formData = new FormData()
  formData.append('file', file)
  return new Promise<UploadResponse>((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    xhr.open('POST', `${BASE_URL}/upload`)
    Object.entries(headers).forEach(([key, value]) => xhr.setRequestHeader(key, value))
    xhr.upload.onprogress = event => {
      if (event.lengthComputable) onProgress?.(event.loaded / event.total)
    }
    xhr.onerror = () => reject(new ApiError('Network error during upload', 0))
    xhr.onload = () => {
      let body: { message?: string; error?: string } & Partial<UploadResponse> = {}
      try {
        body = JSON.parse(xhr.responseText)
      } catch {
        // ignore
      }
      if (xhr.status >= 200 && xhr.status < 300) resolve(body as UploadResponse)
      else reject(new ApiError(body.message || body.error || 'Upload failed', xhr.status))
    }
    xhr.send(formData)
  })
}

export function uploadYouTube(url: string): Promise<UploadResponse> {
  return postJson('/upload', { youtube_url: url })
}

export interface StreamChatHandlers {
  onToken: (token: string) => void
  onDone: () => void
  onError: (err: string) => void
  onCitations?: (citations: Citation[]) => void
}

/**
 * SEC-13: chat is a POST with a JSON body (the message no longer goes in the URL).
 * Returns an abort function so callers can cancel the stream (e.g. on unmount).
 */
export function streamChat(message: string, sessionId: string, mode: ChatMode, handlers: StreamChatHandlers): () => void {
  const controller = new AbortController()

  void (async () => {
    try {
      const headers = await getAuthHeaders()
      const response = await fetch(`${BASE_URL}/chat`, {
        method: 'POST',
        headers: { ...headers, 'Content-Type': 'application/json', Accept: 'text/event-stream' },
        body: JSON.stringify({ message, session_id: sessionId, mode }),
        signal: controller.signal,
      })
      if (!response.ok) {
        await handleResponse(response)
        return
      }
      const reader = response.body?.getReader()
      if (!reader) {
        handlers.onError('Streaming is not supported by this browser')
        return
      }
      const decoder = new TextDecoder()
      const parser = new SSEParser()
      let finished = false
      const dispatch = (events: ReturnType<SSEParser['push']>) => {
        for (const event of events) {
          if (event.kind === 'token') handlers.onToken(event.token)
          else if (event.kind === 'citations') handlers.onCitations?.(event.data as Citation[])
          else if (event.kind === 'error') {
            finished = true
            handlers.onError(event.message)
          } else if (event.kind === 'done' && !finished) {
            finished = true
            handlers.onDone()
          }
        }
      }
      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        dispatch(parser.push(decoder.decode(value, { stream: true })))
      }
      dispatch(parser.flush())
      if (!finished) handlers.onError('The connection closed before the answer finished')
    } catch (err) {
      if (controller.signal.aborted) return
      handlers.onError(err instanceof ApiError ? err.message : 'Connection lost')
    }
  })()

  return () => controller.abort()
}

export function getMessages(sessionId: string): Promise<{ messages: StoredMessage[] }> {
  return request(`/sessions/${sessionId}/messages`)
}

export function getGraph(sessionId: string): Promise<{ nodes: Node[]; links: Link[] }> {
  return request(`/graph/${sessionId}`)
}

export async function generateGraph(sessionId: string, signal?: AbortSignal): Promise<{ nodes: Node[]; links: Link[] }> {
  return resolveGenerated(await postJson(`/graph/generate/${sessionId}`, undefined, signal), signal)
}

export function getFlashcards(sessionId: string): Promise<{ cards: Flashcard[] }> {
  return request(`/flashcards/${sessionId}`)
}

export async function generateFlashcards(sessionId: string, signal?: AbortSignal): Promise<{ cards: Flashcard[] }> {
  return resolveGenerated(await postJson(`/flashcards/generate/${sessionId}`, undefined, signal), signal)
}

export function rateFlashcard(cardId: string, sessionId: string, mastery: number): Promise<{ next_review: string }> {
  return postJson('/flashcards/rate', { card_id: cardId, session_id: sessionId, mastery })
}

export function getQuiz(sessionId: string): Promise<Quiz> {
  return request(`/quiz/${sessionId}`)
}

export async function generateQuiz(
  sessionId: string,
  options: { difficulty: string; count: number },
  signal?: AbortSignal,
): Promise<Quiz> {
  return resolveGenerated(await postJson(`/quiz/generate/${sessionId}`, options, signal), signal)
}

/** SEC-08: the server looks up the question and rubric by id; the client only sends the answer. */
export function gradeAnswer(sessionId: string, questionId: string, userAnswer: string): Promise<GradeResult> {
  return postJson('/quiz/grade', { session_id: sessionId, question_id: questionId, user_answer: userAnswer })
}

export function getNotes(sessionId: string): Promise<NotesResponse> {
  return request(`/notes/${sessionId}`)
}

export async function generateNotes(sessionId: string, signal?: AbortSignal): Promise<NotesResponse> {
  return resolveGenerated(await postJson(`/notes/generate/${sessionId}`, undefined, signal), signal)
}

export function getSessions(): Promise<{ sessions: Session[] }> {
  return request('/sessions')
}

export function deleteSession(sessionId: string): Promise<{ deleted: boolean }> {
  return request(`/sessions/${sessionId}`, { method: 'DELETE' })
}

/** PRIV-01: erase every session, message, index and progress record for the current user. */
export function deleteAllMyData(): Promise<{ deleted_sessions: number }> {
  return request('/account/data', { method: 'DELETE' })
}

export function getFact(sessionId: string): Promise<{ fact: string }> {
  return request(`/fact/${sessionId}`)
}

export function getProgress(sessionId: string): Promise<{ quiz_avg: number; mastery_pct: number }> {
  return request(`/progress/${sessionId}`)
}

export function errorMessage(err: unknown, fallback = 'Something went wrong'): string {
  if (err instanceof Error && err.message) return err.message
  if (err && typeof err === 'object' && 'message' in err && typeof err.message === 'string') return err.message
  return fallback
}
