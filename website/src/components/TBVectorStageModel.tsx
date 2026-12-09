import { useEffect, useMemo, useRef } from 'react';
import { ThreeEvent, useFrame } from '@react-three/fiber';
import { useGLTF } from '@react-three/drei';
import * as THREE from 'three';
import { CROSS_SECTIONS, PARTS, PartNodeName } from '../content';
import { createCoughRingMaterial } from '../shaders/coughRingShader';

const MODEL_URL = '/models/tbvector.glb';
useGLTF.setDecoderPath('/draco/');

export type SectionId = '05' | '06' | '07' | '08' | null;

export interface PartBoundInfo {
  center: [number, number, number];
  radius: number;
}

interface ClonedMaterialMeta {
  mat: THREE.MeshStandardMaterial;
  baseColor: THREE.Color;
  baseEmissive: THREE.Color;
  baseEmissiveIntensity: number;
  baseOpacity: number;
  baseTransparent: boolean;
}

interface TBVectorStageModelProps {
  explodeProgress?: number; // 0..1
  focusedPartId?: PartNodeName | null;
  isolatedPartId?: PartNodeName | null;
  hoveredPartId?: PartNodeName | null;
  activeSection?: SectionId;
  sectionSlideProgress?: number; // 0..1
  coughActive?: boolean;
  coughProgress?: number; // 0..1
  onPartClick?: (partId: PartNodeName) => void;
  onPartHover?: (partId: PartNodeName | null) => void;
  onPartBoundsReady?: (bounds: Partial<Record<PartNodeName, PartBoundInfo>>) => void;
}

function easeOutCubic(x: number): number {
  const c = Math.max(0, Math.min(1, x));
  return 1 - Math.pow(1 - c, 3);
}

function findOwnerPartId(obj: THREE.Object3D | null): PartNodeName | null {
  let cur: THREE.Object3D | null = obj;
  while (cur && !cur.name.startsWith('part_')) {
    cur = cur.parent;
  }
  return cur && cur.name.startsWith('part_') ? (cur.name as PartNodeName) : null;
}

function createOutlineMaterial(): THREE.ShaderMaterial {
  return new THREE.ShaderMaterial({
    uniforms: {
      uColor: { value: new THREE.Color('#0d9488') },
      uOpacity: { value: 0.44 },
      uThickness: { value: 0.0014 },
    },
    vertexShader: /* glsl */ `
      uniform float uThickness;
      void main() {
        vec3 n = length(normal) > 0.0001 ? normalize(normal) : vec3(0.0, 1.0, 0.0);
        vec3 displaced = position + n * uThickness;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(displaced, 1.0);
      }
    `,
    fragmentShader: /* glsl */ `
      uniform vec3 uColor;
      uniform float uOpacity;
      void main() {
        gl_FragColor = vec4(uColor, uOpacity);
      }
    `,
    side: THREE.BackSide,
    transparent: true,
    depthWrite: false,
  });
}

export function TBVectorStageModel({
  explodeProgress = 0,
  focusedPartId = null,
  isolatedPartId = null,
  hoveredPartId = null,
  activeSection = null,
  sectionSlideProgress = 1,
  coughActive = false,
  coughProgress = 0,
  onPartClick,
  onPartHover,
  onPartBoundsReady,
}: TBVectorStageModelProps) {
  const gltf = useGLTF(MODEL_URL);
  const groupRef = useRef<THREE.Group>(null);
  const ringMatRef = useRef<THREE.ShaderMaterial | null>(null);

  const {
    clonedScene,
    nodeMap,
    basePosMap,
    partMaterials,
    ledMaterials,
    sectionRemovedMats,
    outlineMeshes,
    outlineMaterial,
    assembledBounds,
  } = useMemo(() => {
    const clone = gltf.scene.clone(true);
    const nMap = new Map<string, THREE.Object3D>();
    const bMap = new Map<string, THREE.Vector3>();
    const pMats = new Map<string, ClonedMaterialMeta[]>();
    const leds: ClonedMaterialMeta[] = [];
    const remMats = new Map<string, THREE.MeshStandardMaterial[]>();
    const partMeshes: Array<{ mesh: THREE.Mesh; partId: PartNodeName }> = [];

    clone.traverse((obj) => {
      if (obj.name) {
        nMap.set(obj.name, obj);
        bMap.set(obj.name, obj.position.clone());
      }
      if ((obj as THREE.Mesh).isMesh) {
        const mesh = obj as THREE.Mesh;
        const srcMats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
        const clonedMats = srcMats.map((src) => {
          const m = src.clone() as THREE.MeshStandardMaterial;
          const meta: ClonedMaterialMeta = {
            mat: m,
            baseColor: m.color ? m.color.clone() : new THREE.Color('#444444'),
            baseEmissive: m.emissive ? m.emissive.clone() : new THREE.Color('#000000'),
            baseEmissiveIntensity: m.emissiveIntensity ?? 1,
            baseOpacity: m.opacity ?? 1,
            baseTransparent: m.transparent ?? false,
          };
          if (m.name === '0,255,0' || m.name === '13,38,62') {
            leds.push(meta);
          }
          return meta;
        });

        mesh.material = clonedMats.length === 1 ? clonedMats[0].mat : clonedMats.map((c) => c.mat);

        // Find owning top-level node name (handles single or grouped glTF primitives)
        let owner: THREE.Object3D | null = mesh;
        while (owner && !owner.name.startsWith('part_') && !owner.name.startsWith('section_')) {
          owner = owner.parent;
        }
        const ownerName = owner?.name || mesh.name;
        if (ownerName) {
          const arr = pMats.get(ownerName) || [];
          arr.push(...clonedMats);
          pMats.set(ownerName, arr);
          if (ownerName.startsWith('part_')) {
            partMeshes.push({ mesh, partId: ownerName as PartNodeName });
          }
          if (ownerName.endsWith('_removed')) {
            const rArr = remMats.get(ownerName) || [];
            rArr.push(...clonedMats.map((c) => c.mat));
            remMats.set(ownerName, rArr);
          }
        }
      }
    });

    // Attach lightweight BackSide outline shells for Explorer part isolation
    const outMat = createOutlineMaterial();
    const outMap = new Map<PartNodeName, THREE.Mesh[]>();
    for (const { mesh, partId } of partMeshes) {
      const shell = new THREE.Mesh(mesh.geometry, outMat);
      shell.visible = false;
      shell.raycast = () => {};
      mesh.add(shell);
      const list = outMap.get(partId) || [];
      list.push(shell);
      outMap.set(partId, list);
    }

    // Measure assembled world bounds of each part for Explorer isolation camera framing
    clone.updateMatrixWorld(true);
    const bounds: Partial<Record<PartNodeName, PartBoundInfo>> = {};
    const box = new THREE.Box3();
    const center = new THREE.Vector3();
    const size = new THREE.Vector3();
    for (const part of PARTS) {
      const obj = nMap.get(part.id);
      if (!obj) continue;
      box.setFromObject(obj);
      box.getCenter(center);
      box.getSize(size);
      bounds[part.id] = {
        center: [center.x, center.y, center.z],
        radius: Math.max(0.03, size.length() * 0.5),
      };
    }

    return {
      clonedScene: clone,
      nodeMap: nMap,
      basePosMap: bMap,
      partMaterials: pMats,
      ledMaterials: leds,
      sectionRemovedMats: remMats,
      outlineMeshes: outMap,
      outlineMaterial: outMat,
      assembledBounds: bounds,
    };
  }, [gltf.scene]);

  useEffect(() => {
    if (onPartBoundsReady) {
      onPartBoundsReady(assembledBounds);
    }
  }, [assembledBounds, onPartBoundsReady]);

  const ringMaterial = useMemo(() => {
    const m = createCoughRingMaterial();
    ringMatRef.current = m;
    return m;
  }, []);

  useEffect(() => {
    return () => {
      for (const list of partMaterials.values()) {
        list.forEach((meta) => meta.mat.dispose());
      }
      outlineMaterial.dispose();
      ringMaterial.dispose();
    };
  }, [partMaterials, outlineMaterial, ringMaterial]);

  // Apply assembly/explosion offsets, cross-section swaps, ghosting, outlines, and LED state
  useEffect(() => {
    const activeSecSpec = activeSection
      ? CROSS_SECTIONS.find((s) => s.id === activeSection) || null
      : null;

    // 1. Default visibility: hide all section_* nodes, show all part_* nodes
    for (const [name, obj] of nodeMap.entries()) {
      if (name.startsWith('section_')) {
        obj.visible = false;
        const base = basePosMap.get(name);
        if (base) obj.position.copy(base);
      } else if (name.startsWith('part_')) {
        obj.visible = true;
      }
    }

    // 2. Apply explosion transforms when no cross-section is locked open
    const effectiveExplode = activeSecSpec ? 0 : explodeProgress;
    const partCount = PARTS.length;

    PARTS.forEach((part, idx) => {
      const obj = nodeMap.get(part.id);
      const base = basePosMap.get(part.id);
      if (!obj || !base) return;

      // Top-to-bottom subtle stagger across 0..1
      const staggerStart = (idx / partCount) * 0.22;
      const localT = Math.max(0, Math.min(1, (effectiveExplode - staggerStart) / (1 - 0.22)));

      if (part.id === 'part_07_front_module' && part.preSlideOffset) {
        // Slide forward along +Z first (0..0.38), then lift & shift sideways (0.35..1.0)
        const slideT = easeOutCubic(Math.min(1, localT / 0.38));
        const liftT = easeOutCubic(Math.max(0, (localT - 0.35) / 0.65));
        obj.position.set(
          base.x + part.explodeOffset[0] * liftT,
          base.y + part.explodeOffset[1] * liftT,
          base.z + part.preSlideOffset[2] * slideT
        );
      } else {
        const eased = easeOutCubic(localT);
        obj.position.set(
          base.x + part.explodeOffset[0] * eased,
          base.y + part.explodeOffset[1] * eased,
          base.z + part.explodeOffset[2] * eased
        );
      }
    });

    // 3. Apply active cross-section node replacements & slide-away removed half (stays visible at ~10% ghost)
    if (activeSecSpec) {
      for (const hiddenPart of activeSecSpec.replacesNodes) {
        const pObj = nodeMap.get(hiddenPart);
        if (pObj) pObj.visible = false;
      }

      const shownObj = nodeMap.get(activeSecSpec.shownNode);
      if (shownObj) shownObj.visible = true;

      const remObj = nodeMap.get(activeSecSpec.removedNode);
      const remBase = basePosMap.get(activeSecSpec.removedNode);
      if (remObj && remBase) {
        const slide = easeOutCubic(sectionSlideProgress);
        remObj.visible = true;
        remObj.position.set(
          remBase.x + activeSecSpec.removedSlide[0] * slide,
          remBase.y + activeSecSpec.removedSlide[1] * slide,
          remBase.z + activeSecSpec.removedSlide[2] * slide
        );
        const mats = sectionRemovedMats.get(activeSecSpec.removedNode) || [];
        mats.forEach((m) => {
          m.transparent = true;
          m.depthWrite = false;
          m.opacity = 1 - 0.9 * slide; // Settles at 0.10 ghost opacity
        });
      }
    }

    // 4. Scroll-tour focus dimming, Explorer part isolation (12% ghost + outline), and hover highlight
    PARTS.forEach((part) => {
      const metas = partMaterials.get(part.id) || [];
      const shells = outlineMeshes.get(part.id) || [];

      const isIsolated = isolatedPartId === part.id;
      const isGhostOther = isolatedPartId !== null && isolatedPartId !== part.id;
      const isTourDimmed =
        isolatedPartId === null && focusedPartId !== null && focusedPartId !== part.id;
      const isTourFocused = focusedPartId === part.id;
      const isHovered = hoveredPartId === part.id && !isIsolated;

      shells.forEach((sh) => {
        sh.visible = isIsolated;
      });

      metas.forEach((meta) => {
        const isDisplayOrLed = meta.mat.name === '0,255,0' || meta.mat.name === '13,38,62';
        if (isGhostOther) {
          meta.mat.transparent = true;
          meta.mat.opacity = 0.12;
          meta.mat.depthWrite = false;
        } else if (isTourDimmed) {
          meta.mat.transparent = true;
          meta.mat.opacity = 0.24;
          meta.mat.depthWrite = false;
        } else {
          meta.mat.transparent = meta.baseTransparent;
          meta.mat.opacity = meta.baseOpacity;
          meta.mat.depthWrite = true;
        }

        if (!isDisplayOrLed) {
          if (isHovered) {
            meta.mat.emissive.set('#14b8a6');
            meta.mat.emissiveIntensity = 0.22;
          } else if (isIsolated || isTourFocused) {
            meta.mat.emissive.set('#0f766e');
            meta.mat.emissiveIntensity = 0.14;
          } else {
            meta.mat.emissive.copy(meta.baseEmissive);
            meta.mat.emissiveIntensity = meta.baseEmissiveIntensity;
          }
        }
      });
    });

    // 5. LED & Display state (green idle vs red cough detected)
    ledMaterials.forEach((meta) => {
      if (coughActive) {
        meta.mat.color.set(meta.mat.name === '0,255,0' ? '#ff2a2a' : '#7f1d1d');
        meta.mat.emissive.set('#ef4444');
        meta.mat.emissiveIntensity = meta.mat.name === '0,255,0' ? 2.6 : 1.7;
      } else {
        meta.mat.color.copy(meta.baseColor);
        meta.mat.emissive.copy(meta.baseEmissive);
        meta.mat.emissiveIntensity = meta.baseEmissiveIntensity;
      }
    });
  }, [
    nodeMap,
    basePosMap,
    partMaterials,
    ledMaterials,
    sectionRemovedMats,
    outlineMeshes,
    explodeProgress,
    focusedPartId,
    isolatedPartId,
    hoveredPartId,
    activeSection,
    sectionSlideProgress,
    coughActive,
  ]);

  // Animate shader ring uniforms when cough simulation is active
  useFrame((state) => {
    if (ringMatRef.current) {
      ringMatRef.current.uniforms.uTime.value = state.clock.getElapsedTime();
      ringMatRef.current.uniforms.uProgress.value = coughActive ? Math.max(0.08, coughProgress) : 0;
    }
  });

  return (
    <group ref={groupRef}>
      <primitive
        object={clonedScene}
        onPointerOver={(e: ThreeEvent<PointerEvent>) => {
          if (!onPartHover) return;
          const partId = findOwnerPartId(e.object);
          if (partId) {
            e.stopPropagation();
            onPartHover(partId);
          }
        }}
        onPointerOut={(e: ThreeEvent<PointerEvent>) => {
          if (!onPartHover) return;
          e.stopPropagation();
          onPartHover(null);
        }}
        onClick={(e: ThreeEvent<MouseEvent>) => {
          if (!onPartClick || e.delta > 5) return;
          const partId = findOwnerPartId(e.object);
          if (partId) {
            e.stopPropagation();
            onPartClick(partId);
          }
        }}
      />

      {/* Custom GLSL Shader plane positioned in front of 07 Front Module */}
      {coughActive && (
        <mesh position={[0.0145, -0.027, 0.165]} material={ringMaterial}>
          <planeGeometry args={[0.34, 0.34]} />
        </mesh>
      )}
    </group>
  );
}
