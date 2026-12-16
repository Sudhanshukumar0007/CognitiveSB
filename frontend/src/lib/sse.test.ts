import { describe, expect, it } from 'vitest'
import { SSEParser } from './sse'

describe('SSEParser', () => {
  it('parses tokens, citations and done across arbitrary chunk boundaries', () => {
    const stream =
      'data: {"token": "Hel", "done": false}\n\n' +
      'data: {"token": "lo {x}", "done": false}\n\n' +
      'event: citations\ndata: [{"text": "src", "page": 2}]\n\n' +
      'data: {"token": "", "done": true}\n\n'
    const parser = new SSEParser()
    const events = []
    // Split into 7-byte pieces to simulate network chunking mid-line.
    for (let i = 0; i < stream.length; i += 7) events.push(...parser.push(stream.slice(i, i + 7)))
    events.push(...parser.flush())
    expect(events).toEqual([
      { kind: 'token', token: 'Hel' },
      { kind: 'token', token: 'lo {x}' },
      { kind: 'citations', data: [{ text: 'src', page: 2 }] },
      { kind: 'done' },
    ])
  })

  it('resets the event type after a blank line', () => {
    const parser = new SSEParser()
    const events = parser.push('event: citations\ndata: []\n\ndata: {"token": "t", "done": false}\n\n')
    expect(events).toEqual([{ kind: 'citations', data: [] }, { kind: 'token', token: 't' }])
  })

  it('surfaces server errors and malformed data', () => {
    const parser = new SSEParser()
    expect(parser.push('data: {"error": "boom", "done": true}\n')).toEqual([{ kind: 'error', message: 'boom' }])
    expect(parser.push('data: not-json\n')[0].kind).toBe('error')
  })

  it('handles CRLF line endings', () => {
    const parser = new SSEParser()
    expect(parser.push('data: {"token": "a", "done": false}\r\n\r\n')).toEqual([{ kind: 'token', token: 'a' }])
  })
})
