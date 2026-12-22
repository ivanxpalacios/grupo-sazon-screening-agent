// The recruiters' screen as a recruiter reads it, in the whole app at /recruiters, with the
// applications given by each test instead of the server.
import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import App from './App'
import type { Application, LoadApplications } from './applications'
import type { Sazi } from './sazi'

const noSazi: Sazi = {
  start: () => new Promise(() => {}),
  send: () => new Promise(() => {}),
}

function application(fields: Partial<Application> = {}): Application {
  return {
    application_id: 'a1',
    vacancy_id: 'grupo-sazon-delivery-driver',
    created_at: '2026-12-21T09:05:00-06:00',
    language: 'en',
    full_name: 'Mario López',
    has_valid_license: true,
    zone: 'cdmx-iztapalapa',
    zone_raw: 'Santa Cruz Meyehualco',
    availability: 'full_time',
    preferred_shift: 'morning',
    has_delivery_experience: true,
    experience_years: 2,
    experience_places: ['Rappi', 'DiDi Food'],
    start_date: '2026-12-28',
    ...fields,
  }
}

function openRecruiters(load: LoadApplications) {
  render(<App sazi={noSazi} loadApplications={load} path="/recruiters" />)
}

/** The text of each cell, row by row, without the header; any run of spaces as one space (the
 * time can come with a narrow no-break space before AM, depending on the browser). */
async function rows(): Promise<string[][]> {
  const table = await screen.findByRole('table', { name: 'Applications' })
  const [, ...body] = within(table).getAllByRole('row')
  return body.map((row) => within(row).getAllByRole('cell').map((cell) => (cell.textContent ?? '').replace(/\s+/g, ' ')))
}

describe("the recruiters' screen", () => {
  it('shows each application in a row, with readable texts in the columns', async () => {
    openRecruiters(async () => [application()])

    const table = await screen.findByRole('table', { name: 'Applications' })
    expect(
      within(table)
        .getAllByRole('columnheader')
        .map((header) => header.textContent),
    ).toEqual([
      'Applied',
      'Name',
      'Zone',
      'Availability',
      'Shift',
      'Experience',
      'Can start',
      'Language',
    ])
    expect(await rows()).toEqual([
      [
        'Dec 21, 2026, 9:05 AM',
        'Mario López',
        'Iztapalapa · Santa Cruz Meyehualco',
        'Full time',
        'Morning',
        '2 years · Rappi, DiDi Food',
        'Dec 28, 2026',
        'English',
      ],
    ])
  })

  it('shows the other codes as readable texts too', async () => {
    openRecruiters(async () => [
      application({
        language: 'es',
        zone: 'out_of_service_area',
        zone_raw: 'Monterrey',
        availability: 'weekends_only',
        preferred_shift: 'flexible',
        has_delivery_experience: false,
        experience_years: null,
        experience_places: null,
      }),
      application({
        application_id: 'a2',
        zone: 'cdmx-alvaro-obregon',
        zone_raw: '01109',
        availability: 'part_time',
        preferred_shift: 'evening',
        experience_years: 1,
        experience_places: ['una distribuidora de refrescos'],
      }),
    ])

    const [first, second] = await rows()
    expect([first[2], first[3], first[4], first[5], first[7]]).toEqual([
      'Out of service area · Monterrey',
      'Weekends only',
      'Flexible',
      'No',
      'Spanish',
    ])
    expect([second[2], second[3], second[4], second[5]]).toEqual([
      'Álvaro Obregón · 01109',
      'Part time',
      'Evening',
      '1 year · una distribuidora de refrescos',
    ])
  })

  it('shows the date and time of the application in Mexico City', async () => {
    // 01:30 in UTC is still the evening before in Mexico City.
    openRecruiters(async () => [application({ created_at: '2026-12-22T01:30:00+00:00' })])

    expect((await rows())[0][0]).toBe('Dec 21, 2026, 7:30 PM')
  })

  it('keeps the order the applications come in', async () => {
    openRecruiters(async () => [
      application({ application_id: 'a', full_name: 'Ana Ruiz' }),
      application({ application_id: 'b', full_name: 'Mario López' }),
      application({ application_id: 'c', full_name: 'Luis Pérez' }),
    ])

    expect((await rows()).map((row) => row[1])).toEqual(['Ana Ruiz', 'Mario López', 'Luis Pérez'])
  })

  it('says there are no applications yet when there are none', async () => {
    openRecruiters(async () => [])

    expect(await screen.findByText('No applications yet.')).toBeInTheDocument()
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
  })

  it("says it couldn't load the applications when the list fails", async () => {
    openRecruiters(async () => {
      throw new Error('no server')
    })

    expect(await screen.findByRole('alert')).toHaveTextContent("Couldn't load applications.")
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
  })
})

describe('any other address', () => {
  it('shows the job page, without loading the applications', () => {
    let loads = 0
    render(
      <App
        sazi={noSazi}
        loadApplications={async () => {
          loads += 1
          return [application()]
        }}
        path="/somewhere"
      />,
    )

    expect(screen.getByRole('button', { name: 'Apply now' })).toBeInTheDocument()
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
    expect(loads).toBe(0)
  })
})
