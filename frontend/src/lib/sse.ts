/**
 * Incremental parser for the chat Server-Sent Events stream.
 *
 * Kept free of DOM/network code so it can be unit-tested. Feed it decoded text
 * chunks as they arrive; it buffers partial lines and emits complete events.
 */
export type SSEEvent =
  | { kind: 'token'; token: string }
  | { kind: 'done' }
  | { kind: 'error'; message: string }
  | { kind: 'citations'; data: unknown[] }

export class SSEParser {
  private buffer = ''
  private eventType = 'message'

  push(chunk: string): SSEEvent[] {
    this.buffer += chunk
    const lines = this.buffer.split('\n')
    this.buffer = lines.pop() ?? ''
    return lines.flatMap(line => this.processLine(line.replace(/\r$/, '')))
  }

  flush(): SSEEvent[] {
    const rest = this.buffer
    this.buffer = ''
    return rest.trim() ? this.processLine(rest) : []
  }

  private processLine(line: string): SSEEvent[] {
    if (line.startsWith('event: ')) {
      this.eventType = line.slice(7).trim()
      return []
    }
    if (line === '') {
      this.eventType = 'message'
      return []
    }
    if (!line.startsWith('data: ')) return []

    let data: unknown
    try {
      data = JSON.parse(line.slice(6))
    } catch {
      return [{ kind: 'error', message: 'Received a malformed response from the server' }]
    }

    if (this.eventType === 'citations') {
      return [{ kind: 'citations', data: Array.isArray(data) ? data : [] }]
    }
    const payload = data as { token?: string; done?: boolean; error?: unknown }
    if (payload.error) {
      return [{ kind: 'error', message: typeof payload.error === 'string' ? payload.error : 'Chat error' }]
    }
    if (payload.done) return [{ kind: 'done' }]
    if (payload.token) return [{ kind: 'token', token: payload.token }]
    return []
  }
}
