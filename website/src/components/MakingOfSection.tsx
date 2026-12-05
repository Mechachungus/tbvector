import { useState } from 'react';
import { MAKING_CONTENT, MakingCard } from '../content';

function MakingImage({ card }: { card: MakingCard }) {
  const [src, setSrc] = useState(card.image);

  return (
    <img
      src={src}
      alt={card.alt}
      loading="lazy"
      className="making-card-img"
      onError={() => {
        if (card.fallbackImage && src !== card.fallbackImage) {
          setSrc(card.fallbackImage);
        }
      }}
    />
  );
}

export function MakingOfSection() {
  const [splitPct, setSplitPct] = useState(50);

  return (
    <section id="making" className="section-pad alt-surface">
      <div className="container">
        <p className="eyebrow">{MAKING_CONTENT.eyebrow}</p>
        <h2 className="section-title">{MAKING_CONTENT.title}</h2>
        <p className="section-subtitle">{MAKING_CONTENT.subtitle}</p>

        {/* Pixel-matched Wireframe vs. Shaded Render Comparison Slider */}
        <div className="compare-card">
          <div className="compare-head">
            <div>
              <h3>{MAKING_CONTENT.comparisonTitle}</h3>
              <p>{MAKING_CONTENT.comparisonCaption}</p>
            </div>
            <span className="mono-value">{splitPct}%</span>
          </div>

          <div className="compare-viewport">
            <img
              src="/img/making/exploded-shaded.webp"
              alt="Shaded EEVEE exploded render of TBVector"
              className="compare-img"
            />
            <div
              className="compare-overlay"
              style={{ clipPath: `inset(0 ${100 - splitPct}% 0 0)` }}
            >
              <img
                src="/img/making/exploded-wire.webp"
                alt="Un-decimated wireframe render of TBVector from matching camera"
                className="compare-img"
              />
            </div>
            <div
              className="compare-divider"
              style={{ left: `${splitPct}%` }}
              aria-hidden="true"
            />
            <span className="compare-tag tag-left">Wireframe CAD (193,072 polys)</span>
            <span className="compare-tag tag-right">Shaded EEVEE Render</span>
          </div>

          <label htmlFor="wireframe-compare" className="sr-only">
            Wireframe versus shaded render split percentage
          </label>
          <input
            id="wireframe-compare"
            type="range"
            min={5}
            max={95}
            value={splitPct}
            onChange={(e) => setSplitPct(Number(e.target.value))}
            className="compare-slider"
          />
        </div>

        <div className="making-grid">
          {MAKING_CONTENT.cards.map((card) => (
            <article key={card.id} className="making-card">
              <div className="making-media">
                <MakingImage card={card} />
                <span className="making-stage-pill">{card.stage}</span>
              </div>
              <div className="making-body">
                <h3>{card.title}</h3>
                <p>{card.caption}</p>
              </div>
            </article>
          ))}
        </div>
      </div>
    </section>
  );
}
