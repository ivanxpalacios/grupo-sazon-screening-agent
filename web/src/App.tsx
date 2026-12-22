import { useState } from 'react'

import Chat from './Chat'
import type { Sazi, StartReply } from './sazi'

/** Two screens: the job page and the chat with Sazi. */
export default function App({ sazi }: { sazi: Sazi }) {
  // The conversation being created, or null on the job page. Started on the click, not when the
  // chat mounts, so that React's development double mount doesn't create two conversations.
  const [started, setStarted] = useState<Promise<StartReply> | null>(null)

  if (started !== null) return <Chat sazi={sazi} started={started} />
  return (
    <main>
      <h1>Delivery Driver · Grupo Sazón</h1>
      <button type="button" onClick={() => setStarted(sazi.start())}>
        Apply now
      </button>
    </main>
  )
}
