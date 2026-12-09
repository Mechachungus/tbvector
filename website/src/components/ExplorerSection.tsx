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
} from '../content';
import {
  useInView,
  useIsMobile,
  usePrefersReducedMotion,
  useWebGLSupport,
} from '../hooks/useEnvironmentChecks';
import { StudioLighting } from './StudioLighting';
import { PartBoundInfo, SectionId, TBVectorStageModel } from './TBVectorStageModel';

const DEFAULT_CAM_POS: [number, number, number] = [0.27, 0.14, 0.40];
const DEFAULT_CAM_TARGET: [number, number, number] = [0.01, 0.01, 0.04];

type ExplorerMode = 'parts' | 'cuts';

interface CutCameraData {
  fovDeg: number;
  sections: Partial<
    Record<
      '05' | '06' | '07' | '08',
      {
        sourceCamera: string;
        position: [number, number, number];
        target: [number, number, number];
      }
    >
  >;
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
      minDistance={0.14}
      maxDistance={0.85}
      minPolarAngle={0.14}
      maxPolarAngle={Math.PI * 0.86}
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

  const [mode, setMode] = useState<ExplorerMode>('parts');
  const [isolatedPartId, setIsolatedPartId] = useState<PartNodeName | null>(null);
  const [hoveredPartId, setHoveredPartId] = useState<PartNodeName | null>(null);
  const [activeSection, setActiveSection] = useState<SectionId>(null);
  const [sectionSlideProgress, setSectionSlideProgress] = useState(0);
  const [partBounds, setPartBounds] = useState<Partial<Record<PartNodeName, PartBoundInfo>>>({});
  const [cutCameras, setCutCameras] = useState<CutCameraData | null>(null);

  const [coughActive, setCoughActive] = useState(false);
  const [coughProgress, setCoughProgress] = useState(0);

  // Scroll-hijack guards
  const [desktopEngaged, setDesktopEngaged] = useState(false);
  const [ctrlPressed, setCtrlPressed] = useState(false);
  const [touchInteractive, setTouchInteractive] = useState(false);

  const [presetPos, setPresetPos] = useState<[number, number, number]>(DEFAULT_CAM_POS);
  const [presetTarget, setPresetTarget] = useState<[number, number, number]>(DEFAULT_CAM_TARGET);
  const [presetTrigger, setPresetTrigger] = useState(0);

  // Load exported Cam_Irisan_05..08 GLB camera coordinates from public/models/cut-cameras.json
  useEffect(() => {
    let active = true;
    fetch('/models/cut-cameras.json')
      .then((res) => (res.ok ? res.json() : null))
      .then((data: CutCameraData | null) => {
        if (active && data?.sections) {
          setCutCameras(data);
        }
      })
      .catch(() => {
        // Falls back cleanly to CROSS_SECTIONS cameraPos/cameraTarget in content.ts
      });
    return () => {
      active = false;
    };
  }, []);

  // Sync pointer cursor on desktop hover in Parts mode
  useEffect(() => {
    if (mode === 'parts' && hoveredPartId && !isMobile) {
      document.body.style.cursor = 'pointer';
    } else {
      document.body.style.cursor = '';
    }
    return () => {
      document.body.style.cursor = '';
    };
  }, [mode, hoveredPartId, isMobile]);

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

  // Animate removed half sliding away to faint 10% ghost when a cross-section is chosen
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

  const easeToDefaultCamera = useCallback(() => {
    setPresetPos(DEFAULT_CAM_POS);
    setPresetTarget(DEFAULT_CAM_TARGET);
    setPresetTrigger((n) => n + 1);
  }, []);

  const handleSelectMode = useCallback(
    (nextMode: ExplorerMode) => {
      if (nextMode === mode) return;
      setMode(nextMode);
      setHoveredPartId(null);
      setIsolatedPartId(null);
      setActiveSection(null);
      easeToDefaultCamera();
    },
    [mode, easeToDefaultCamera]
  );

  const handleIsolatePart = useCallback(
    (id: PartNodeName | null) => {
      if (id === null) {
        setIsolatedPartId(null);
        easeToDefaultCamera();
        return;
      }
      setCoughActive(false);
      setIsolatedPartId(id);

      const b = partBounds[id];
      const tgt = b ? b.center : DEFAULT_CAM_TARGET;
      const radius = b ? b.radius : 0.08;
      // Frame isolated part from a clear 3/4 view scaled to its bounds
      const viewDir = new THREE.Vector3(0.56, 0.32, 0.76).normalize();
      if (id === 'part_08_bottom_plate' || id === 'part_electronics') {
        viewDir.set(0.52, -0.34, 0.78).normalize();
      } else if (id === 'part_07_front_module') {
        viewDir.set(0.32, 0.14, 0.94).normalize();
      }
      const mobileScale = isMobile ? 1.25 : 1.0;
      const dist = Math.max(0.22, radius * 2.85 * mobileScale);
      const pos: [number, number, number] = [
        tgt[0] + viewDir.x * dist,
        tgt[1] + viewDir.y * dist,
        tgt[2] + viewDir.z * dist,
      ];
      setPresetTarget(tgt);
      setPresetPos(pos);
      setPresetTrigger((n) => n + 1);
    },
    [partBounds, isMobile, easeToDefaultCamera]
  );

  const handleSelectSection = useCallback(
    (id: '05' | '06' | '07' | '08') => {
      setMode('cuts');
      setIsolatedPartId(null);
      setHoveredPartId(null);
      setCoughActive(false);
      setActiveSection(id);

      const exported = cutCameras?.sections?.[id];
      const fallback = CROSS_SECTIONS.find((s) => s.id === id);
      const rawPos = exported?.position || fallback?.cameraPos || DEFAULT_CAM_POS;
      const rawTgt = exported?.target || fallback?.cameraTarget || DEFAULT_CAM_TARGET;

      // On narrow mobile screens, pull back slightly along the exact same viewing ray
      if (isMobile) {
        const dir = new THREE.Vector3(
          rawPos[0] - rawTgt[0],
          rawPos[1] - rawTgt[1],
          rawPos[2] - rawTgt[2]
        ).multiplyScalar(1.22);
        setPresetPos([rawTgt[0] + dir.x, rawTgt[1] + dir.y, rawTgt[2] + dir.z]);
      } else {
        setPresetPos(rawPos);
      }
      setPresetTarget(rawTgt);
      setPresetTrigger((n) => n + 1);
    },
    [cutCameras, isMobile]
  );

  const handleBackToFull = useCallback(() => {
    setMode('parts');
    setActiveSection(null);
    setIsolatedPartId(null);
    setHoveredPartId(null);
    easeToDefaultCamera();
  }, [easeToDefaultCamera]);

  const handleSimulateCough = useCallback(() => {
    // Reset to full unselected device first, then play cough animation
    setMode('parts');
    setActiveSection(null);
    setIsolatedPartId(null);
    setHoveredPartId(null);
    easeToDefaultCamera();
    setCoughActive(true);
  }, [easeToDefaultCamera]);

  const handleReset = useCallback(() => {
    setMode('parts');
    setActiveSection(null);
    setIsolatedPartId(null);
    setHoveredPartId(null);
    setCoughActive(false);
    setCoughProgress(0);
    easeToDefaultCamera();
  }, [easeToDefaultCamera]);

  const activeSecSpec = activeSection
    ? CROSS_SECTIONS.find((s) => s.id === activeSection) || null
    : null;
  const isolatedPart = isolatedPartId ? PARTS.find((p) => p.id === isolatedPartId) || null : null;

  const orbitEnabled = isMobile ? touchInteractive : true;
  const zoomEnabled = isMobile ? touchInteractive : desktopEngaged || ctrlPressed;

  // Build caption state for clamped caption card inside canvas
  let captionTitle = 'Parts Mode';
  let captionText = EXPLORER_CONTENT.partsDefaultCaption;
  let captionColor: string | null = null;

  if (coughActive) {
    captionTitle = EXPLORER_CONTENT.detectedBadge;
    captionText = EXPLORER_CONTENT.simulationBadge;
    captionColor = '#dc2626';
  } else if (mode === 'parts') {
    if (isolatedPart) {
      captionTitle = `${isolatedPart.stepNumber}. ${isolatedPart.title}`;
      captionText = isolatedPart.description;
      captionColor = isolatedPart.badgeColor;
    }
  } else {
    captionTitle = 'Cut Views Mode';
    captionText = EXPLORER_CONTENT.cutViewsDefaultCaption;
    if (activeSecSpec) {
      captionTitle = `Cut view: ${activeSecSpec.buttonLabel}`;
      captionText = `${EXPLORER_CONTENT.cutViewNote} ${activeSecSpec.description}`;
      captionColor = activeSecSpec.accentColor;
    }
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
                  onPointerMissed={() => {
                    if (mode === 'parts' && isolatedPartId) {
                      handleIsolatePart(null);
                    }
                  }}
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
                    isolatedPartId={mode === 'parts' ? isolatedPartId : null}
                    hoveredPartId={mode === 'parts' && !isMobile ? hoveredPartId : null}
                    activeSection={mode === 'cuts' ? activeSection : null}
                    sectionSlideProgress={sectionSlideProgress}
                    coughActive={coughActive}
                    coughProgress={coughProgress}
                    onPartClick={
                      mode === 'parts'
                        ? (pid) => handleIsolatePart(isolatedPartId === pid ? null : pid)
                        : undefined
                    }
                    onPartHover={mode === 'parts' && !isMobile ? setHoveredPartId : undefined}
                    onPartBoundsReady={setPartBounds}
                  />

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
              <div className="caption-card-top">
                <div className="caption-card-head">
                  {captionColor && (
                    <span className="caption-dot" style={{ backgroundColor: captionColor }} aria-hidden="true" />
                  )}
                  <strong>{captionTitle}</strong>
                </div>
                {mode === 'parts' && isolatedPart && (
                  <button
                    type="button"
                    className="btn btn-ghost btn-xs"
                    onClick={() => handleIsolatePart(null)}
                  >
                    Show all
                  </button>
                )}
                {mode === 'cuts' && activeSecSpec && (
                  <button
                    type="button"
                    className="btn btn-ghost btn-xs"
                    onClick={handleBackToFull}
                  >
                    Back to full
                  </button>
                )}
              </div>
              <p>{captionText}</p>
            </div>
          </div>

          {/* Compact bottom control bar (mode switch + context controls + cough/reset) */}
          <div className="explorer-control-bar" aria-label="Explorer controls">
            <div className="explorer-mode-group">
              <div className="mode-switch" role="group" aria-label="Explorer mode">
                <button
                  type="button"
                  className={`mode-switch-btn ${mode === 'parts' ? 'is-active' : ''}`}
                  aria-pressed={mode === 'parts'}
                  onClick={() => handleSelectMode('parts')}
                >
                  Parts
                </button>
                <button
                  type="button"
                  className={`mode-switch-btn ${mode === 'cuts' ? 'is-active' : ''}`}
                  aria-pressed={mode === 'cuts'}
                  onClick={() => handleSelectMode('cuts')}
                >
                  Cut views
                </button>
              </div>

              {mode === 'cuts' && (
                <div className="cut-scroll-strip" role="group" aria-label="Cross-section cuts">
                  {CROSS_SECTIONS.map((sec) => {
                    const isActive = activeSection === sec.id;
                    return (
                      <button
                        key={sec.id}
                        type="button"
                        className={`cut-pill ${isActive ? 'is-active' : ''}`}
                        aria-pressed={isActive}
                        style={
                          isActive
                            ? { backgroundColor: sec.accentColor, borderColor: sec.accentColor, color: '#fff' }
                            : undefined
                        }
                        onClick={() => handleSelectSection(sec.id)}
                      >
                        {sec.buttonLabel}
                      </button>
                    );
                  })}
                </div>
              )}
            </div>

            <div className="explorer-action-row">
              {mode === 'parts' && isolatedPart && (
                <button
                  type="button"
                  className="btn btn-sm btn-ghost"
                  onClick={() => handleIsolatePart(null)}
                >
                  Show all
                </button>
              )}

              <button
                type="button"
                className={`btn btn-sm ${coughActive ? 'btn-alert' : 'btn-primary'}`}
                onClick={handleSimulateCough}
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
