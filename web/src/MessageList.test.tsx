// The list of bubbles on its own: the app never sends two Sazi messages in a row yet, so a
// series of Sazi bubbles can only be built here.
import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import MessageList, { type Message } from './MessageList'

function bubbles() {
  return within(screen.getByRole('list', { name: 'Conversation' })).getAllByRole('listitem')
}

function hasAvatar(bubble: HTMLElement) {
  return within(bubble).queryByTestId('sazi-avatar') !== null
}

describe('the list of bubbles', () => {
  it("puts Sazi's small avatar only on the last bubble of each series", () => {
    const messages: Message[] = [
      { from: 'sazi', text: 'Hi!' },
      { from: 'sazi', text: "What's your full name?" },
      { from: 'candidate', text: 'Mario López' },
      { from: 'sazi', text: 'Thanks, Mario.' },
      { from: 'sazi', text: 'Do you have a license?' },
      { from: 'sazi', text: 'Yes or no is fine.' },
      { from: 'candidate', text: 'Yes' },
      { from: 'candidate', text: 'a valid one' },
      { from: 'sazi', text: 'Got it.' },
    ]

    render(<MessageList messages={messages} waiting={false} />)

    expect(bubbles().map(hasAvatar)).toEqual([
      false, true, false, false, false, true, false, false, true,
    ])
  })
})
