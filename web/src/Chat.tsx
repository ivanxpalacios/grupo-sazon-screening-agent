import { useEffect, useRef, useState, type FormEvent } from 'react'

import { Bowl } from './brand/Bowl'
import './Chat.css'
import MessageList, { type Message } from './MessageList'
import QuickReplies from './QuickReplies'
import type { End, ErrorReply, Sazi, StartReply } from './sazi'

/** After this long without a reply the chat says it is taking longer than usual. */
const SLOW_NOTICE_MS = 20_000
/** After this long without a reply the chat gives up and offers Try again (model_failed). */
const TIME_LIMIT_MS = 60_000

/**
 * Why Sazi couldn't reply: «retry» offers Try again; «gone» offers Back to the job, because
 * there is no conversation to retry (it was never created, or the server no longer has it).
 */
type Failure = 'retry' | 'gone'

/** The chat keeps only this, in the browser's memory: reloading or leaving loses it. */
type Conversation = {
  id: string
  messages: Message[]
  nextNumber: number // message_number of the candidate's next message: 1, 2, 3…
  end: End | null
  quickReplies: string[] // the buttons under Sazi's last message; gone once the candidate answers
}

export default function Chat({
  sazi,
  started,
  onBack,
}: {
  sazi: Sazi
  started: Promise<StartReply>
  onBack: () => void
}) {
  const [conversation, setConversation] = useState<Conversation | null>(null)
  const [waiting, setWaiting] = useState(true)
  const [failed, setFailed] = useState<Failure | null>(null)
  const [slow, setSlow] = useState(false)
  // The candidate's message still without a reply, numbered conversation.nextNumber: Try again
  // sends it again. Null once Sazi answers it.
  const [unanswered, setUnanswered] = useState<string | null>(null)
  // The timers of the reply on its way, cleared when it arrives or the chat closes.
  const timers = useRef<number[]>([])
  // Which try is still listening for its reply. A try that gave up (the time limit, leaving
  // the chat) no longer matches, so a reply that comes after that is ignored.
  const currentTry = useRef(0)
  const [text, setText] = useState('')
  const [askingToLeave, setAskingToLeave] = useState(false)
  const body = useRef<HTMLElement>(null)
  const backArrow = useRef<HTMLButtonElement>(null)
  const ended = conversation?.end != null

  // The chat follows the conversation down to its last message.
  const messageCount = conversation?.messages.length ?? 0
  useEffect(() => {
    const element = body.current
    if (element !== null) element.scrollTop = element.scrollHeight
  }, [messageCount, waiting, slow, failed])

  function clearTimers() {
    timers.current.forEach((t) => window.clearTimeout(t))
    timers.current = []
  }
  useEffect(
    () => () => {
      currentTry.current += 1
      clearTimers()
    },
    [],
  )

  useEffect(() => {
    let current = true
    started.then(
      (reply) => {
        if (!current) return
        setConversation({
          id: reply.conversation_id,
          messages: [{ from: 'sazi', text: reply.message }],
          nextNumber: 1,
          end: reply.end,
          quickReplies: reply.quick_replies,
        })
        setWaiting(false)
      },
      () => {
        if (!current) return
        setWaiting(false)
        setFailed('gone')
      },
    )
    return () => {
      current = false
    }
  }, [started])

  // Only asks when there is something to lose: after the candidate's first answer and before
  // the conversation ends.
  function back() {
    const answered = conversation?.messages.some((m) => m.from === 'candidate') ?? false
    if (answered && !ended) setAskingToLeave(true)
    else onBack()
  }

  function stay() {
    setAskingToLeave(false)
    backArrow.current?.focus()
  }

  function send(event: FormEvent) {
    event.preventDefault()
    const message = text.trim()
    if (message === '' || !say(message)) return
    setText('')
  }

  /**
   * Sends what the candidate typed or the text of the button pressed, the same way for both.
   * False when it can't be sent yet: Sazi is replying, or the last message waits for Try again.
   */
  function say(message: string): boolean {
    if (conversation === null || waiting || unanswered !== null) return false
    setConversation({
      ...conversation,
      messages: [...conversation.messages, { from: 'candidate', text: message }],
      quickReplies: [],
    })
    setUnanswered(message)
    sendUnanswered(conversation, message)
    return true
  }

  /** Sends the unanswered message, the first time or again with Try again: same number. */
  function sendUnanswered(conversation: Conversation, message: string) {
    const number = conversation.nextNumber
    const thisTry = ++currentTry.current
    // Stops waiting, with a failure or none; false if this try had already given up.
    const stopWaiting = (failure: Failure | null) => {
      if (thisTry !== currentTry.current) return false
      currentTry.current += 1
      clearTimers()
      setWaiting(false)
      setSlow(false)
      setFailed(failure)
      return true
    }
    setWaiting(true)
    setFailed(null)
    clearTimers()
    timers.current.push(
      window.setTimeout(() => setSlow(true), SLOW_NOTICE_MS),
      window.setTimeout(() => stopWaiting('retry'), TIME_LIMIT_MS),
    )
    sazi.send({ conversation_id: conversation.id, message_number: number, text: message }).then(
      (reply) => {
        if (!stopWaiting(null)) return
        setUnanswered(null)
        // Only an answered number is used up.
        setConversation(
          (c) =>
            c && {
              ...c,
              messages: [...c.messages, { from: 'sazi', text: reply.message }],
              nextNumber: number + 1,
              end: reply.end,
              quickReplies: reply.quick_replies,
            },
        )
      },
      (error: unknown) => {
        const kind = (error as Partial<ErrorReply> | null)?.error
        stopWaiting(kind === 'conversation_not_found' ? 'gone' : 'retry')
      },
    )
  }

  function tryAgain() {
    if (conversation !== null && unanswered !== null) sendUnanswered(conversation, unanswered)
  }

  return (
    <div className="chat">
      {/* While the question is open, the chat behind it can't be reached, not even with Tab. */}
      <header className="chat-head" inert={askingToLeave}>
        <button
          type="button"
          className="chat-back"
          aria-label="Back"
          ref={backArrow}
          onClick={back}
        >
          ←
        </button>
        <span className="avatar">
          <Bowl size={22} />
        </span>
        <div>
          <h1 className="chat-name">Sazi</h1>
          <p className="chat-subtitle">
            {waiting ? 'Sazi is typing…' : 'Grupo Sazón · Delivery Driver application'}
          </p>
        </div>
      </header>
      <main className="chat-body" ref={body} inert={askingToLeave}>
        <p className="chat-day">Today</p>
        <MessageList messages={conversation?.messages ?? []} waiting={waiting} />
        {waiting && slow && <p className="chat-slow">This is taking a little longer than usual…</p>}
        {failed !== null && (
          <div className="chat-error" role="alert">
            {failed === 'retry' ? (
              <>
                <p>Sazi couldn't reply. Your message wasn't lost.</p>
                <button type="button" onClick={tryAgain}>
                  ↻ Try again
                </button>
              </>
            ) : (
              <>
                <p>Sazi couldn't reply.</p>
                <button type="button" onClick={onBack}>
                  Back to the job
                </button>
              </>
            )}
          </div>
        )}
        {!waiting && <QuickReplies replies={conversation?.quickReplies ?? []} onPress={say} />}
      </main>
      <footer className="chat-foot" inert={askingToLeave}>
        {ended && (
          // The three endings look the same: Sazi's last message stays above, and this bar
          // takes the answer field's place.
          <div className="chat-ended">
            <p>This conversation has ended.</p>
            <button type="button" className="chat-ended-back" onClick={onBack}>
              Back to the job
            </button>
          </div>
        )}
        {conversation !== null && !ended && (
          <form className="composer" onSubmit={send}>
            <textarea
              aria-label="Your answer"
              placeholder="Type your answer…"
              rows={1}
              value={text}
              onChange={(e) => setText(e.target.value)}
              onKeyDown={(e) => {
                // Enter sends, as in a messaging app; Shift+Enter starts a new line.
                if (e.key !== 'Enter' || e.shiftKey || e.nativeEvent.isComposing) return
                e.preventDefault()
                e.currentTarget.form?.requestSubmit()
              }}
            />
            <button
              type="submit"
              className="composer-send"
              aria-label="Send"
              disabled={waiting || unanswered !== null || text.trim() === ''}
            >
              <svg width="20" height="20" viewBox="0 0 24 24" aria-hidden="true">
                <path d="M3 20l18-8L3 4v6l12 2-12 2z" fill="currentColor" />
              </svg>
            </button>
          </form>
        )}
      </footer>
      {askingToLeave && <LeaveDialog onStay={stay} onLeave={onBack} />}
    </div>
  )
}

/** The page's own question before leaving mid-conversation; not the browser's confirm(). */
function LeaveDialog({ onStay, onLeave }: { onStay: () => void; onLeave: () => void }) {
  const stay = useRef<HTMLButtonElement>(null)
  useEffect(() => stay.current?.focus(), [])

  return (
    <div className="leave-backdrop">
      <div
        className="leave-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="leave-question"
        onKeyDown={(e) => {
          if (e.key === 'Escape') onStay()
        }}
      >
        <p id="leave-question">
          Leave the chat? Your answers won't be saved. You can apply again anytime.
        </p>
        <div className="leave-actions">
          <button type="button" className="leave-stay" ref={stay} onClick={onStay}>
            Stay
          </button>
          <button type="button" className="leave-confirm" onClick={onLeave}>
            Leave
          </button>
        </div>
      </div>
    </div>
  )
}
