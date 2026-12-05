import { useEffect, useRef, useState } from 'react';
import { VIDEO_SECTION_CONTENT } from '../content';
import { useInView, usePrefersReducedMotion } from '../hooks/useEnvironmentChecks';

export function VideoSection() {
  const { ref: sectionRef, inView: nearViewport } = useInView('250px 0px');
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const reducedMotion = usePrefersReducedMotion();
  const [showTranscript, setShowTranscript] = useState(false);
  const [hasEnded, setHasEnded] = useState(false);

  // Play when visible (unless ended or reduced motion), pause when scrolled away
  useEffect(() => {
    const vid = videoRef.current;
    if (!vid || typeof IntersectionObserver === 'undefined') return;

    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting && !reducedMotion && !vid.ended) {
            vid.play().catch(() => {
              // Native controls remain usable if autoplay is blocked
            });
          } else {
            vid.pause();
          }
        }
      },
      { threshold: 0.45 }
    );
    observer.observe(vid);
    return () => observer.disconnect();
  }, [nearViewport, reducedMotion]);

  const handleReplay = () => {
    const vid = videoRef.current;
    if (!vid) return;
    setHasEnded(false);
    vid.currentTime = 0;
    vid.play().catch(() => {});
  };

  return (
    <section id="demo" ref={sectionRef} className="section-pad">
      <div className="container">
        <div className="section-header-row">
          <div>
            <p className="eyebrow">{VIDEO_SECTION_CONTENT.eyebrow}</p>
            <h2 className="section-title">{VIDEO_SECTION_CONTENT.title}</h2>
          </div>
          <span className="concept-badge">{VIDEO_SECTION_CONTENT.badge}</span>
        </div>

        <figure className="video-frame-card">
          <div className="video-stage">
            <video
              ref={videoRef}
              className="demo-video"
              muted
              playsInline
              controls
              preload="none"
              poster="/video/scene1-poster.jpg"
              onEnded={() => setHasEnded(true)}
              onPlay={() => setHasEnded(false)}
              aria-label="Scene 1 concept animation of a person walking in, coughing, and TBVector displaying a detection cue"
            >
              {nearViewport && (
                <>
                  <source src="/video/scene1.webm" type="video/webm" />
                  <source src="/video/scene1.mp4" type="video/mp4" />
                </>
              )}
            </video>

            {hasEnded && (
              <div className="video-replay-overlay">
                <button type="button" className="btn btn-primary" onClick={handleReplay}>
                  Replay
                </button>
              </div>
            )}
          </div>

          <figcaption className="video-caption-bar">
            <p>{VIDEO_SECTION_CONTENT.caption}</p>
            <div className="video-caption-actions">
              {hasEnded && (
                <button type="button" className="btn btn-primary btn-sm" onClick={handleReplay}>
                  Replay
                </button>
              )}
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                aria-expanded={showTranscript}
                onClick={() => setShowTranscript((v) => !v)}
              >
                {showTranscript ? 'Hide Transcript' : 'Read Transcript'}
              </button>
            </div>
          </figcaption>

          {showTranscript && (
            <p className="video-transcript" role="region" aria-label="Video text transcript">
              {VIDEO_SECTION_CONTENT.transcript}
            </p>
          )}
        </figure>
      </div>
    </section>
  );
}
