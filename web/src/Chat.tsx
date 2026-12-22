import { useEffect, useRef, useState, type FormEvent } from 'react'

import { Bowl } from './brand/Bowl'
import './Chat.css'
import MessageList, { type Message } from './MessageList'
import QuickReplies from './QuickReplies'
import type { End, Sazi, StartReply } from './sazi'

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
  const [failed, setFailed] = useState(false)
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
  }, [messageCount, waiting, failed])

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
        setFailed(true)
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
    if (conversation === null || waiting || message === '') return
    setText('')
    void say(message)
  }

  /** Sends what the candidate typed or the text of the button pressed, the same way for both. */
  async function say(message: string) {
    if (conversation === null || waiting) return
    const number = conversation.nextNumber
    setConversation({
      ...conversation,
      messages: [...conversation.messages, { from: 'candidate', text: message }],
      quickReplies: [],
    })
    setWaiting(true)
    setFailed(false)
    try {
      const reply = await sazi.send({
        conversation_id: conversation.id,
        message_number: number,
        text: message,
      })
      // Only an answered number is used up: after a failure the next message takes it again.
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
    } catch {
      setFailed(true)
    } finally {
      setWaiting(false)
    }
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
        {!waiting && <QuickReplies replies={conversation?.quickReplies ?? []} onPress={say} />}
        {failed && (
          <p className="chat-error" role="alert">
            Sazi couldn't reply.
          </p>
        )}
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
              disabled={waiting || text.trim() === ''}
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
