import { useCallback, useEffect, useRef, useState } from 'react';
import { MAKING_CONTENT, MakingCard } from '../content';
import { usePrefersReducedMotion } from '../hooks/useEnvironmentChecks';

const MIN_SPLIT = 2;
const MAX_SPLIT = 98;
const DEFAULT_SPLIT = 50;

function clampSplit(val: number): number {
  return Math.max(MIN_SPLIT, Math.min(MAX_SPLIT, val));
}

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
  const [splitPct, setSplitPct] = useState(DEFAULT_SPLIT);
  const [isDragging, setIsDragging] = useState(false);
  const viewportRef = useRef<HTMLDivElement | null>(null);
  const hasPlayedHintRef = useRef(false);
  const userInteractedRef = useRef(false);
  const activePointerIdRef = useRef<number | null>(null);
  const reducedMotion = usePrefersReducedMotion();

  const updateFromClientX = useCallback((clientX: number) => {
    const el = viewportRef.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    if (rect.width <= 0) return;
    const pct = ((clientX - rect.left) / rect.width) * 100;
    setSplitPct(clampSplit(Math.round(pct * 10) / 10));
  }, []);

  // One-time ~1.5s intro sweep (50% -> 30% -> 70% -> 50%) when scrolled into view
  useEffect(() => {
    const el = viewportRef.current;
    if (!el || reducedMotion || typeof IntersectionObserver === 'undefined') return;

    let raf = 0;
    const observer = new IntersectionObserver(
      (entries) => {
        if (!entries.some((e) => e.isIntersecting) || hasPlayedHintRef.current || userInteractedRef.current) {
          return;
        }
        hasPlayedHintRef.current = true;
        observer.disconnect();

        const duration = 1500;
        const start = performance.now();
        const ease = (t: number) => 0.5 - 0.5 * Math.cos(Math.PI * t);

        const tick = (now: number) => {
          if (userInteractedRef.current) return;
          const t = Math.min(1, (now - start) / duration);
          let val = DEFAULT_SPLIT;
          if (t < 0.3) {
            val = 50 - 20 * ease(t / 0.3);
          } else if (t < 0.72) {
            val = 30 + 40 * ease((t - 0.3) / 0.42);
          } else {
            val = 70 - 20 * ease((t - 0.72) / 0.28);
          }
          setSplitPct(Math.round(val * 10) / 10);
          if (t < 1) {
            raf = requestAnimationFrame(tick);
          } else {
            setSplitPct(DEFAULT_SPLIT);
          }
        };
        raf = requestAnimationFrame(tick);
      },
      { threshold: 0.45 }
    );

    observer.observe(el);
    return () => {
      observer.disconnect();
      if (raf) cancelAnimationFrame(raf);
    };
  }, [reducedMotion]);

  const beginDrag = (e: React.PointerEvent<HTMLElement>) => {
    // Only primary mouse button or touch/pen
    if (e.pointerType === 'mouse' && e.button !== 0) return;
    userInteractedRef.current = true;
    activePointerIdRef.current = e.pointerId;
    setIsDragging(true);
    viewportRef.current?.setPointerCapture(e.pointerId);
    updateFromClientX(e.clientX);
  };

  const handlePointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    if (activePointerIdRef.current !== e.pointerId) return;
    updateFromClientX(e.clientX);
  };

  const endDrag = (e: React.PointerEvent<HTMLDivElement>) => {
    if (activePointerIdRef.current !== e.pointerId) return;
    activePointerIdRef.current = null;
    setIsDragging(false);
    if (viewportRef.current?.hasPointerCapture(e.pointerId)) {
      viewportRef.current.releasePointerCapture(e.pointerId);
    }
  };

  const handleSliderKeyDown = (e: React.KeyboardEvent<HTMLButtonElement>) => {
    let next: number | null = null;
    if (e.key === 'ArrowLeft' || e.key === 'ArrowDown') {
      next = clampSplit(splitPct - 2);
    } else if (e.key === 'ArrowRight' || e.key === 'ArrowUp') {
      next = clampSplit(splitPct + 2);
    } else if (e.key === 'PageDown') {
      next = clampSplit(splitPct - 10);
    } else if (e.key === 'PageUp') {
      next = clampSplit(splitPct + 10);
    } else if (e.key === 'Home') {
      next = MIN_SPLIT;
    } else if (e.key === 'End') {
      next = MAX_SPLIT;
    }
    if (next !== null) {
      e.preventDefault();
      userInteractedRef.current = true;
      setSplitPct(Math.round(next * 10) / 10);
    }
  };

  const leftTagHidden = splitPct < 17;
  const rightTagHidden = splitPct > 83;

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
            <span className="mono-value">{Math.round(splitPct)}%</span>
          </div>

          <div
            ref={viewportRef}
            className={`compare-viewport ${isDragging ? 'is-dragging' : ''}`}
            onPointerDown={beginDrag}
            onPointerMove={handlePointerMove}
            onPointerUp={endDrag}
            onPointerCancel={endDrag}
          >
            <img
              src="/img/making/exploded-shaded.webp"
              alt="Shaded EEVEE exploded render of TBVector"
              className="compare-img"
              draggable={false}
            />
            <div
              className="compare-overlay"
              style={{ clipPath: `inset(0 ${100 - splitPct}% 0 0)` }}
            >
              <img
                src="/img/making/exploded-wire.webp"
                alt="Un-decimated wireframe render of TBVector from matching camera"
                className="compare-img"
                draggable={false}
              />
            </div>

            <span className={`compare-tag tag-left ${leftTagHidden ? 'is-faded' : ''}`}>
              Wireframe CAD (193,072 polys)
            </span>
            <span className={`compare-tag tag-right ${rightTagHidden ? 'is-faded' : ''}`}>
              Shaded EEVEE Render
            </span>

            {/* Draggable full-height divider line + accessible centered round handle */}
            <div
              className="compare-divider"
              style={{ left: `${splitPct}%` }}
              onPointerDown={(e) => {
                e.stopPropagation();
                beginDrag(e);
              }}
            >
              <button
                type="button"
                role="slider"
                aria-label="Compare wireframe and shaded render"
                aria-valuemin={MIN_SPLIT}
                aria-valuemax={MAX_SPLIT}
                aria-valuenow={Math.round(splitPct)}
                className="compare-handle"
                onKeyDown={handleSliderKeyDown}
                onPointerDown={(e) => {
                  e.stopPropagation();
                  beginDrag(e);
                }}
              >
                <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <polyline points="9 7 4 12 9 17" />
                  <polyline points="15 7 20 12 15 17" />
                </svg>
              </button>
            </div>
          </div>

          <p className="compare-hint">{MAKING_CONTENT.comparisonDragHint}</p>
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
