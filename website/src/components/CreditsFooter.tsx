import { CREDITS_CONTENT } from '../content';

export function CreditsFooter() {
  return (
    <footer id="credits" className="site-footer">
      <div className="container">
        <div className="credits-panel">
          <div>
            <p className="eyebrow">{CREDITS_CONTENT.eyebrow}</p>
            <h2 className="section-title">{CREDITS_CONTENT.title}</h2>
          </div>

          <dl className="credits-list">
            {CREDITS_CONTENT.fields.map((field) => (
              <div key={field.label} className="credits-item">
                <dt>{field.label}</dt>
                <dd>{field.value}</dd>
              </div>
            ))}
          </dl>
        </div>

        <div className="footer-bottom">
          <p className="disclaimer">{CREDITS_CONTENT.disclaimer}</p>
        </div>
      </div>
    </footer>
  );
}
