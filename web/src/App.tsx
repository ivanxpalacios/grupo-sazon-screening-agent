import { useState } from 'react'

import type { LoadApplications } from './applications'
import Chat from './Chat'
import JobPage from './JobPage'
import RecruitersPage from './RecruitersPage'
import type { Sazi, StartReply } from './sazi'

type Props = {
  sazi: Sazi
  loadApplications: LoadApplications
  /** The address's path: /recruiters opens the recruiters' screen, any other the job page. */
  path: string
}

/** The recruiters' screen at /recruiters; elsewhere two screens, the job page and the chat. */
export default function App({ sazi, loadApplications, path }: Props) {
  if (path === '/recruiters') return <RecruitersPage load={loadApplications} />
  return <Candidate sazi={sazi} />
}

function Candidate({ sazi }: { sazi: Sazi }) {
  // The conversation being created, or null on the job page. Started on the click, not when the
  // chat mounts, so that React's development double mount doesn't create two conversations.
  const [started, setStarted] = useState<Promise<StartReply> | null>(null)

  if (started !== null) {
    return <Chat sazi={sazi} started={started} onBack={() => setStarted(null)} />
  }
  return <JobPage onApply={() => setStarted(sazi.start())} />
}
