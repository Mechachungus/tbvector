import { Suspense, useEffect, useMemo, useRef, useState } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import gsap from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import * as THREE from 'three';
import { PARTS, PartNodeName, PartSpec } from '../content';
import {
  useInView,
  useIsMobile,
  usePrefersReducedMotion,
  useWebGLSupport,
} from '../hooks/useEnvironmentChecks';
import { StudioLighting } from './StudioLighting';
import { TBVectorStageModel } from './TBVectorStageModel';

gsap.registerPlugin(ScrollTrigger);

interface ScrollCameraRigProps {
  activeStep: number | null;
  explodeProgress: number;
  cardSide: 'left' | 'right';
  isMobile: boolean;
}

const PART_GLTF_CENTERS: Record<PartNodeName, [number, number, number]> = {
  part_05_arm_mount: [0.0, 0.01344, -0.0596],
  part_06_top_cover: [0.01458, 0.01288, 0.0696],
  part_rpi: [0.01407, -0.02843, 0.07121],
  part_07_front_module: [0.01454, -0.02719, 0.13813],
  part_electronics: [0.01444, -0.05572, 0.0696],
  part_body: [0.01458, -0.02862, 0.08087],
  part_08_bottom_plate: [0.01453, -0.05737, 0.06958],
};

function ScrollCameraRig({
  activeStep,
  explodeProgress,
  cardSide,
  isMobile,
}: ScrollCameraRigProps) {
  const { camera } = useThree();
  const desiredPos = useMemo(() => new THREE.Vector3(0.32, 0.18, 0.48), []);
  const desiredTarget = useMemo(() => new THREE.Vector3(0.01, 0.04, 0.04), []);
  const currentTarget = useMemo(() => new THREE.Vector3(0.01, 0.04, 0.04), []);
  const forwardVec = useMemo(() => new THREE.Vector3(), []);
  const rightVec = useMemo(() => new THREE.Vector3(), []);
  const worldUp = useMemo(() => new THREE.Vector3(0, 1, 0), []);

  useFrame((_, delta) => {
    const stepPart: PartSpec | null = activeStep !== null ? PARTS[activeStep] ?? null : null;

    if (stepPart) {
      const base = PART_GLTF_CENTERS[stepPart.id];
      const explodedPos = [
        base[0] + stepPart.explodeOffset[0],
        base[1] + stepPart.explodeOffset[1],
        base[2] + stepPart.explodeOffset[2],
      ];
      desiredTarget.set(
        explodedPos[0] + stepPart.focusTargetOffset[0],
        explodedPos[1] + stepPart.focusTargetOffset[1],
        explodedPos[2] + stepPart.focusTargetOffset[2]
      );
      desiredPos.set(
        stepPart.focusCamPos[0],
        stepPart.focusCamPos[1],
        stepPart.focusCamPos[2]
      );
    } else {
      desiredTarget.set(0.01, 0.01 + explodeProgress * 0.065, 0.04);
      desiredPos.set(
        0.30 + explodeProgress * 0.14,
        0.15 + explodeProgress * 0.14,
        0.44 + explodeProgress * 0.22
      );
    }

    // On desktop, offset camera + target along camera screen-right so the device sits clear
    // of the callout card on the opposite side of the viewport across every step.
    if (!isMobile) {
      forwardVec.subVectors(desiredTarget, desiredPos).normalize();
      rightVec.crossVectors(forwardVec, worldUp).normalize();
      // Card on left -> shift aim target left (-rightVec) so model renders on the right half
      const shiftAmount = cardSide === 'left' ? -0.09 : 0.09;
      desiredTarget.addScaledVector(rightVec, shiftAmount);
      desiredPos.addScaledVector(rightVec, shiftAmount * 0.55);
    }

    const alpha = 1 - Math.exp(-delta * 6.5);
    camera.position.lerp(desiredPos, alpha);
    currentTarget.lerp(desiredTarget, alpha);
    camera.lookAt(currentTarget);
  });

  return null;
}

function PartBadge({ part }: { part: PartSpec }) {
  return (
    <span className="part-badge" style={{ backgroundColor: part.badgeColor }}>
      {part.stepNumber}
    </span>
  );
}

export function ScrollExplodeSection() {
  const wrapperRef = useRef<HTMLDivElement | null>(null);
  const pinRef = useRef<HTMLDivElement | null>(null);
  const { ref: viewRef, inView } = useInView('400px 0px');
  const reducedMotion = usePrefersReducedMotion();
  const webglSupported = useWebGLSupport();
  const isMobile = useIsMobile();

  const [scrollProgress, setScrollProgress] = useState(0);

  useEffect(() => {
    if (reducedMotion || !webglSupported) return;
    const triggerEl = wrapperRef.current;
    const pinEl = pinRef.current;
    if (!triggerEl || !pinEl) return;

    const st = ScrollTrigger.create({
      trigger: triggerEl,
      start: 'top top',
      end: 'bottom bottom',
      scrub: 0.45,
      onUpdate: (self) => {
        setScrollProgress(self.progress);
      },
    });

    return () => {
      st.kill();
    };
  }, [reducedMotion, webglSupported]);

  const explodeProgress = Math.min(1, scrollProgress / 0.28);
  const activeStep: number | null =
    scrollProgress < 0.28
      ? null
      : Math.min(PARTS.length - 1, Math.floor(((scrollProgress - 0.28) / 0.72) * PARTS.length));

  const currentPart = activeStep !== null ? PARTS[activeStep] : null;
  const cardSide: 'left' | 'right' = activeStep !== null && activeStep % 2 === 1 ? 'right' : 'left';

  const jumpToStep = (stepIndex: number) => {
    const el = wrapperRef.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    const docTop = window.scrollY + rect.top;
    const scrollable = Math.max(1, el.offsetHeight - window.innerHeight);
    const targetFrac = 0.28 + ((stepIndex + 0.45) / PARTS.length) * 0.72;
    window.scrollTo({
      top: docTop + scrollable * targetFrac,
      behavior: reducedMotion ? 'auto' : 'smooth',
    });
  };

  if (reducedMotion || !webglSupported) {
    return (
      <section id="explode" className="section-pad alt-surface">
        <div className="container">
          <p className="eyebrow">Hardware Architecture</p>
          <h2 className="section-title">Seven Modular Layers</h2>
          <div className="reduced-explode-layout">
            <img
              src="/img/exploded-fallback.webp"
              alt="Exploded view of all seven TBVector components"
              className="reduced-explode-img"
            />
            <ol className="reduced-part-list">
              {PARTS.map((part) => (
                <li key={part.id} className="reduced-part-item">
                  <PartBadge part={part} />
                  <div>
                    <h3>{part.title}</h3>
                    <p>{part.description}</p>
                  </div>
                </li>
              ))}
            </ol>
          </div>
        </div>
      </section>
    );
  }

  return (
    <section
      id="explode"
      ref={(node) => {
        wrapperRef.current = node as HTMLDivElement | null;
        viewRef.current = node as HTMLDivElement | null;
      }}
      className="explode-scroll-track"
      aria-label="Scroll-driven exploded hardware tour"
    >
      <div ref={pinRef} className="explode-sticky-stage">
        <div className="explode-topbar container">
          <div>
            <p className="eyebrow">Hardware Architecture</p>
            <h2 className="explode-heading">
              {currentPart ? currentPart.title : 'Scroll to Separate All 7 Layers'}
            </h2>
          </div>

          <div className="step-progress" role="tablist" aria-label="Component tour steps">
            {PARTS.map((part, i) => {
              const isActive = activeStep === i;
              return (
                <button
                  key={part.id}
                  type="button"
                  role="tab"
                  aria-selected={isActive}
                  aria-label={`Step ${part.stepNumber} of ${PARTS.length}: ${part.title}`}
                  data-label={part.title}
                  className={`step-pill ${isActive ? 'is-active' : ''}`}
                  style={
                    isActive
                      ? { backgroundColor: part.badgeColor, borderColor: part.badgeColor, color: '#fff' }
                      : undefined
                  }
                  onClick={() => jumpToStep(i)}
                >
                  {part.stepNumber}
                </button>
              );
            })}
          </div>
        </div>

        <div className="explode-canvas-wrap">
          {inView ? (
            <Suspense fallback={<div className="stage-loading">Preparing 3D stage…</div>}>
              <Canvas
                dpr={[1, isMobile ? 1.5 : 2]}
                camera={{ position: [0.32, 0.18, 0.48], fov: 38, near: 0.01, far: 15 }}
                gl={{ antialias: true }}
              >
                <color attach="background" args={['#edf3f1']} />
                <StudioLighting shadowY={-0.13} shadowScale={0.95} />
                <ScrollCameraRig
                  activeStep={activeStep}
                  explodeProgress={explodeProgress}
                  cardSide={cardSide}
                  isMobile={isMobile}
                />
                <TBVectorStageModel
                  explodeProgress={explodeProgress}
                  focusedPartId={currentPart ? currentPart.id : null}
                />
              </Canvas>
            </Suspense>
          ) : (
            <div className="stage-loading">3D architecture view paused while offscreen</div>
          )}

          {currentPart ? (
            <aside
              className={`explode-callout-card side-${cardSide}`}
              aria-live="polite"
            >
              <div className="callout-header">
                <PartBadge part={currentPart} />
                <span className="callout-step-num">
                  Step {currentPart.stepNumber} of {PARTS.length}
                </span>
              </div>
              <h3 className="callout-title">{currentPart.title}</h3>
              <p className="callout-body">{currentPart.description}</p>
            </aside>
          ) : (
            <aside className="explode-callout-card side-left" aria-live="polite">
              <div className="callout-header">
                <span className="callout-step-num">
                  Separation {Math.round(explodeProgress * 100)}%
                </span>
              </div>
              <h3 className="callout-title">Assembled → Exploded</h3>
              <p className="callout-body">
                The front display slides forward before lifting clear of the upper housing, keeping
                every PCB, vent, and mount aligned without collision.
              </p>
            </aside>
          )}
        </div>
      </div>
    </section>
  );
}
