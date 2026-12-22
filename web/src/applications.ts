// The saved applications, as GET /applications returns them (src/sazi/server.py, #74). The fields
// are those of docs/diseno/campos-solicitud.md, in snake_case as in the JSON.

export type Application = {
  application_id: string
  vacancy_id: string
  created_at: string // ISO 8601 with Mexico City's offset
  language: 'en' | 'es'
  full_name: string
  has_valid_license: boolean
  zone: string // a zone of the list, or out_of_service_area
  zone_raw: string // what the candidate wrote
  availability: 'full_time' | 'part_time' | 'weekends_only'
  preferred_shift: 'morning' | 'afternoon' | 'evening' | 'flexible'
  has_delivery_experience: boolean
  experience_years: number | null
  experience_places: string[] | null
  start_date: string // ISO 8601 date, without time
}

/** Rejects when the list can't be loaded. */
export type LoadApplications = () => Promise<Application[]>

/** The real list: the Python server behind Vite's /api proxy. Checked by hand, not by tests. */
export function httpApplications(base = '/api'): LoadApplications {
  return async () => {
    const response = await fetch(base + '/applications')
    if (!response.ok) throw new Error(`GET /applications: ${response.status}`)
    return (await response.json()) as Application[]
  }
}
