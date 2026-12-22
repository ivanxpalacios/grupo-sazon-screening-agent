// The whole app rendered with a fake Sazi, used as a candidate would. The fake only exists here:
// the real app always talks to the Python server.
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import App from './App'
import type { CandidateMessage, ErrorReply, Sazi, SaziReply, StartReply } from './sazi'

const GREETING = "Hi! I'm Sazi, Grupo Sazón's virtual hiring assistant. What's your full name?"

/** Answers with the replies each test gives it; a reply can be held back to see the wait. */
class FakeSazi implements Sazi {
  sent: CandidateMessage[] = []
  private replies: SaziReply[]
  private held: (() => void) | null = null
  private failHeld: ((error: ErrorReply) => void) | null = null

  constructor(...replies: SaziReply[]) {
    this.replies = replies
  }

  startFails = false

  async start(): Promise<StartReply> {
    if (this.startFails) throw { error: 'model_failed' } satisfies ErrorReply
    return { conversation_id: 'conversation-1', message: GREETING, quick_replies: [], end: null }
  }

  send(message: CandidateMessage): Promise<SaziReply> {
    this.sent.push(message)
    const reply = this.replies.shift()
    if (reply === undefined) throw new Error('The test gave no reply for this message.')
    return new Promise((resolve, reject) => {
      this.held = () => resolve(reply)
      this.failHeld = reject
    })
  }

  /** Makes the reply to the last message fail as the server would. */
  fail(error: ErrorReply): void {
    this.failHeld?.(error)
  }

  /** Lets the reply to the last message arrive. */
  reply(): void {
    this.held?.()
    this.held = null
  }
}

function sazi(message: string): SaziReply {
  return { message, quick_replies: [], end: null }
}

async function openChat(fake: FakeSazi) {
  const user = userEvent.setup()
  render(<App sazi={fake} />)
  await user.click(screen.getByRole('button', { name: 'Apply now' }))
  return user
}

function conversation() {
  return within(screen.getByRole('list', { name: 'Conversation' }))
}

describe('the chat with Sazi', () => {
  it('opens from Apply now with the greeting as the first message', async () => {
    await openChat(new FakeSazi())

    const messages = await conversation().findAllByRole('listitem')
    expect(messages).toHaveLength(1)
    expect(messages[0]).toHaveTextContent(GREETING)
  })

  it("shows the candidate's message, the wait and then Sazi's reply", async () => {
    const fake = new FakeSazi(sazi('Thanks, Mario! Do you have a valid driver’s license?'))
    const user = await openChat(fake)
    await conversation().findByText(GREETING)

    await user.type(screen.getByPlaceholderText('Type your answer…'), 'Mario López')
    await user.click(screen.getByRole('button', { name: 'Send' }))

    expect(conversation().getByText('Mario López')).toBeInTheDocument()
    expect(conversation().getByRole('status', { name: 'Sazi is typing' })).toBeInTheDocument()
    expect(screen.getByPlaceholderText('Type your answer…')).toHaveValue('')
    await user.type(screen.getByPlaceholderText('Type your answer…'), 'and')
    expect(screen.getByPlaceholderText('Type your answer…')).toHaveValue('and')
    expect(screen.getByRole('button', { name: 'Send' })).toBeDisabled()

    fake.reply()

    expect(
      await conversation().findByText('Thanks, Mario! Do you have a valid driver’s license?'),
    ).toBeInTheDocument()
    expect(conversation().queryByRole('status')).not.toBeInTheDocument()
    expect(conversation().getAllByRole('listitem')).toHaveLength(3)
    // What the candidate typed during the wait is still there, ready to send.
    expect(screen.getByPlaceholderText('Type your answer…')).toHaveValue('and')
    expect(screen.getByRole('button', { name: 'Send' })).toBeEnabled()
  })

  it('sends with Enter, and Shift+Enter starts a new line', async () => {
    const fake = new FakeSazi(sazi('Thanks!'))
    const user = await openChat(fake)
    const field = await screen.findByPlaceholderText('Type your answer…')

    await user.type(field, '2 years with Rappi{Shift>}{Enter}{/Shift}1 with DiDi{Enter}')

    expect(fake.sent.map((m) => m.text)).toEqual(['2 years with Rappi\n1 with DiDi'])
    expect(field).toHaveValue('')
  })

  it('goes back to the job page with the ← arrow', async () => {
    const user = await openChat(new FakeSazi())
    await conversation().findByText(GREETING)

    await user.click(screen.getByRole('button', { name: 'Back to the job' }))

    expect(screen.getByRole('button', { name: 'Apply now' })).toBeInTheDocument()
    expect(screen.queryByRole('list', { name: 'Conversation' })).not.toBeInTheDocument()
  })

  it('shows «Sazi is typing…» in the header while Sazi replies', async () => {
    const fake = new FakeSazi(sazi('Do you have a valid driver’s license?'))
    const user = await openChat(fake)
    const header = screen.getByRole('banner')
    expect(within(header).getByText('Sazi')).toBeInTheDocument()
    await within(header).findByText('Grupo Sazón · Delivery Driver application')

    await user.type(screen.getByPlaceholderText('Type your answer…'), 'Mario López')
    await user.click(screen.getByRole('button', { name: 'Send' }))

    expect(within(header).getByText('Sazi is typing…')).toBeInTheDocument()
    expect(within(header).queryByText('Grupo Sazón · Delivery Driver application')).not.toBeInTheDocument()

    fake.reply()

    expect(
      await within(header).findByText('Grupo Sazón · Delivery Driver application'),
    ).toBeInTheDocument()
    expect(within(header).queryByText('Sazi is typing…')).not.toBeInTheDocument()
  })

  it('numbers the candidate messages 1, 2, 3… in the conversation Sazi started', async () => {
    const fake = new FakeSazi(sazi('Last name?'), sazi('License?'), sazi('Where do you live?'))
    const user = await openChat(fake)

    for (const text of ['Mario', 'López', 'yes']) {
      await user.type(await screen.findByPlaceholderText('Type your answer…'), text)
      await user.click(screen.getByRole('button', { name: 'Send' }))
      fake.reply()
      await waitFor(() => expect(conversation().queryByRole('status')).not.toBeInTheDocument())
    }

    expect(fake.sent).toEqual([
      { conversation_id: 'conversation-1', message_number: 1, text: 'Mario' },
      { conversation_id: 'conversation-1', message_number: 2, text: 'López' },
      { conversation_id: 'conversation-1', message_number: 3, text: 'yes' },
    ])
    expect(conversation().getByText('Where do you live?')).toBeInTheDocument()
  })

  it('takes the answer field away when Sazi ends the conversation', async () => {
    const closing = 'Thanks, Mario! Your application has been sent.'
    const fake = new FakeSazi({ message: closing, quick_replies: [], end: 'application_created' })
    const user = await openChat(fake)

    await user.type(await screen.findByPlaceholderText('Type your answer…'), 'yes')
    await user.click(screen.getByRole('button', { name: 'Send' }))
    fake.reply()

    expect(await conversation().findByText(closing)).toBeInTheDocument()
    expect(screen.queryByPlaceholderText('Type your answer…')).not.toBeInTheDocument()
  })

  it('says so when Sazi could not reply, and the next message takes the unanswered number', async () => {
    const fake = new FakeSazi(sazi('never arrives'), sazi('Do you have a license?'))
    const user = await openChat(fake)

    await user.type(await screen.findByPlaceholderText('Type your answer…'), 'Mario López')
    await user.click(screen.getByRole('button', { name: 'Send' }))
    fake.fail({ error: 'model_failed' })

    expect(await screen.findByRole('alert')).toHaveTextContent("Sazi couldn't reply.")
    expect(conversation().queryByRole('status')).not.toBeInTheDocument()
    expect(conversation().getByText('Mario López')).toBeInTheDocument()
    await user.type(screen.getByPlaceholderText('Type your answer…'), 'Mario López')
    await user.click(screen.getByRole('button', { name: 'Send' }))
    fake.reply()

    expect(await conversation().findByText('Do you have a license?')).toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    // The failed number was never answered, so the next message takes it.
    expect(fake.sent.map((m) => m.message_number)).toEqual([1, 1])
  })

  it('offers no answer field when the conversation could not be created', async () => {
    const fake = new FakeSazi()
    fake.startFails = true
    await openChat(fake)

    expect(await screen.findByRole('alert')).toHaveTextContent("Sazi couldn't reply.")
    expect(screen.queryByPlaceholderText('Type your answer…')).not.toBeInTheDocument()
  })
})
