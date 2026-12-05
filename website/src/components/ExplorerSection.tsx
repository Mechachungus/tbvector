import { Suspense, useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { Html, OrbitControls } from '@react-three/drei';
import type { OrbitControls as OrbitControlsImpl } from 'three-stdlib';
import * as THREE from 'three';
import {
  CROSS_SECTIONS,
  EXPLORER_CONTENT,
  PARTS,
  PartNodeName,
  PartSpec,
} from '../content';
import {
  useInView,
  useIsMobile,
  usePrefersReducedMotion,
  useWebGLSupport,
} from '../hooks/useEnvironmentChecks';
import { StudioLighting } from './StudioLighting';
import { SectionId, TBVectorStageModel } from './TBVectorStageModel';

const DEFAULT_CAM_POS: [number, number, number] = [0.27, 0.14, 0.40];
const DEFAULT_CAM_TARGET: [number, number, number] = [0.01, 0.01, 0.04];

interface OccludedHotspotProps {
  part: PartSpec;
  isSelected: boolean;
  onSelect: (id: PartNodeName) => void;
}

/**
 * Small (14-18px) pulsing 3D part pin that raycasts from camera to point
 * and hides cleanly when occluded by opaque TBVector meshes.
 */
function OccludedHotspot({ part, isSelected, onSelect }: OccludedHotspotProps) {
  const { camera, scene } = useThree();
  const [occluded, setOccluded] = useState(false);
  const raycaster = useMemo(() => new THREE.Raycaster(), []);
  const targetVec = useMemo(() => new THREE.Vector3(...part.hotspotWorldPos), [part.hotspotWorldPos]);
  const dirVec = useMemo(() => new THREE.Vector3(), []);

  useFrame(() => {
    dirVec.subVectors(targetVec, camera.position);
    const distToPoint = dirVec.length();
    if (distToPoint < 0.001) return;
    dirVec.normalize();

    raycaster.set(camera.position, dirVec);
    raycaster.far = distToPoint - 0.012;
    const hits = raycaster.intersectObjects(scene.children, true);
    const blocked = hits.some((h) => {
      const m = h.object as THREE.Mesh;
      return m.isMesh && m.visible && !(m.material as THREE.Material)?.transparent;
    });

    if (blocked !== occluded) {
      setOccluded(blocked);
    }
  });

  if (occluded && !isSelected) return null;

  return (
    <Html position={part.hotspotWorldPos} center distanceFactor={0.55}>
      <button
        type="button"
        className={`hotspot-pin ${isSelected ? 'is-selected' : ''}`}
        style={{ borderColor: part.badgeColor }}
        aria-label={`${part.stepNumber}. ${part.title}`}
        aria-pressed={isSelected}
        onClick={(e) => {
          e.stopPropagation();
          onSelect(part.id);
        }}
      >
        <span className="hotspot-pin-core" style={{ backgroundColor: part.badgeColor }} />
      </button>
    </Html>
  );
}

interface CameraControllerProps {
  presetPos: [number, number, number];
  presetTarget: [number, number, number];
  presetTrigger: number;
  orbitEnabled: boolean;
  zoomEnabled: boolean;
}

function ExplorerCameraController({
  presetPos,
  presetTarget,
  presetTrigger,
  orbitEnabled,
  zoomEnabled,
}: CameraControllerProps) {
  const controlsRef = useRef<OrbitControlsImpl | null>(null);
  const { camera } = useThree();
  const isTransitioning = useRef(false);
  const goalPos = useMemo(() => new THREE.Vector3(...DEFAULT_CAM_POS), []);
  const goalTarget = useMemo(() => new THREE.Vector3(...DEFAULT_CAM_TARGET), []);

  useEffect(() => {
    if (presetTrigger === 0) return;
    goalPos.set(...presetPos);
    goalTarget.set(...presetTarget);
    isTransitioning.current = true;
  }, [presetPos, presetTarget, presetTrigger, goalPos, goalTarget]);

  useFrame((_, delta) => {
    if (!isTransitioning.current || !controlsRef.current) return;
    const alpha = 1 - Math.exp(-delta * 6.0);
    camera.position.lerp(goalPos, alpha);
    controlsRef.current.target.lerp(goalTarget, alpha);
    controlsRef.current.update();

    if (
      camera.position.distanceTo(goalPos) < 0.002 &&
      controlsRef.current.target.distanceTo(goalTarget) < 0.002
    ) {
      isTransitioning.current = false;
    }
  });

  return (
    <OrbitControls
      ref={controlsRef}
      makeDefault
      enabled={orbitEnabled}
      enableZoom={zoomEnabled}
      enablePan={false}
      enableDamping
      dampingFactor={0.08}
      minDistance={0.16}
      maxDistance={0.85}
      minPolarAngle={0.18}
      maxPolarAngle={Math.PI * 0.78}
      target={DEFAULT_CAM_TARGET}
      onStart={() => {
        isTransitioning.current = false;
      }}
    />
  );
}

export function ExplorerSection() {
  const { ref: viewRef, inView } = useInView('300px 0px');
  const stageWrapperRef = useRef<HTMLDivElement | null>(null);
  const webglSupported = useWebGLSupport();
  const reducedMotion = usePrefersReducedMotion();
  const isMobile = useIsMobile();

  const [activeSection, setActiveSection] = useState<SectionId>(null);
  const [sectionSlideProgress, setSectionSlideProgress] = useState(0);
  const [showHotspots, setShowHotspots] = useState(false);
  const [selectedPartId, setSelectedPartId] = useState<PartNodeName | null>(null);

  const [coughActive, setCoughActive] = useState(false);
  const [coughProgress, setCoughProgress] = useState(0);

  // Scroll-hijack guards
  const [desktopEngaged, setDesktopEngaged] = useState(false);
  const [ctrlPressed, setCtrlPressed] = useState(false);
  const [touchInteractive, setTouchInteractive] = useState(false);

  const [presetPos, setPresetPos] = useState<[number, number, number]>(DEFAULT_CAM_POS);
  const [presetTarget, setPresetTarget] = useState<[number, number, number]>(DEFAULT_CAM_TARGET);
  const [presetTrigger, setPresetTrigger] = useState(0);

  // Track Ctrl/Cmd key on desktop so Ctrl/Cmd+wheel zooms without requiring prior click
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.ctrlKey || e.metaKey) setCtrlPressed(true);
    };
    const onKeyUp = (e: KeyboardEvent) => {
      if (!e.ctrlKey && !e.metaKey) setCtrlPressed(false);
    };
    const onBlur = () => setCtrlPressed(false);
    window.addEventListener('keydown', onKeyDown);
    window.addEventListener('keyup', onKeyUp);
    window.addEventListener('blur', onBlur);
    return () => {
      window.removeEventListener('keydown', onKeyDown);
      window.removeEventListener('keyup', onKeyUp);
      window.removeEventListener('blur', onBlur);
    };
  }, []);

  // Release desktop scroll-zoom engagement when clicking outside the 3D stage
  useEffect(() => {
    if (!desktopEngaged) return;
    const onDocDown = (e: PointerEvent) => {
      if (stageWrapperRef.current && !stageWrapperRef.current.contains(e.target as Node)) {
        setDesktopEngaged(false);
      }
    };
    document.addEventListener('pointerdown', onDocDown);
    return () => document.removeEventListener('pointerdown', onDocDown);
  }, [desktopEngaged]);

  // Animate removed half sliding away when a cross-section is chosen
  useEffect(() => {
    if (!activeSection) {
      setSectionSlideProgress(0);
      return;
    }
    if (reducedMotion) {
      setSectionSlideProgress(1);
      return;
    }
    setSectionSlideProgress(0);
    let raf = 0;
    const start = performance.now();
    const duration = 850;
    const tick = (now: number) => {
      const t = Math.min(1, (now - start) / duration);
      setSectionSlideProgress(t);
      if (t < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [activeSection, reducedMotion]);

  // Animate cough simulation cue over ~3.4 seconds
  useEffect(() => {
    if (!coughActive) {
      setCoughProgress(0);
      return;
    }
    let raf = 0;
    const start = performance.now();
    const duration = 3400;
    const tick = (now: number) => {
      const t = (now - start) / duration;
      if (t >= 1) {
        setCoughActive(false);
        setCoughProgress(0);
        return;
      }
      setCoughProgress(t);
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [coughActive]);

  const handleSelectSection = useCallback((id: SectionId) => {
    setSelectedPartId(null);
    setActiveSection(id);
    if (id === null) {
      setPresetPos(DEFAULT_CAM_POS);
      setPresetTarget(DEFAULT_CAM_TARGET);
      setPresetTrigger((n) => n + 1);
      return;
    }
    const spec = CROSS_SECTIONS.find((s) => s.id === id);
    if (spec) {
      setPresetPos(spec.cameraPos);
      setPresetTarget(spec.cameraTarget);
      setPresetTrigger((n) => n + 1);
    }
  }, []);

  const handleReset = useCallback(() => {
    setActiveSection(null);
    setSelectedPartId(null);
    setCoughActive(false);
    setCoughProgress(0);
    setPresetPos(DEFAULT_CAM_POS);
    setPresetTarget(DEFAULT_CAM_TARGET);
    setPresetTrigger((n) => n + 1);
  }, []);

  const activeSecSpec = activeSection
    ? CROSS_SECTIONS.find((s) => s.id === activeSection) || null
    : null;
  const hiddenBySection = new Set<PartNodeName>(activeSecSpec ? activeSecSpec.replacesNodes : []);
  const selectedPart = selectedPartId ? PARTS.find((p) => p.id === selectedPartId) || null : null;

  const orbitEnabled = isMobile ? touchInteractive : true;
  const zoomEnabled = isMobile ? touchInteractive : desktopEngaged || ctrlPressed;

  // Determine what to display in the single clamped bottom caption area
  let captionTitle = 'Full Assembly';
  let captionText = EXPLORER_CONTENT.defaultCaption;
  let captionColor: string | null = null;

  if (selectedPart) {
    captionTitle = `${selectedPart.stepNumber}. ${selectedPart.title}`;
    captionText = selectedPart.description;
    captionColor = selectedPart.badgeColor;
  } else if (activeSecSpec) {
    captionTitle = activeSecSpec.title;
    captionText = activeSecSpec.description;
    captionColor = activeSecSpec.accentColor;
  } else if (coughActive) {
    captionTitle = EXPLORER_CONTENT.detectedBadge;
    captionText = EXPLORER_CONTENT.simulationBadge;
    captionColor = '#dc2626';
  }

  return (
    <section id="explorer" ref={viewRef} className="section-pad alt-surface">
      <div className="container">
        <div className="section-header-row">
          <div>
            <p className="eyebrow">{EXPLORER_CONTENT.eyebrow}</p>
            <h2 className="section-title">{EXPLORER_CONTENT.title}</h2>
            <p className="section-subtitle">{EXPLORER_CONTENT.subtitle}</p>
          </div>
          <span className="concept-badge" aria-live="polite">
            {EXPLORER_CONTENT.simulationBadge}
          </span>
        </div>

        <div
          ref={stageWrapperRef}
          className={`explorer-stage-shell ${isMobile && !touchInteractive ? 'touch-locked' : ''}`}
          onPointerDown={() => {
            if (!isMobile) setDesktopEngaged(true);
          }}
          aria-label="Interactive 3D TBVector explorer"
        >
          <div className="explorer-canvas-area">
            {!webglSupported ? (
              <div className="fallback-card">
                <img
                  src="/img/exploded-fallback.webp"
                  alt="TBVector hardware exploded fallback"
                  className="fallback-img"
                />
                <p className="fallback-note">
                  Interactive 3D requires WebGL. Static exploded hardware render shown instead.
                </p>
              </div>
            ) : inView ? (
              <Suspense fallback={<div className="stage-loading">Loading interactive 3D explorer…</div>}>
                <Canvas
                  dpr={[1, isMobile ? 1.5 : 2]}
                  camera={{ position: DEFAULT_CAM_POS, fov: 38, near: 0.01, far: 15 }}
                  gl={{ antialias: true }}
                >
                  <color attach="background" args={['#edf3f1']} />
                  <StudioLighting shadowY={-0.125} shadowScale={0.85} />
                  <ExplorerCameraController
                    presetPos={presetPos}
                    presetTarget={presetTarget}
                    presetTrigger={presetTrigger}
                    orbitEnabled={orbitEnabled}
                    zoomEnabled={zoomEnabled}
                  />
                  <TBVectorStageModel
                    explodeProgress={0}
                    activeSection={activeSection}
                    sectionSlideProgress={sectionSlideProgress}
                    coughActive={coughActive}
                    coughProgress={coughProgress}
                    onPartClick={(pid) => {
                      if (!showHotspots) return;
                      setSelectedPartId((cur) => (cur === pid ? null : pid));
                    }}
                  />

                  {showHotspots &&
                    PARTS.map((part) => {
                      if (hiddenBySection.has(part.id)) return null;
                      return (
                        <OccludedHotspot
                          key={part.id}
                          part={part}
                          isSelected={selectedPartId === part.id}
                          onSelect={(pid) =>
                            setSelectedPartId((cur) => (cur === pid ? null : pid))
                          }
                        />
                      );
                    })}

                  {coughActive && (
                    <Html position={[0.014, 0.045, 0.145]} center distanceFactor={0.55}>
                      <div className="detected-badge-3d" role="status" aria-live="polite">
                        {EXPLORER_CONTENT.detectedBadge}
                      </div>
                    </Html>
                  )}
                </Canvas>
              </Suspense>
            ) : (
              <div className="stage-loading">Interactive 3D canvas paused while offscreen</div>
            )}

            {/* Mobile touch lock overlay: keeps vertical swipes scrolling the page until tapped */}
            {isMobile && !touchInteractive && webglSupported && (
              <button
                type="button"
                className="tap-interact-btn"
                onClick={() => setTouchInteractive(true)}
              >
                Tap to interact with 3D
              </button>
            )}
            {isMobile && touchInteractive && (
              <button
                type="button"
                className="exit-interact-btn"
                aria-label="Exit 3D orbit mode to scroll page"
                onClick={() => setTouchInteractive(false)}
              >
                ✕
              </button>
            )}

            {/* Desktop zoom helper */}
            {!isMobile && webglSupported && (
              <div className="zoom-hint-pill" aria-hidden="true">
                {zoomEnabled ? 'Scroll to zoom · Drag to orbit' : 'Drag to orbit · Click or Ctrl+scroll to zoom'}
              </div>
            )}

            {/* Clamped Caption Card inside bottom of canvas area */}
            <div className="explorer-caption-card" role="status" aria-live="polite">
              <div className="caption-card-head">
                {captionColor && (
                  <span className="caption-dot" style={{ backgroundColor: captionColor }} aria-hidden="true" />
                )}
                <strong>{captionTitle}</strong>
              </div>
              <p>{captionText}</p>
            </div>
          </div>

          {/* Compact bottom control bar (always visible alongside canvas on mobile & desktop) */}
          <div className="explorer-control-bar" aria-label="Explorer controls">
            <div className="cut-scroll-strip" role="group" aria-label="Cross-section selector">
              <button
                type="button"
                className={`cut-pill ${activeSection === null ? 'is-active' : ''}`}
                onClick={() => handleSelectSection(null)}
              >
                Full
              </button>
              {CROSS_SECTIONS.map((sec) => {
                const isActive = activeSection === sec.id;
                return (
                  <button
                    key={sec.id}
                    type="button"
                    className={`cut-pill ${isActive ? 'is-active' : ''}`}
                    style={
                      isActive
                        ? { backgroundColor: sec.accentColor, borderColor: sec.accentColor, color: '#fff' }
                        : undefined
                    }
                    onClick={() => handleSelectSection(isActive ? null : sec.id)}
                  >
                    {sec.buttonLabel}
                  </button>
                );
              })}
            </div>

            <div className="explorer-action-row">
              <button
                type="button"
                className={`btn btn-sm ${showHotspots ? 'btn-active-toggle' : 'btn-ghost'}`}
                aria-pressed={showHotspots}
                onClick={() => {
                  setShowHotspots((v) => {
                    if (v) setSelectedPartId(null);
                    return !v;
                  });
                }}
              >
                {showHotspots ? 'Hide parts' : 'Show parts'}
              </button>

              <button
                type="button"
                className={`btn btn-sm ${coughActive ? 'btn-alert' : 'btn-primary'}`}
                onClick={() => {
                  if (activeSection) setActiveSection(null);
                  setCoughActive(true);
                }}
              >
                {coughActive ? EXPLORER_CONTENT.detectedBadge : 'Simulate a cough'}
              </button>

              <button type="button" className="btn btn-sm btn-ghost" onClick={handleReset}>
                Reset
              </button>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
