import { useEffect, useState } from 'react'

import type { Application, LoadApplications } from './applications'
import { Logo } from './brand/Bowl'
import './RecruitersPage.css'

// The zones of the list in docs/diseno/campos-solicitud.md, «Lista de zonas (versión 1)».
const ZONES: Record<string, string> = {
  'cdmx-iztapalapa': 'Iztapalapa',
  'cdmx-gustavo-a-madero': 'Gustavo A. Madero',
  'cdmx-alvaro-obregon': 'Álvaro Obregón',
  'cdmx-tlalpan': 'Tlalpan',
  'cdmx-coyoacan': 'Coyoacán',
  out_of_service_area: 'Out of service area',
}
const AVAILABILITY: Record<Application['availability'], string> = {
  full_time: 'Full time',
  part_time: 'Part time',
  weekends_only: 'Weekends only',
}
const SHIFTS: Record<Application['preferred_shift'], string> = {
  morning: 'Morning',
  afternoon: 'Afternoon',
  evening: 'Evening',
  flexible: 'Flexible',
}
const LANGUAGES: Record<Application['language'], string> = { en: 'English', es: 'Spanish' }

const createdAt = new Intl.DateTimeFormat('en-US', {
  dateStyle: 'medium',
  timeStyle: 'short',
  timeZone: 'America/Mexico_City',
})
// A date without time is read as midnight UTC: shown in UTC so it never moves a day.
const day = new Intl.DateTimeFormat('en-US', { dateStyle: 'medium', timeZone: 'UTC' })

/** A code the screen doesn't know is shown as it is, rather than hiding it. */
function readable(labels: Record<string, string>, code: string): string {
  return labels[code] ?? code
}

function experience(a: Application): string {
  if (!a.has_delivery_experience) return 'No'
  const parts = []
  if (a.experience_years !== null) {
    parts.push(`${a.experience_years} ${a.experience_years === 1 ? 'year' : 'years'}`)
  }
  if (a.experience_places !== null) parts.push(a.experience_places.join(', '))
  return parts.join(' · ')
}

const COLUMNS: [string, (a: Application) => string][] = [
  ['Applied', (a) => createdAt.format(new Date(a.created_at))],
  ['Name', (a) => a.full_name],
  ['Zone', (a) => `${readable(ZONES, a.zone)} · ${a.zone_raw}`],
  ['Availability', (a) => readable(AVAILABILITY, a.availability)],
  ['Shift', (a) => readable(SHIFTS, a.preferred_shift)],
  ['Experience', experience],
  ['Can start', (a) => day.format(new Date(a.start_date))],
  ['Language', (a) => readable(LANGUAGES, a.language)],
]

type Loaded = { applications: Application[] } | { failed: true } | null

/** The recruiters' screen (#74): every saved application, read only, in the order they come. */
export default function RecruitersPage({ load }: { load: LoadApplications }) {
  const [loaded, setLoaded] = useState<Loaded>(null)

  useEffect(() => {
    let current = true
    load().then(
      (applications) => current && setLoaded({ applications }),
      () => current && setLoaded({ failed: true }),
    )
    return () => {
      current = false
    }
  }, [load])

  return (
    <div className="recruiters">
      <header className="recruiters-header">
        <Logo />
      </header>
      <main>
        <h1>Applications</h1>
        {loaded === null ? (
          <p role="status">Loading applications…</p>
        ) : 'failed' in loaded ? (
          <p role="alert">Couldn't load applications.</p>
        ) : loaded.applications.length === 0 ? (
          <p>No applications yet.</p>
        ) : (
          <div className="recruiters-grid">
            <table aria-label="Applications">
              <thead>
                <tr>
                  {COLUMNS.map(([name]) => (
                    <th key={name} scope="col">
                      {name}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {loaded.applications.map((a) => (
                  <tr key={a.application_id}>
                    {COLUMNS.map(([name, value]) => (
                      <td key={name}>{value(a)}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </main>
    </div>
  )
}
