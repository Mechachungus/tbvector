import { Suspense, useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { Environment, Html, Lightformer, OrbitControls, useGLTF } from '@react-three/drei';
import { SkeletonUtils } from 'three-stdlib';
import type { OrbitControls as OrbitControlsImpl } from 'three-stdlib';
import * as THREE from 'three';
import { DEMO_SECTION_CONTENT } from '../content';
import {
  useInView,
  useIsMobile,
  usePrefersReducedMotion,
  useWebGLSupport,
} from '../hooks/useEnvironmentChecks';
import { TBVectorStageModel } from './TBVectorStageModel';

const ENV_MODEL_URL = '/models/scene1-env.glb';
useGLTF.setDecoderPath('/draco/');

// Verified world coordinates from master.blend Scene 1 (glTF Y-up meters)
const MOUTH_WORLD_POS: [number, number, number] = [0.0, 1.668, 0.125];
const COUGH_DETECT_TIME_SEC = 2.333;
const CONE_RADIUS_M = 1.0;
const CONE_HALF_ANGLE_DEG = 45.0; // Quarter-circle (90 deg total horizontal cone)

const DEFAULT_DEV_POS: [number, number, number] = [-0.60, 1.54, 0.51];
const DEFAULT_DEV_YAW_DEG = 158;

type LightingPresetId = 'daylight' | 'warm' | 'triage';
type PovPresetId = 'device' | 'wide' | 'visitor' | 'top';
type PlayState = 'idle' | 'playing' | 'ended';
type CoughStatus = 'standby' | 'detected' | 'missed';

interface PovSpec {
  id: PovPresetId;
  label: string;
  position: [number, number, number];
  target: [number, number, number];
}

const POV_PRESETS: PovSpec[] = [
  {
    id: 'device',
    label: 'Device POV',
    position: [0.24, 1.72, 0.96],
    target: [-0.32, 1.48, 0.22],
  },
  {
    id: 'wide',
    label: 'Wide Room',
    position: [2.15, 1.85, 1.75],
    target: [0.15, 1.25, 0.05],
  },
  {
    id: 'visitor',
    label: 'Visitor POV',
    position: [0.36, 1.78, -1.18],
    target: [-0.38, 1.52, 0.35],
  },
  {
    id: 'top',
    label: 'Top Overview',
    position: [-0.15, 3.65, 0.65],
    target: [-0.25, 1.25, 0.15],
  },
];

const LIGHTING_PRESETS: Record<
  LightingPresetId,
  {
    label: string;
    bg: string;
    ambientColor: string;
    ambientBase: number;
    hemiSky: string;
    hemiGround: string;
    hemiBase: number;
    sunColor: string;
    sunBase: number;
    ceilingColor: string;
    ceilingBase: number;
  }
> = {
  daylight: {
    label: 'Daylight Clinic',
    bg: '#dce6e4',
    ambientColor: '#f3f8f7',
    ambientBase: 0.48,
    hemiSky: '#f4fbfa',
    hemiGround: '#c9d7d3',
    hemiBase: 0.65,
    sunColor: '#fff9ef',
    sunBase: 1.55,
    ceilingColor: '#ffffff',
    ceilingBase: 1.05,
  },
  warm: {
    label: 'Warm Evening',
    bg: '#dcd8cf',
    ambientColor: '#ffe9cf',
    ambientBase: 0.42,
    hemiSky: '#ffe4c4',
    hemiGround: '#8d7d6e',
    hemiBase: 0.55,
    sunColor: '#ffba6a',
    sunBase: 1.35,
    ceilingColor: '#ffdcb4',
    ceilingBase: 0.95,
  },
  triage: {
    label: 'Low-Light Triage',
    bg: '#1c2a33',
    ambientColor: '#88b4c4',
    ambientBase: 0.22,
    hemiSky: '#689db2',
    hemiGround: '#1a2730',
    hemiBase: 0.32,
    sunColor: '#d9f4f2',
    sunBase: 1.75,
    ceilingColor: '#9be7df',
    ceilingBase: 0.48,
  },
};

function computeDetectionMetrics(devPos: [number, number, number], devYawDeg: number) {
  const dx = MOUTH_WORLD_POS[0] - devPos[0];
  const dy = MOUTH_WORLD_POS[1] - devPos[1];
  const dz = MOUTH_WORLD_POS[2] - devPos[2];
  const dist = Math.hypot(dx, dy, dz);

  const yawRad = THREE.MathUtils.degToRad(devYawDeg);
  const fwdX = Math.sin(yawRad);
  const fwdZ = Math.cos(yawRad);
  const dot = (dx * fwdX + dz * fwdZ) / Math.max(1e-5, dist);
  const angleDeg = THREE.MathUtils.radToDeg(Math.acos(Math.max(-1, Math.min(1, dot))));
  const inZone = dist <= CONE_RADIUS_M && angleDeg <= CONE_HALF_ANGLE_DEG;

  return { dist, angleDeg, inZone };
}

/**
 * Smooth closed 3D volumetric quarter-circle detection cone (1.0 m radius, 90° horizontal span).
 * Single continuous outer shell (top slope, bottom slope, curved 1 m outer wall, ±45° side walls)
 * with no internal dividing sheets, plus a crisp perimeter arc outline.
 */
function DetectionCone({
  color,
  opacity,
}: {
  color: string;
  opacity: number;
}) {
  const { volumeGeo, outlineGeo } = useMemo(() => {
    const segs = 32;
    const halfRad = THREE.MathUtils.degToRad(CONE_HALF_ANGLE_DEG);
    const halfH = 0.24; // Subtle ±0.24 m vertical spread at 1.0 m range
    const halfApex = 0.025; // Clean 5 cm origin mouth height at front sensor

    const pos: number[] = [];
    const perimPts: THREE.Vector3[] = [new THREE.Vector3(0, 0, 0)];

    for (let i = 0; i < segs; i++) {
      const a0 = -halfRad + (i / segs) * (2 * halfRad);
      const a1 = -halfRad + ((i + 1) / segs) * (2 * halfRad);
      const x0 = CONE_RADIUS_M * Math.sin(a0);
      const z0 = CONE_RADIUS_M * Math.cos(a0);
      const x1 = CONE_RADIUS_M * Math.sin(a1);
      const z1 = CONE_RADIUS_M * Math.cos(a1);

      // Top cone surface
      pos.push(0, halfApex, 0, x0, halfH, z0, x1, halfH, z1);
      // Bottom cone surface
      pos.push(0, -halfApex, 0, x1, -halfH, z1, x0, -halfH, z0);
      // Outer curved 1.0 m cylindrical arc wall
      pos.push(x0, halfH, z0, x0, -halfH, z0, x1, -halfH, z1);
      pos.push(x0, halfH, z0, x1, -halfH, z1, x1, halfH, z1);

      if (i === 0) perimPts.push(new THREE.Vector3(x0, 0, z0));
      perimPts.push(new THREE.Vector3(x1, 0, z1));
    }
    perimPts.push(new THREE.Vector3(0, 0, 0));

    // Left (-45°) and right (+45°) radial side walls closing the wedge
    const lx = CONE_RADIUS_M * Math.sin(-halfRad);
    const lz = CONE_RADIUS_M * Math.cos(-halfRad);
    const rx = CONE_RADIUS_M * Math.sin(halfRad);
    const rz = CONE_RADIUS_M * Math.cos(halfRad);

    pos.push(0, halfApex, 0, 0, -halfApex, 0, lx, -halfH, lz);
    pos.push(0, halfApex, 0, lx, -halfH, lz, lx, halfH, lz);

    pos.push(0, halfApex, 0, rx, -halfH, rz, 0, -halfApex, 0);
    pos.push(0, halfApex, 0, rx, halfH, rz, rx, -halfH, rz);

    const vGeo = new THREE.BufferGeometry();
    vGeo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    vGeo.computeVertexNormals();

    const lGeo = new THREE.BufferGeometry().setFromPoints(perimPts);
    return { volumeGeo: vGeo, outlineGeo: lGeo };
  }, []);

  useEffect(() => {
    return () => {
      volumeGeo.dispose();
      outlineGeo.dispose();
    };
  }, [volumeGeo, outlineGeo]);

  return (
    <group>
      <mesh geometry={volumeGeo} renderOrder={2}>
        <meshBasicMaterial
          color={color}
          transparent
          opacity={opacity}
          side={THREE.DoubleSide}
          depthWrite={false}
        />
      </mesh>
      <lineLoop geometry={outlineGeo}>
        <lineBasicMaterial color={color} transparent opacity={Math.min(0.85, opacity * 4.5)} />
      </lineLoop>
    </group>
  );
}

interface Scene1ContentProps {
  playState: PlayState;
  playNonce: number;
  devPos: [number, number, number];
  devYawDeg: number;
  showCone: boolean;
  lightingPreset: LightingPresetId;
  sunScale: number;
  fillScale: number;
  coughStatus: CoughStatus;
  onReachCoughFrame: () => void;
  onFinishClip: () => void;
}

function Scene1Content({
  playState,
  playNonce,
  devPos,
  devYawDeg,
  showCone,
  lightingPreset,
  sunScale,
  fillScale,
  coughStatus,
  onReachCoughFrame,
  onFinishClip,
}: Scene1ContentProps) {
  const gltf = useGLTF(ENV_MODEL_URL);
  const mixerRef = useRef<THREE.AnimationMixer | null>(null);
  const actionRef = useRef<THREE.AnimationAction | null>(null);
  const evaluatedRef = useRef(false);
  const finishedRef = useRef(false);
  const [coughProgress, setCoughProgress] = useState(0);

  const envScene = useMemo(() => {
    const clone = SkeletonUtils.clone(gltf.scene);
    clone.traverse((obj) => {
      if ((obj as THREE.SkinnedMesh).isSkinnedMesh) {
        obj.frustumCulled = false;
      }
      if ((obj as THREE.Mesh).isMesh) {
        const mesh = obj as THREE.Mesh;
        const mats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
        mats.forEach((m) => {
          const mat = m as THREE.MeshStandardMaterial;
          if (mat.name.toLowerCase().includes('glass') || mat.transparent) {
            mat.transparent = true;
            mat.opacity = Math.min(mat.opacity || 0.24, 0.28);
            mat.depthWrite = false;
          }
        });
      }
    });
    return clone;
  }, [gltf.scene]);

  useEffect(() => {
    const mixer = new THREE.AnimationMixer(envScene);
    mixerRef.current = mixer;
    const clip =
      gltf.animations.find((a) => a.name === 'Scene1_WalkAndCough') || gltf.animations[0];
    if (clip) {
      const act = mixer.clipAction(clip);
      act.setLoop(THREE.LoopOnce, 1);
      act.clampWhenFinished = true;
      act.play();
      act.paused = true;
      act.time = 0;
      mixer.update(0);
      actionRef.current = act;
    }
    return () => {
      mixer.stopAllAction();
      mixerRef.current = null;
      actionRef.current = null;
    };
  }, [envScene, gltf.animations]);

  // Reset / Play / Stop transitions cleanly from the exact same spot
  useEffect(() => {
    const mixer = mixerRef.current;
    const act = actionRef.current;
    if (!mixer || !act) return;

    if (playState === 'idle') {
      evaluatedRef.current = false;
      finishedRef.current = false;
      act.reset();
      act.time = 0;
      act.paused = true;
      act.play();
      mixer.update(0);
      setCoughProgress(0);
    } else if (playState === 'playing') {
      evaluatedRef.current = false;
      finishedRef.current = false;
      act.reset();
      act.time = 0;
      act.paused = false;
      act.play();
      mixer.update(0);
      setCoughProgress(0);
    }
  }, [playState, playNonce]);

  useFrame((_, delta) => {
    const mixer = mixerRef.current;
    const act = actionRef.current;
    if (!mixer || !act || playState !== 'playing') return;

    mixer.update(Math.min(delta, 0.05));
    const t = act.time;

    if (t >= COUGH_DETECT_TIME_SEC && !evaluatedRef.current) {
      evaluatedRef.current = true;
      onReachCoughFrame();
    }

    if (t >= COUGH_DETECT_TIME_SEC - 0.15 && coughStatus === 'detected') {
      const dur = Math.max(0.5, act.getClip().duration - COUGH_DETECT_TIME_SEC);
      setCoughProgress(Math.min(1, (t - COUGH_DETECT_TIME_SEC + 0.15) / dur));
    }

    const dur = act.getClip().duration;
    if (t >= dur - 0.01 && !finishedRef.current) {
      finishedRef.current = true;
      act.paused = true;
      onFinishClip();
    }
  });

  const lp = LIGHTING_PRESETS[lightingPreset];
  const { inZone } = computeDetectionMetrics(devPos, devYawDeg);
  const coneColor =
    coughStatus === 'detected' ? '#dc2626' : inZone ? '#0d9488' : '#64748b';
  const coneOpacity = coughStatus === 'detected' ? 0.19 : inZone ? 0.13 : 0.08;

  return (
    <>
      <color attach="background" args={[lp.bg]} />

      {/* Self-hosted procedural reflections so dark hardware & character read clearly */}
      <Environment resolution={64} frames={1}>
        <Lightformer
          form="rect"
          intensity={1.6}
          color="#ffffff"
          position={[0, 3.5, 1.0]}
          rotation={[Math.PI / 2, 0, 0]}
          scale={[6, 6, 1]}
        />
        <Lightformer
          form="rect"
          intensity={1.1}
          color="#e4f3f0"
          position={[2.5, 1.5, 1.5]}
          rotation={[0, -Math.PI / 2, 0]}
          scale={[4, 3, 1]}
        />
      </Environment>

      {/* Customizable Clinic Lighting Rig */}
      <ambientLight intensity={lp.ambientBase * fillScale} color={lp.ambientColor} />
      <hemisphereLight args={[lp.hemiSky, lp.hemiGround, lp.hemiBase * fillScale]} />
      <directionalLight
        position={[-5.0, 3.8, -2.4]}
        intensity={lp.sunBase * sunScale}
        color={lp.sunColor}
      />
      <pointLight
        position={[0.0, 2.75, -0.2]}
        intensity={lp.ceilingBase * fillScale * 2.4}
        distance={8.5}
        decay={1.4}
        color={lp.ceilingColor}
      />
      <pointLight
        position={[0.0, 2.75, -3.4]}
        intensity={lp.ceilingBase * fillScale * 1.8}
        distance={8.0}
        decay={1.4}
        color={lp.ceilingColor}
      />

      {/* Baked Scene 1 Clinic Room + Walking & Coughing Low-Poly Character */}
      <primitive object={envScene} />

      {/* Movable & Rotatable TBVector Device + 1m x 90° Directional Cone */}
      <group
        position={devPos}
        rotation={[0, THREE.MathUtils.degToRad(devYawDeg), 0]}
      >
        {/* Offset so the front display/microphone module sits directly at devPos */}
        <group scale={1.5}>
          <group position={[-0.0145, 0.0272, -0.148]}>
            <TBVectorStageModel
              explodeProgress={0}
              coughActive={coughStatus === 'detected'}
              coughProgress={coughStatus === 'detected' ? Math.max(0.18, coughProgress) : 0}
            />
          </group>
        </group>

        {showCone && <DetectionCone color={coneColor} opacity={coneOpacity} />}

        {coughStatus === 'detected' && (
          <Html position={[0, 0.24, 0.04]} center distanceFactor={2.6}>
            <div className="detected-badge-3d" role="status" aria-live="polite">
              Cough detected
            </div>
          </Html>
        )}
        {coughStatus === 'missed' && (
          <Html position={[0, 0.24, 0.04]} center distanceFactor={2.6}>
            <div className="missed-badge-3d" role="status" aria-live="polite">
              Out of 1 m / 90° zone
            </div>
          </Html>
        )}
      </group>
    </>
  );
}

function DemoCameraRig({
  povPos,
  povTarget,
  povTrigger,
  orbitEnabled,
  zoomEnabled,
}: {
  povPos: [number, number, number];
  povTarget: [number, number, number];
  povTrigger: number;
  orbitEnabled: boolean;
  zoomEnabled: boolean;
}) {
  const controlsRef = useRef<OrbitControlsImpl | null>(null);
  const { camera } = useThree();
  const transitioning = useRef(false);
  const goalPos = useMemo(() => new THREE.Vector3(...povPos), []);
  const goalTgt = useMemo(() => new THREE.Vector3(...povTarget), []);

  useEffect(() => {
    goalPos.set(...povPos);
    goalTgt.set(...povTarget);
    if (povTrigger === 0) {
      camera.position.copy(goalPos);
      if (controlsRef.current) {
        controlsRef.current.target.copy(goalTgt);
        controlsRef.current.update();
      }
      return;
    }
    transitioning.current = true;
  }, [povPos, povTarget, povTrigger, camera, goalPos, goalTgt]);

  useFrame((_, delta) => {
    if (!transitioning.current || !controlsRef.current) return;
    const alpha = 1 - Math.exp(-delta * 6.5);
    camera.position.lerp(goalPos, alpha);
    controlsRef.current.target.lerp(goalTgt, alpha);
    controlsRef.current.update();
    if (
      camera.position.distanceTo(goalPos) < 0.01 &&
      controlsRef.current.target.distanceTo(goalTgt) < 0.01
    ) {
      transitioning.current = false;
    }
  });

  return (
    <OrbitControls
      ref={controlsRef}
      makeDefault
      enabled={orbitEnabled}
      enableZoom={zoomEnabled}
      enablePan
      enableDamping
      dampingFactor={0.08}
      minDistance={0.45}
      maxDistance={6.2}
      maxPolarAngle={Math.PI * 0.49}
      target={povTarget}
      onStart={() => {
        transitioning.current = false;
      }}
    />
  );
}

export function InteractiveDemoSection() {
  const { ref: sectionRef, inView } = useInView('280px 0px');
  const stageRef = useRef<HTMLDivElement | null>(null);
  const webglSupported = useWebGLSupport();
  const isMobile = useIsMobile();
  const reducedMotion = usePrefersReducedMotion();

  const [playState, setPlayState] = useState<PlayState>('idle');
  const [playNonce, setPlayNonce] = useState(0);
  const [coughStatus, setCoughStatus] = useState<CoughStatus>('standby');

  const [devPos, setDevPos] = useState<[number, number, number]>(DEFAULT_DEV_POS);
  const [devYawDeg, setDevYawDeg] = useState<number>(DEFAULT_DEV_YAW_DEG);
  const [showCone, setShowCone] = useState(true);

  const [lightingPreset, setLightingPreset] = useState<LightingPresetId>('daylight');
  const [sunScale, setSunScale] = useState(1.0);
  const [fillScale, setFillScale] = useState(1.0);

  const [povId, setPovId] = useState<PovPresetId>('device');
  const [povTrigger, setPovTrigger] = useState(0);
  const [showGuide, setShowGuide] = useState(false);

  // Scroll-hijack protection matching ExplorerSection
  const [desktopEngaged, setDesktopEngaged] = useState(false);
  const [ctrlPressed, setCtrlPressed] = useState(false);
  const [touchInteractive, setTouchInteractive] = useState(false);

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

  useEffect(() => {
    if (!desktopEngaged) return;
    const onDocDown = (e: PointerEvent) => {
      if (stageRef.current && !stageRef.current.contains(e.target as Node)) {
        setDesktopEngaged(false);
      }
    };
    document.addEventListener('pointerdown', onDocDown);
    return () => document.removeEventListener('pointerdown', onDocDown);
  }, [desktopEngaged]);

  const activePov = POV_PRESETS.find((p) => p.id === povId) || POV_PRESETS[0];
  const { dist, angleDeg, inZone } = computeDetectionMetrics(devPos, devYawDeg);

  // Keep latest geometry metrics accessible without restarting playback mid-run
  const metricsRef = useRef({ inZone });
  metricsRef.current = { inZone };

  const handlePlay = useCallback(() => {
    setCoughStatus('standby');
    setPlayState('playing');
    setPlayNonce((n) => n + 1);
  }, []);

  const handleStop = useCallback(() => {
    setPlayState('idle');
    setCoughStatus('standby');
  }, []);

  const handleReachCoughFrame = useCallback(() => {
    setCoughStatus(metricsRef.current.inZone ? 'detected' : 'missed');
  }, []);

  const handleFinishClip = useCallback(() => {
    setPlayState('ended');
  }, []);

  const handleSelectPov = useCallback((id: PovPresetId) => {
    setPovId(id);
    setPovTrigger((n) => n + 1);
  }, []);

  const handleResetDevice = useCallback(() => {
    setDevPos(DEFAULT_DEV_POS);
    setDevYawDeg(DEFAULT_DEV_YAW_DEG);
    setCoughStatus('standby');
  }, []);

  const orbitEnabled = isMobile ? touchInteractive : true;
  const zoomEnabled = isMobile ? touchInteractive : desktopEngaged || ctrlPressed;

  return (
    <section id="demo" ref={sectionRef} className="section-pad">
      <div className="container">
        <div className="section-header-row">
          <div>
            <p className="eyebrow">{DEMO_SECTION_CONTENT.eyebrow}</p>
            <h2 className="section-title">{DEMO_SECTION_CONTENT.title}</h2>
          </div>
          <span className="concept-badge">{DEMO_SECTION_CONTENT.badge}</span>
        </div>

        <div
          ref={stageRef}
          className={`demo-3d-shell ${isMobile && !touchInteractive ? 'touch-locked' : ''}`}
          onPointerDown={() => {
            if (!isMobile) setDesktopEngaged(true);
          }}
        >
          <div className="demo-canvas-wrap">
            {!webglSupported ? (
              <div className="fallback-card">
                <img
                  src="/video/scene1-poster.jpg"
                  alt="Scene 1 reception cough detection still"
                  className="fallback-img"
                />
                <p className="fallback-note">
                  Interactive 3D demo requires WebGL. Static Scene 1 frame shown instead.
                </p>
              </div>
            ) : inView ? (
              <Suspense fallback={<div className="stage-loading">Loading 3D reception room…</div>}>
                <Canvas
                  dpr={[1, isMobile ? 1.5 : 2]}
                  camera={{ position: activePov.position, fov: 44, near: 0.05, far: 40 }}
                  gl={{ antialias: true }}
                >
                  <DemoCameraRig
                    povPos={activePov.position}
                    povTarget={activePov.target}
                    povTrigger={povTrigger}
                    orbitEnabled={orbitEnabled}
                    zoomEnabled={zoomEnabled}
                  />
                  <Scene1Content
                    playState={playState}
                    playNonce={playNonce}
                    devPos={devPos}
                    devYawDeg={devYawDeg}
                    showCone={showCone}
                    lightingPreset={lightingPreset}
                    sunScale={sunScale}
                    fillScale={fillScale}
                    coughStatus={coughStatus}
                    onReachCoughFrame={handleReachCoughFrame}
                    onFinishClip={handleFinishClip}
                  />
                </Canvas>
              </Suspense>
            ) : (
              <div className="stage-loading">3D scene paused while offscreen</div>
            )}

            {/* Playback & Live Detection Status HUD */}
            <div className="demo-hud-top-left">
              <div className="demo-transport">
                <button
                  type="button"
                  className="btn btn-primary btn-sm"
                  onClick={handlePlay}
                  aria-label="Play walk and cough sequence from start"
                >
                  {playState === 'playing' ? 'Restart' : playState === 'ended' ? 'Replay' : 'Play'}
                </button>
                <button
                  type="button"
                  className="btn btn-ghost btn-sm"
                  onClick={handleStop}
                  disabled={playState === 'idle' && coughStatus === 'standby'}
                  aria-label="Stop and reset character to starting mark"
                >
                  Stop
                </button>
              </div>

              <div
                className={`cone-status-pill ${
                  coughStatus === 'detected'
                    ? 'is-detected'
                    : coughStatus === 'missed'
                      ? 'is-missed'
                      : inZone
                        ? 'is-in-zone'
                        : 'is-out-zone'
                }`}
                role="status"
                aria-live="polite"
              >
                {coughStatus === 'detected'
                  ? 'Cough detected (inside 1 m × 90° cone)'
                  : coughStatus === 'missed'
                    ? `Missed (${dist.toFixed(2)} m · ${Math.round(angleDeg)}° outside 1 m / ±45° cone)`
                    : `${dist.toFixed(2)} m · ${Math.round(angleDeg)}° (${inZone ? 'inside 1 m × 90° zone' : 'outside 1 m / ±45° cone'})`}
              </div>
            </div>

            {isMobile && !touchInteractive && webglSupported && (
              <button
                type="button"
                className="tap-interact-btn"
                onClick={() => setTouchInteractive(true)}
              >
                Tap to orbit 3D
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

            {!isMobile && webglSupported && (
              <div className="zoom-hint-pill" aria-hidden="true">
                {zoomEnabled ? 'Scroll to zoom · Drag to orbit' : 'Drag to orbit · Click or Ctrl+scroll to zoom'}
              </div>
            )}
          </div>

          {/* Interactive Customization Panels: POV, Device Placement, Lighting */}
          <div className="demo-controls-grid" aria-label="3D simulation controls">
            {/* Column 1: Camera POV */}
            <div className="demo-control-card">
              <div className="demo-card-head">
                <h3>Camera POV</h3>
                <label className="cone-toggle-label">
                  <input
                    type="checkbox"
                    checked={showCone}
                    onChange={(e) => setShowCone(e.target.checked)}
                  />
                  Show 1 m × 90° cone
                </label>
              </div>
              <div className="pov-pill-row" role="group" aria-label="Camera points of view">
                {POV_PRESETS.map((p) => (
                  <button
                    key={p.id}
                    type="button"
                    className={`cut-pill ${povId === p.id ? 'is-active' : ''}`}
                    aria-pressed={povId === p.id}
                    onClick={() => handleSelectPov(p.id)}
                  >
                    {p.label}
                  </button>
                ))}
              </div>
            </div>

            {/* Column 2: Device Placement & Aim */}
            <div className="demo-control-card">
              <div className="demo-card-head">
                <h3>Device Placement (1 m / 90° Cone)</h3>
                <button type="button" className="btn btn-ghost btn-xs" onClick={handleResetDevice}>
                  Default spot
                </button>
              </div>
              <div className="demo-sliders">
                <label className="demo-slider-row">
                  <span>Left / Right (X)</span>
                  <input
                    type="range"
                    min={-1.4}
                    max={1.1}
                    step={0.05}
                    value={devPos[0]}
                    onChange={(e) => setDevPos([Number(e.target.value), devPos[1], devPos[2]])}
                  />
                  <span className="mono-value">{devPos[0].toFixed(2)}m</span>
                </label>
                <label className="demo-slider-row">
                  <span>Height (Y)</span>
                  <input
                    type="range"
                    min={1.05}
                    max={2.15}
                    step={0.05}
                    value={devPos[1]}
                    onChange={(e) => setDevPos([devPos[0], Number(e.target.value), devPos[2]])}
                  />
                  <span className="mono-value">{devPos[1].toFixed(2)}m</span>
                </label>
                <label className="demo-slider-row">
                  <span>Depth (Z)</span>
                  <input
                    type="range"
                    min={-0.65}
                    max={1.25}
                    step={0.05}
                    value={devPos[2]}
                    onChange={(e) => setDevPos([devPos[0], devPos[1], Number(e.target.value)])}
                  />
                  <span className="mono-value">{devPos[2].toFixed(2)}m</span>
                </label>
                <label className="demo-slider-row">
                  <span>Aim Angle</span>
                  <input
                    type="range"
                    min={0}
                    max={360}
                    step={2}
                    value={devYawDeg}
                    onChange={(e) => setDevYawDeg(Number(e.target.value))}
                  />
                  <span className="mono-value">{devYawDeg}°</span>
                </label>
              </div>
            </div>

            {/* Column 3: Lighting Effects */}
            <div className="demo-control-card">
              <div className="demo-card-head">
                <h3>Lighting Effects</h3>
              </div>
              <div className="pov-pill-row" role="group" aria-label="Lighting presets">
                {(Object.keys(LIGHTING_PRESETS) as LightingPresetId[]).map((id) => (
                  <button
                    key={id}
                    type="button"
                    className={`cut-pill ${lightingPreset === id ? 'is-active' : ''}`}
                    aria-pressed={lightingPreset === id}
                    onClick={() => setLightingPreset(id)}
                  >
                    {LIGHTING_PRESETS[id].label}
                  </button>
                ))}
              </div>
              <div className="demo-sliders">
                <label className="demo-slider-row">
                  <span>Sun / Key</span>
                  <input
                    type="range"
                    min={0}
                    max={2}
                    step={0.1}
                    value={sunScale}
                    onChange={(e) => setSunScale(Number(e.target.value))}
                  />
                  <span className="mono-value">{Math.round(sunScale * 100)}%</span>
                </label>
                <label className="demo-slider-row">
                  <span>Room Fill</span>
                  <input
                    type="range"
                    min={0.2}
                    max={1.8}
                    step={0.1}
                    value={fillScale}
                    onChange={(e) => setFillScale(Number(e.target.value))}
                  />
                  <span className="mono-value">{Math.round(fillScale * 100)}%</span>
                </label>
              </div>
            </div>
          </div>

          <div className="video-caption-bar">
            <p>
              {DEMO_SECTION_CONTENT.caption}
              {reducedMotion ? ' (Animations play only when you click Play.)' : ''}
            </p>
            <div className="video-caption-actions">
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                aria-expanded={showGuide}
                onClick={() => setShowGuide((v) => !v)}
              >
                {showGuide ? 'Hide Scene Guide' : 'Scene Guide'}
              </button>
            </div>
          </div>

          {showGuide && (
            <p className="video-transcript" role="region" aria-label="Interactive scene description">
              {DEMO_SECTION_CONTENT.transcript}
            </p>
          )}
        </div>
      </div>
    </section>
  );
}
