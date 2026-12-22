import { useEffect, useState, type FormEvent } from 'react'

import type { End, Sazi, StartReply } from './sazi'

type Message = { from: 'sazi' | 'candidate'; text: string }

/** The chat keeps only this, in the browser's memory: reloading or leaving loses it. */
type Conversation = {
  id: string
  messages: Message[]
  nextNumber: number // message_number of the candidate's next message: 1, 2, 3…
  end: End | null
}

export default function Chat({ sazi, started }: { sazi: Sazi; started: Promise<StartReply> }) {
  const [conversation, setConversation] = useState<Conversation | null>(null)
  const [waiting, setWaiting] = useState(true)
  const [failed, setFailed] = useState(false)
  const [text, setText] = useState('')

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
    <main>
      <ol aria-label="Conversation">
        {conversation?.messages.map((m, i) => (
          <li key={i}>
            <strong>{m.from === 'sazi' ? 'Sazi' : 'You'}</strong>
            {/* pre-line: the summary comes as lines separated by \n. */}
            <p style={{ whiteSpace: 'pre-line' }}>{m.text}</p>
          </li>
        ))}
        {waiting && (
          <li role="status" aria-label="Sazi is typing">
            …
          </li>
        )}
      </ol>
      {failed && <p role="alert">Sazi couldn't reply.</p>}
      {conversation !== null && conversation.end === null && (
        <form onSubmit={send}>
          <input
            aria-label="Your answer"
            placeholder="Type your answer…"
            value={text}
            onChange={(e) => setText(e.target.value)}
          />
          <button type="submit" disabled={waiting || text.trim() === ''}>
            Send
          </button>
        </form>
      )}
    </main>
  )
}
