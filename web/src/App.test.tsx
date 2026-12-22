// The whole app rendered with a fake Sazi, used as a candidate would. The fake only exists here:
// the real app always talks to the Python server.
import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import App from './App'
import type { LoadApplications } from './applications'
import type { CandidateMessage, ErrorReply, Sazi, SaziReply, StartReply } from './sazi'

/** The candidate's screens never load the applications. */
const noApplications: LoadApplications = () => new Promise(() => {})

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
  started = 0

  async start(): Promise<StartReply> {
    if (this.startFails) throw { error: 'model_failed' } satisfies ErrorReply
    this.started += 1
    return {
      conversation_id: `conversation-${this.started}`,
      message: GREETING,
      quick_replies: [],
      end: null,
    }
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

function sazi(message: string, quick_replies: string[] = []): SaziReply {
  return { message, quick_replies, end: null }
}

async function openChat(fake: FakeSazi, options?: Parameters<typeof userEvent.setup>[0]) {
  const user = userEvent.setup(options)
  render(<App sazi={fake} loadApplications={noApplications} path="/" />)
  await user.click(screen.getByRole('button', { name: 'Apply now' }))
  return user
}

/** Sends a message and lets Sazi's reply arrive. */
async function answer(user: ReturnType<typeof userEvent.setup>, fake: FakeSazi, text: string) {
  await user.type(await screen.findByPlaceholderText('Type your answer…'), text)
  await user.click(screen.getByRole('button', { name: 'Send' }))
  fake.reply()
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

  it('goes back with the ← arrow without asking before the first answer', async () => {
    const user = await openChat(new FakeSazi())
    await conversation().findByText(GREETING)

    await user.click(screen.getByRole('button', { name: 'Back' }))

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Apply now' })).toBeInTheDocument()
    expect(screen.queryByRole('list', { name: 'Conversation' })).not.toBeInTheDocument()
  })

  it('asks before leaving mid-conversation; Stay leaves everything as it was', async () => {
    const fake = new FakeSazi(sazi('Do you have a valid driver’s license?'))
    const user = await openChat(fake)
    await answer(user, fake, 'Mario López')
    await conversation().findByText('Do you have a valid driver’s license?')
    await user.type(screen.getByPlaceholderText('Type your answer…'), 'ye')

    await user.click(screen.getByRole('button', { name: 'Back' }))

    const dialog = screen.getByRole('dialog')
    expect(dialog).toHaveTextContent(
      "Leave the chat? Your answers won't be saved. You can apply again anytime.",
    )
    await user.click(within(dialog).getByRole('button', { name: 'Stay' }))

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(conversation().getAllByRole('listitem')).toHaveLength(3)
    expect(screen.getByPlaceholderText('Type your answer…')).toHaveValue('ye')
  })

  it('asks before leaving mid-conversation; Leave goes back to the job page', async () => {
    const fake = new FakeSazi(sazi('Do you have a valid driver’s license?'))
    const user = await openChat(fake)
    await user.type(await screen.findByPlaceholderText('Type your answer…'), 'Mario López')
    await user.click(screen.getByRole('button', { name: 'Send' }))

    // Even while Sazi is still replying.
    await user.click(screen.getByRole('button', { name: 'Back' }))
    await user.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Leave' }))

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Apply now' })).toBeInTheDocument()
    expect(screen.queryByRole('list', { name: 'Conversation' })).not.toBeInTheDocument()
  })

  it('goes back with the ← arrow without asking after the conversation ended', async () => {
    const fake = new FakeSazi({ message: 'Bye!', quick_replies: [], end: 'closed_withdrawal' })
    const user = await openChat(fake)
    await answer(user, fake, 'stop')
    await screen.findByText('This conversation has ended.')

    await user.click(screen.getByRole('button', { name: 'Back' }))

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Apply now' })).toBeInTheDocument()
  })

  /** Apply now opens a conversation of its own: the greeting alone, numbered from 1 again. */
  async function expectNewConversation(user: ReturnType<typeof userEvent.setup>, fake: FakeSazi) {
    await user.click(screen.getByRole('button', { name: 'Apply now' }))

    const messages = await conversation().findAllByRole('listitem')
    expect(messages).toHaveLength(1)
    expect(messages[0]).toHaveTextContent(GREETING)
    expect(screen.getByPlaceholderText('Type your answer…')).toHaveValue('')
    await user.type(screen.getByPlaceholderText('Type your answer…'), 'Ana Ruiz')
    await user.click(screen.getByRole('button', { name: 'Send' }))
    expect(fake.sent.at(-1)).toEqual({
      conversation_id: 'conversation-2',
      message_number: 1,
      text: 'Ana Ruiz',
    })
  }

  it('opens a new conversation with Apply now after leaving mid-conversation', async () => {
    const fake = new FakeSazi(sazi('Do you have a valid driver’s license?'), sazi('unused'))
    const user = await openChat(fake)
    await answer(user, fake, 'Mario López')
    await conversation().findByText('Do you have a valid driver’s license?')
    await user.click(screen.getByRole('button', { name: 'Back' }))
    await user.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Leave' }))

    await expectNewConversation(user, fake)
  })

  it('opens a new conversation with Apply now after an ending', async () => {
    const fake = new FakeSazi(
      { message: 'Sorry, a license is required.', quick_replies: [], end: 'closed_no_license' },
      sazi('unused'),
    )
    const user = await openChat(fake)
    await answer(user, fake, 'no')
    const foot = screen.getByRole('contentinfo')
    await user.click(await within(foot).findByRole('button', { name: 'Back to the job' }))

    await expectNewConversation(user, fake)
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

  it.each(['application_created', 'closed_no_license', 'closed_withdrawal'] as const)(
    'replaces the answer field with the ended bar on %s, keeping Sazi\'s last message',
    async (end) => {
      const closing = 'Thanks, Mario! That is all for now.'
      const fake = new FakeSazi({ message: closing, quick_replies: [], end })
      const user = await openChat(fake)

      await answer(user, fake, 'yes')

      await conversation().findByText(closing)
      expect(conversation().getAllByRole('listitem').at(-1)).toHaveTextContent(closing)
      const foot = screen.getByRole('contentinfo')
      expect(within(foot).getByText('This conversation has ended.')).toBeInTheDocument()
      expect(within(foot).getByRole('button', { name: 'Back to the job' })).toBeInTheDocument()
      expect(screen.queryByPlaceholderText('Type your answer…')).not.toBeInTheDocument()
      expect(screen.queryByRole('button', { name: 'Send' })).not.toBeInTheDocument()

      await user.click(within(foot).getByRole('button', { name: 'Back to the job' }))
      expect(screen.getByRole('button', { name: 'Apply now' })).toBeInTheDocument()
    },
  )

  it('offers no answer field when the conversation could not be created', async () => {
    const fake = new FakeSazi()
    fake.startFails = true
    await openChat(fake)

    expect(await screen.findByRole('alert')).toHaveTextContent("Sazi couldn't reply.")
    expect(screen.queryByPlaceholderText('Type your answer…')).not.toBeInTheDocument()
  })
})

describe('waiting for Sazi and failures', () => {
  // Fake clocks, so the 20 s and 60 s go by without waiting.
  beforeEach(() => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
  })
  afterEach(() => {
    vi.useRealTimers()
  })

  async function openAndSend(fake: FakeSazi, text: string) {
    const user = await openChat(fake, { advanceTimers: vi.advanceTimersByTime })
    await user.type(await screen.findByPlaceholderText('Type your answer…'), text)
    await user.click(screen.getByRole('button', { name: 'Send' }))
    return user
  }

  function wait(ms: number) {
    act(() => vi.advanceTimersByTime(ms))
  }

  const SLOW = 'This is taking a little longer than usual…'

  it('says it is taking longer when 20 seconds go by without a reply', async () => {
    const fake = new FakeSazi(sazi('Do you have a license?'))
    await openAndSend(fake, 'Mario López')

    wait(19_000)
    expect(screen.queryByText(SLOW)).not.toBeInTheDocument()
    wait(1_000)
    expect(screen.getByText(SLOW)).toBeInTheDocument()
    expect(conversation().getByRole('status', { name: 'Sazi is typing' })).toBeInTheDocument()

    fake.reply()
    expect(await conversation().findByText('Do you have a license?')).toBeInTheDocument()
    expect(screen.queryByText(SLOW)).not.toBeInTheDocument()
  })

  const FAILED = "Sazi couldn't reply. Your message wasn't lost."

  it('gives up with Try again when 60 seconds go by without a reply', async () => {
    const fake = new FakeSazi(sazi('arrives too late'))
    await openAndSend(fake, 'Mario López')

    wait(59_000)
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    wait(1_000)
    expect(screen.getByRole('alert')).toHaveTextContent(FAILED)
    expect(screen.getByRole('button', { name: '↻ Try again' })).toBeInTheDocument()
    expect(conversation().queryByRole('status')).not.toBeInTheDocument()
    expect(screen.queryByText(SLOW)).not.toBeInTheDocument()

    // A reply that comes after the time limit is not shown: Try again asks for it.
    fake.reply()
    await act(async () => {})
    expect(conversation().queryByText('arrives too late')).not.toBeInTheDocument()
  })

  it('fails with Try again, which sends the same text and number without a second bubble', async () => {
    const fake = new FakeSazi(sazi('never arrives'), sazi('Do you have a license?'))
    const user = await openAndSend(fake, 'Mario López')

    fake.fail({ error: 'model_failed' })

    expect(await screen.findByRole('alert')).toHaveTextContent(FAILED)
    expect(conversation().queryByRole('status')).not.toBeInTheDocument()
    // The message waits for Try again: a new one can be written but not sent yet.
    await user.type(screen.getByPlaceholderText('Type your answer…'), 'hello?')
    expect(screen.getByRole('button', { name: 'Send' })).toBeDisabled()

    await user.click(screen.getByRole('button', { name: '↻ Try again' }))
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    expect(conversation().getByRole('status', { name: 'Sazi is typing' })).toBeInTheDocument()
    fake.reply()

    expect(await conversation().findByText('Do you have a license?')).toBeInTheDocument()
    expect(conversation().getAllByText('Mario López')).toHaveLength(1)
    expect(fake.sent).toEqual([
      { conversation_id: 'conversation-1', message_number: 1, text: 'Mario López' },
      { conversation_id: 'conversation-1', message_number: 1, text: 'Mario López' },
    ])
    expect(screen.getByPlaceholderText('Type your answer…')).toHaveValue('hello?')
    expect(screen.getByRole('button', { name: 'Send' })).toBeEnabled()
  })

  it('offers Try again after the time limit too, and the slow notice starts over', async () => {
    const fake = new FakeSazi(sazi('arrives too late'), sazi('Do you have a license?'))
    const user = await openAndSend(fake, 'Mario López')
    wait(60_000)

    await user.click(screen.getByRole('button', { name: '↻ Try again' }))
    wait(19_000)
    expect(screen.queryByText(SLOW)).not.toBeInTheDocument()
    wait(1_000)
    expect(screen.getByText(SLOW)).toBeInTheDocument()
    fake.reply()

    expect(await conversation().findByText('Do you have a license?')).toBeInTheDocument()
    expect(fake.sent.map((m) => m.message_number)).toEqual([1, 1])
  })

  it.each(['busy', 'message_out_of_order'] as const)('offers Try again on %s', async (error) => {
    const fake = new FakeSazi(sazi('never arrives'))
    await openAndSend(fake, 'Mario López')

    fake.fail({ error })

    expect(await screen.findByRole('alert')).toHaveTextContent(FAILED)
    expect(screen.getByRole('button', { name: '↻ Try again' })).toBeInTheDocument()
  })

  it('offers Back to the job instead of Try again when the server no longer has the conversation', async () => {
    const fake = new FakeSazi(sazi('never arrives'))
    const user = await openAndSend(fake, 'Mario López')

    fake.fail({ error: 'conversation_not_found' })

    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent("Sazi couldn't reply.")
    expect(screen.queryByRole('button', { name: '↻ Try again' })).not.toBeInTheDocument()
    await user.click(within(alert).getByRole('button', { name: 'Back to the job' }))
    expect(screen.getByRole('button', { name: 'Apply now' })).toBeInTheDocument()
  })
})

describe('the quick replies', () => {
  const LICENSE = 'Thanks, Mario! Do you have a valid driver’s license?'

  /** The chat after the name, with Sazi asking for the license with Yes and No. */
  async function atTheLicense(fake: FakeSazi) {
    const user = await openChat(fake)
    await user.type(await screen.findByPlaceholderText('Type your answer…'), 'Mario López')
    await user.click(screen.getByRole('button', { name: 'Send' }))
    fake.reply()
    await conversation().findByText(LICENSE)
    return user
  }

  function quickReplies() {
    return screen.queryByRole('group', { name: 'Quick replies' })
  }

  it("shows Sazi's buttons right under its last bubble", async () => {
    await atTheLicense(new FakeSazi(sazi(LICENSE, ['Yes', 'No'])))

    const group = quickReplies()
    expect(group).not.toBeNull()
    expect(within(group!).getAllByRole('button').map((b) => b.textContent)).toEqual(['Yes', 'No'])
    // Right after the list of bubbles, whose last one is Sazi's question.
    const bubbles = conversation().getAllByRole('listitem')
    expect(bubbles.at(-1)).toHaveTextContent(LICENSE)
    expect(screen.getByRole('list', { name: 'Conversation' }).nextElementSibling).toBe(group)
  })

  it("sends a button's text as the candidate's message, which takes them away", async () => {
    const fake = new FakeSazi(sazi(LICENSE, ['Yes', 'No']), sazi('Where do you live?'))
    const user = await atTheLicense(fake)

    await user.click(within(quickReplies()!).getByRole('button', { name: 'Yes' }))

    const bubbles = conversation().getAllByRole('listitem')
    expect(bubbles[3]).toHaveTextContent('You:Yes')
    expect(quickReplies()).toBeNull()
    expect(fake.sent.at(-1)).toEqual({
      conversation_id: 'conversation-1',
      message_number: 2,
      text: 'Yes',
    })

    fake.reply()
    expect(await conversation().findByText('Where do you live?')).toBeInTheDocument()
    expect(quickReplies()).toBeNull()
  })

  it('takes the buttons away when the candidate types an answer instead', async () => {
    const fake = new FakeSazi(sazi(LICENSE, ['Yes', 'No']), sazi('Where do you live?'))
    const user = await atTheLicense(fake)

    await user.type(screen.getByPlaceholderText('Type your answer…'), 'yes, since 2019{Enter}')

    expect(conversation().getByText('yes, since 2019')).toBeInTheDocument()
    expect(quickReplies()).toBeNull()
    expect(fake.sent.at(-1)?.text).toBe('yes, since 2019')
  })

  it('lets the candidate type with the buttons in sight', async () => {
    const user = await atTheLicense(new FakeSazi(sazi(LICENSE, ['Yes', 'No'])))

    await user.type(screen.getByPlaceholderText('Type your answer…'), 'stop')

    expect(screen.getByPlaceholderText('Type your answer…')).toHaveValue('stop')
    expect(screen.getByRole('button', { name: 'Send' })).toBeEnabled()
    expect(quickReplies()).not.toBeNull()
  })

  it('keeps what the candidate was typing when they press a button', async () => {
    const fake = new FakeSazi(sazi(LICENSE, ['Yes', 'No']), sazi('Where do you live?'))
    const user = await atTheLicense(fake)

    await user.type(screen.getByPlaceholderText('Type your answer…'), 'I live in Coyo')
    await user.click(within(quickReplies()!).getByRole('button', { name: 'Yes' }))

    expect(fake.sent.at(-1)?.text).toBe('Yes')
    expect(screen.getByPlaceholderText('Type your answer…')).toHaveValue('I live in Coyo')
  })

  it('shows no buttons when Sazi sends none', async () => {
    await atTheLicense(new FakeSazi(sazi(LICENSE)))

    expect(quickReplies()).toBeNull()
  })

  it('shows the new buttons of each question', async () => {
    const fake = new FakeSazi(
      sazi(LICENSE, ['Yes', 'No']),
      sazi('Is Coyoacán right?', ['Sí', 'No']),
    )
    const user = await atTheLicense(fake)

    await user.click(within(quickReplies()!).getByRole('button', { name: 'Yes' }))
    fake.reply()
    await conversation().findByText('Is Coyoacán right?')

    expect(within(quickReplies()!).getAllByRole('button').map((b) => b.textContent)).toEqual([
      'Sí',
      'No',
    ])
  })

  it('keeps them away while a pressed button waits for Try again, which sends its text again', async () => {
    const fake = new FakeSazi(
      sazi(LICENSE, ['Yes', 'No']),
      sazi('never arrives'),
      sazi('Is Coyoacán right?', ['Yes', 'No']),
    )
    const user = await atTheLicense(fake)
    await user.click(within(quickReplies()!).getByRole('button', { name: 'Yes' }))

    fake.fail({ error: 'model_failed' })

    await screen.findByRole('alert')
    expect(quickReplies()).toBeNull()
    await user.click(screen.getByRole('button', { name: '↻ Try again' }))
    fake.reply()
    await conversation().findByText('Is Coyoacán right?')
    expect(fake.sent.slice(-2).map((m) => [m.message_number, m.text])).toEqual([
      [2, 'Yes'],
      [2, 'Yes'],
    ])
    expect(conversation().getAllByText('Yes')).toHaveLength(1)
    expect(quickReplies()).not.toBeNull()
  })
})
