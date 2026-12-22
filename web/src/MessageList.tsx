import { Bowl } from './brand/Bowl'

export type Message = { from: 'sazi' | 'candidate'; text: string }

/** Sazi's small avatar, or the same gap without it so the bubbles of a series line up. */
function Avatar({ shown }: { shown: boolean }) {
  if (!shown) return <span className="avatar avatar-small avatar-gap" />
  return (
    <span className="avatar avatar-small" data-testid="sazi-avatar">
      <Bowl size={16} />
    </span>
  )
}

/**
 * The bubbles, oldest first, and Sazi's typing dots while a reply is on its way. Sazi's small
 * avatar goes only on the last bubble of each series of Sazi bubbles.
 */
export default function MessageList({
  messages,
  waiting,
}: {
  messages: Message[]
  waiting: boolean
}) {
  return (
    <ol className="messages" aria-label="Conversation">
      {messages.map((m, i) => (
        <li key={i} className={`message from-${m.from}`}>
          <span className="visually-hidden">{m.from === 'sazi' ? 'Sazi:' : 'You:'}</span>
          {m.from === 'sazi' && <Avatar shown={messages[i + 1]?.from !== 'sazi'} />}
          <p className="bubble">{m.text}</p>
        </li>
      ))}
      {waiting && (
        <li className="message from-sazi" role="status" aria-label="Sazi is typing">
          <Avatar shown />
          <p className="bubble">
            <span className="dots">
              <i />
              <i />
              <i />
            </span>
          </p>
        </li>
      )}
    </ol>
  )
}
