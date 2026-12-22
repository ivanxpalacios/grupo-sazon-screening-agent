import { useEffect, useRef, useState, type FormEvent } from 'react'

import { Bowl } from './brand/Bowl'
import './Chat.css'
import MessageList, { type Message } from './MessageList'
import type { End, Sazi, StartReply } from './sazi'

/** The chat keeps only this, in the browser's memory: reloading or leaving loses it. */
type Conversation = {
  id: string
  messages: Message[]
  nextNumber: number // message_number of the candidate's next message: 1, 2, 3…
  end: End | null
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
  const body = useRef<HTMLElement>(null)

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

  async function send(event: FormEvent) {
    event.preventDefault()
    const message = text.trim()
    if (conversation === null || waiting || message === '') return
    const number = conversation.nextNumber
    setConversation({
      ...conversation,
      messages: [...conversation.messages, { from: 'candidate', text: message }],
    })
    setText('')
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
      <header className="chat-head">
        {/* For now it leaves without asking; «Cierres y salir del chat» (#55) adds the question. */}
        <button type="button" className="chat-back" aria-label="Back to the job" onClick={onBack}>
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
      <main className="chat-body" ref={body}>
        <p className="chat-day">Today</p>
        <MessageList messages={conversation?.messages ?? []} waiting={waiting} />
        {failed && (
          <p className="chat-error" role="alert">
            Sazi couldn't reply.
          </p>
        )}
      </main>
      <footer className="chat-foot">
        {conversation !== null && conversation.end === null && (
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
    </div>
  )
}
