import { BUSINESS_CONTENT } from '../content';

function VenueIcon({ id }: { id: string }) {
  switch (id) {
    case 'clinics':
      return (
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
          <path d="M12 3v18M3 12h18" strokeLinecap="round" />
          <rect x="3" y="3" width="18" height="18" rx="4" />
        </svg>
      );
    case 'schools':
      return (
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
          <path d="M12 4L3 8.5 12 13l9-4.5L12 4z" />
          <path d="M6 10.5V16c0 1.8 2.7 3 6 3s6-1.2 6-3v-5.5" />
        </svg>
      );
    case 'offices':
      return (
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
          <rect x="4" y="3" width="16" height="18" rx="2" />
          <path d="M9 7h2M13 7h2M9 11h2M13 11h2M9 15h6" strokeLinecap="round" />
        </svg>
      );
    default:
      return (
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
          <rect x="4" y="4" width="16" height="13" rx="3" />
          <path d="M4 11h16M8 17l-2 3M16 17l2 3" strokeLinecap="round" />
        </svg>
      );
  }
}

export function BusinessSection() {
  return (
    <section id="business" className="section-pad">
      <div className="container">
        <p className="eyebrow">{BUSINESS_CONTENT.eyebrow}</p>
        <h2 className="section-title">{BUSINESS_CONTENT.title}</h2>
        <p className="section-subtitle">{BUSINESS_CONTENT.subtitle}</p>

        <div className="flow-strip" aria-label={BUSINESS_CONTENT.flowTitle}>
          {BUSINESS_CONTENT.flowSteps.map((step, idx) => (
            <div key={step.step} className="flow-item">
              <span className="flow-num">{step.step}</span>
              <div>
                <h3>{step.label}</h3>
                <p>{step.detail}</p>
              </div>
              {idx < BUSINESS_CONTENT.flowSteps.length - 1 && (
                <span className="flow-arrow" aria-hidden="true">→</span>
              )}
            </div>
          ))}
        </div>

        <div className="business-grid">
          {BUSINESS_CONTENT.cards.map((card) => (
            <article key={card.id} className="business-card">
              <div className="business-card-head">
                <div className="venue-icon">
                  <VenueIcon id={card.id} />
                </div>
                <h3>{card.venue}</h3>
              </div>
              <div className="business-block">
                <span className="mini-label">Challenge</span>
                <p>{card.problem}</p>
              </div>
              <div className="business-block">
                <span className="mini-label">With TBVector</span>
                <p>{card.solution}</p>
              </div>
              <div className="business-metric">
                <span>{card.metricLabel}</span>
                <strong>{card.metricValue}</strong>
              </div>
            </article>
          ))}
        </div>
      </div>
    </section>
  );
}
