import { useId, type ReactNode } from 'react'

import { Logo } from './brand/Bowl'
import './JobPage.css'

const FACTS = [
  ['Role', 'Delivery Driver'],
  ['Where', '5 alcaldías, CDMX'],
  ['Hours', 'Full-time, part-time or weekends'],
  ['Shifts', 'Morning, afternoon, evening'],
]

const ZONES = ['Iztapalapa', 'Gustavo A. Madero', 'Álvaro Obregón', 'Tlalpan', 'Coyoacán']

/** The job page «Cocina de casa» (spec #49, proposal A): read before tapping Apply now. */
export default function JobPage({ onApply }: { onApply: () => void }) {
  return (
    <div className="job">
      <header className="job-header">
        <Logo />
      </header>

      <main>
        <section className="job-hero">
          <p className="job-kicker">Now hiring · Mexico City</p>
          <h1>Deliver our food. Drive on your own schedule.</h1>
          <p className="job-lead">
            We're looking for Delivery Drivers to bring Grupo Sazón's dishes from our kitchens to our
            customers' doors.
          </p>
        </section>

        <section className="job-band" aria-label="The job at a glance">
          <dl>
            {FACTS.map(([term, detail]) => (
              <div key={term}>
                <dt>{term}</dt>
                <dd>{detail}</dd>
              </div>
            ))}
          </dl>
        </section>

        <Section title="What you'll do">
          <ul className="job-list">
            <li>Pick up orders from our restaurants and deliver them hot and on time.</li>
            <li>Greet customers with a smile and handle each order with care.</li>
            <li>Work with our kitchen team to keep deliveries moving at busy hours.</li>
          </ul>
        </Section>

        <Section title="What you need">
          <ul className="job-list">
            <li>
              <strong>A valid driver's license.</strong> This one is required.
            </li>
            <li>
              <strong>To live in one of our zones</strong> (see below).
            </li>
            <li>
              <strong>Delivery experience is welcome, not required.</strong> Rappi, DiDi Food, Uber
              Eats or any driving job counts.
            </li>
          </ul>
        </Section>

        <Section title="Where we deliver">
          <ul className="job-zones">
            {ZONES.map((zone) => (
              <li key={zone}>{zone}</li>
            ))}
          </ul>
        </Section>

        <Section title="How to apply">
          <ol className="job-list job-steps">
            <li>
              Tap <strong>Apply now</strong>.
            </li>
            <li>Chat with Sazi, our virtual hiring assistant. It takes about 5 minutes.</li>
            <li>Our hiring team reviews your application and contacts you.</li>
          </ol>
        </Section>
      </main>

      <footer className="job-footer">© 2026 Grupo Sazón · Demo page, not a real job posting.</footer>

      <section className="job-apply" aria-label="Apply">
        <p>
          Delivery Driver · CDMX
          <br />
          About 5 minutes, by chat
        </p>
        <button type="button" className="job-apply-button" onClick={onApply}>
          Apply now
        </button>
      </section>
    </div>
  )
}

/** A part of the page under its title, which also names it for screen readers. */
function Section({ title, children }: { title: string; children: ReactNode }) {
  const titleId = useId()
  return (
    <section className="job-section" aria-labelledby={titleId}>
      <h2 id={titleId}>{title}</h2>
      {children}
    </section>
  )
}
