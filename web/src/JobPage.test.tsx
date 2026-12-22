// The job page as a candidate reads it, in the whole app. The text is proposal A of the brand
// prototype (#42), word for word.
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import App from './App'
import type { LoadApplications } from './applications'
import type { Sazi } from './sazi'

/** The candidate's screens never load the applications. */
const noApplications: LoadApplications = () => new Promise(() => {})

/** The job page never talks to Sazi: only Apply now does, and that's the chat's tests. */
const noSazi: Sazi = {
  start: () => new Promise(() => {}),
  send: () => new Promise(() => {}),
}

function renderJobPage() {
  render(<App sazi={noSazi} loadApplications={noApplications} path="/" />)
}

describe('the job page', () => {
  it('opens with the Grupo Sazón logo and the headline', () => {
    renderJobPage()

    expect(within(screen.getByRole('banner')).getByText('Grupo Sazón')).toBeInTheDocument()
    expect(screen.getByText('Now hiring · Mexico City')).toBeInTheDocument()
    expect(
      screen.getByRole('heading', { level: 1, name: 'Deliver our food. Drive on your own schedule.' }),
    ).toBeInTheDocument()
    expect(
      screen.getByText(
        "We're looking for Delivery Drivers to bring Grupo Sazón's dishes from our kitchens to our customers' doors.",
      ),
    ).toBeInTheDocument()
  })

  it('sums up the role, the zones, the hours and the shifts in the band', () => {
    renderJobPage()

    const band = screen.getByRole('region', { name: 'The job at a glance' })
    const terms = within(band).getAllByRole('term')
    const details = within(band).getAllByRole('definition')
    const facts = terms.map((term, i) => [term.textContent, details[i].textContent])
    expect(facts).toEqual([
      ['Role', 'Delivery Driver'],
      ['Where', '5 alcaldías, CDMX'],
      ['Hours', 'Full-time, part-time or weekends'],
      ['Shifts', 'Morning, afternoon, evening'],
    ])
  })

  it("lists what the job is and what the candidate needs", () => {
    renderJobPage()

    expect(itemsUnder("What you'll do")).toEqual([
      'Pick up orders from our restaurants and deliver them hot and on time.',
      'Greet customers with a smile and handle each order with care.',
      'Work with our kitchen team to keep deliveries moving at busy hours.',
    ])
    expect(itemsUnder('What you need')).toEqual([
      "A valid driver's license. This one is required.",
      'To live in one of our zones (see below).',
      'Delivery experience is welcome, not required. Rappi, DiDi Food, Uber Eats or any driving job counts.',
    ])
  })

  it('shows the five alcaldías where Grupo Sazón delivers', () => {
    renderJobPage()

    expect(itemsUnder('Where we deliver')).toEqual([
      'Iztapalapa',
      'Gustavo A. Madero',
      'Álvaro Obregón',
      'Tlalpan',
      'Coyoacán',
    ])
  })

  it('explains how to apply in three steps that end in the chat with Sazi', () => {
    renderJobPage()

    expect(itemsUnder('How to apply')).toEqual([
      'Tap Apply now.',
      'Chat with Sazi, our virtual hiring assistant. It takes about 5 minutes.',
      'Our hiring team reviews your application and contacts you.',
    ])
  })

  it('says it is a demo page, not a real job posting', () => {
    renderJobPage()

    expect(screen.getByRole('contentinfo')).toHaveTextContent(
      '© 2026 Grupo Sazón · Demo page, not a real job posting.',
    )
  })

  it('keeps Apply now in the bar at the bottom, next to the role and how long it takes', async () => {
    const user = userEvent.setup()
    let conversationsStarted = 0
    const countingSazi: Sazi = {
      ...noSazi,
      start: () => {
        conversationsStarted += 1
        return noSazi.start()
      },
    }
    render(<App sazi={countingSazi} loadApplications={noApplications} path="/" />)

    const bar = screen.getByRole('region', { name: 'Apply' })
    expect(within(bar).getByText(/Delivery Driver · CDMX/)).toBeInTheDocument()
    expect(within(bar).getByText(/About 5 minutes, by chat/)).toBeInTheDocument()
    await user.click(within(bar).getByRole('button', { name: 'Apply now' }))

    expect(conversationsStarted).toBe(1)
    expect(screen.getByRole('list', { name: 'Conversation' })).toBeInTheDocument()
  })

  it('shows its seven parts in order, from the logo to how to apply', () => {
    renderJobPage()

    const parts = [
      screen.getByRole('banner'),
      screen.getByRole('heading', { level: 1 }),
      screen.getByRole('region', { name: 'The job at a glance' }),
      screen.getByRole('region', { name: "What you'll do" }),
      screen.getByRole('region', { name: 'What you need' }),
      screen.getByRole('region', { name: 'Where we deliver' }),
      screen.getByRole('region', { name: 'How to apply' }),
    ]
    parts.slice(1).forEach((part, i) => {
      expect(parts[i].compareDocumentPosition(part) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    })
  })
})

/** The text of each item in the section with this title. */
function itemsUnder(title: string) {
  const section = screen.getByRole('region', { name: title })
  return within(section)
    .getAllByRole('listitem')
    .map((item) => item.textContent)
}
