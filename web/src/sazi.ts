// The only way the chat talks to the Python server (src/sazi/server.py). The shapes are the
// contract of spec #49, «Forma de los mensajes entre el chat y Python», in snake_case as in Python.

export type End = 'application_created' | 'closed_no_license' | 'closed_withdrawal'

export type SaziReply = {
  message: string // Sazi's text
  quick_replies: string[] // button texts, already in the conversation's language; [] if none
  end: End | null // null while the conversation goes on
}

export type StartReply = SaziReply & { conversation_id: string }

export type CandidateMessage = {
  conversation_id: string
  message_number: number // 1, 2, 3…; «Try again» sends the same number and text again
  text: string // typed, or the visible text of the button pressed
}

export type ErrorReply = {
  error: 'model_failed' | 'busy' | 'conversation_not_found' | 'message_out_of_order'
}

export interface Sazi {
  start(): Promise<StartReply>
  send(message: CandidateMessage): Promise<SaziReply> // on failure, rejects with an ErrorReply
}

const TIME_LIMIT_MS = 60_000

/**
 * The real Sazi: the Python server behind Vite's /api proxy. Turns HTTP errors into ErrorReply;
 * a network error or the 60 s time limit count as model_failed. Checked by hand, not by tests.
 */
export function httpSazi(base = '/api'): Sazi {
  async function post<T>(path: string, body?: unknown): Promise<T> {
    let response: Response
    let reply: unknown
    try {
      response = await fetch(base + path, {
        method: 'POST',
        headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
        body: body === undefined ? undefined : JSON.stringify(body),
        signal: AbortSignal.timeout(TIME_LIMIT_MS),
      })
      reply = await response.json()
    } catch {
      // No connection, the time limit, or a body that isn't JSON (a proxy error page, say).
      throw modelFailed
    }
    if (response.ok) return reply as T
    throw errorReply(reply)
  }

  return {
    start: () => post<StartReply>('/conversations'),
    send: (message) =>
      post<SaziReply>(
        `/conversations/${encodeURIComponent(message.conversation_id)}/messages`,
        message,
      ),
  }
}

const modelFailed: ErrorReply = { error: 'model_failed' }
const ERRORS: ErrorReply['error'][] = [
  'model_failed',
  'busy',
  'conversation_not_found',
  'message_out_of_order',
]

/** The server's {"error": kind}; any other body is model_failed. */
function errorReply(body: unknown): ErrorReply {
  const kind = (body as { error?: unknown } | null)?.error
  return ERRORS.includes(kind as ErrorReply['error'])
    ? { error: kind as ErrorReply['error'] }
    : modelFailed
}
