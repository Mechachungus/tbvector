import { Suspense, useRef } from 'react';
import { Canvas, useFrame } from '@react-three/fiber';
import * as THREE from 'three';
import { HERO_CONTENT } from '../content';
import { useInView, useIsMobile, usePrefersReducedMotion, useWebGLSupport } from '../hooks/useEnvironmentChecks';
import { StudioLighting } from './StudioLighting';
import { TBVectorStageModel } from './TBVectorStageModel';

function RotatingHeroDevice({ reduceMotion }: { reduceMotion: boolean }) {
  const pivotRef = useRef<THREE.Group>(null);

  useFrame((_, delta) => {
    if (!reduceMotion && pivotRef.current) {
      pivotRef.current.rotation.y += delta * 0.28;
    }
  });

  return (
    <group ref={pivotRef} position={[0, 0.015, 0]}>
      <group position={[-0.01, 0.01, -0.03]}>
        <TBVectorStageModel explodeProgress={0} />
      </group>
    </group>
  );
}

export function HeroSection() {
  const { ref, inView } = useInView('250px 0px');
  const reducedMotion = usePrefersReducedMotion();
  const webglSupported = useWebGLSupport();
  const isMobile = useIsMobile();

  return (
    <section id="hero" ref={ref} className="hero-section">
      <div className="container hero-grid">
        <div className="hero-copy">
          <p className="eyebrow">{HERO_CONTENT.eyebrow}</p>
          <h1 className="hero-title">{HERO_CONTENT.headline}</h1>
          <p className="hero-subline">{HERO_CONTENT.subline}</p>

          <div className="hero-status-pill">
            <span className="led-dot led-green" aria-hidden="true" />
            <span>{HERO_CONTENT.statusIdleLabel}</span>
          </div>

          <div className="hero-actions">
            <a href="#explode" className="btn btn-primary">
              {HERO_CONTENT.scrollCue}
            </a>
            <a href="#explorer" className="btn btn-ghost">
              Open 3D Explorer
            </a>
          </div>
        </div>

        <div className="hero-stage" aria-label="3D preview of assembled TBVector device">
          {!webglSupported ? (
            <div className="fallback-card">
              <img
                src="/img/exploded-fallback.webp"
                alt="TBVector hardware overview fallback"
                className="fallback-img"
              />
              <img
                src="/video/scene1-poster.jpg"
                alt="TBVector reception detection scene fallback"
                className="fallback-img"
                style={{ marginTop: 8 }}
              />
              <p className="fallback-note">
                WebGL is unavailable in this browser; showing static renders instead.
              </p>
            </div>
          ) : reducedMotion ? (
            <div className="fallback-card">
              <img
                src="/img/exploded-fallback.webp"
                alt="TBVector static render (reduced motion active)"
                className="fallback-img"
              />
              <p className="fallback-note">Static view shown because reduced motion is enabled.</p>
            </div>
          ) : inView ? (
            <Suspense fallback={<div className="stage-loading">Loading 3D model…</div>}>
              <Canvas
                dpr={[1, isMobile ? 1.5 : 2]}
                camera={{ position: [0.23, 0.13, 0.34], fov: 36, near: 0.01, far: 15 }}
                gl={{ antialias: true, powerPreference: 'high-performance' }}
              >
                <color attach="background" args={['#eef4f2']} />
                <StudioLighting shadowY={-0.08} shadowScale={0.65} />
                <RotatingHeroDevice reduceMotion={reducedMotion} />
              </Canvas>
            </Suspense>
          ) : (
            <div className="stage-loading">3D view paused while offscreen</div>
          )}
        </div>
      </div>
    </section>
  );
}
