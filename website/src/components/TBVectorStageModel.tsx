import { useEffect, useMemo, useRef } from 'react';
import { useGLTF } from '@react-three/drei';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';
import { CROSS_SECTIONS, PARTS, PartNodeName } from '../content';
import { createCoughRingMaterial } from '../shaders/coughRingShader';

const MODEL_URL = '/models/tbvector.glb';
useGLTF.setDecoderPath('/draco/');

export type SectionId = '05' | '06' | '07' | '08' | null;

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
  activeSection?: SectionId;
  sectionSlideProgress?: number; // 0..1
  coughActive?: boolean;
  coughProgress?: number; // 0..1
  onPartClick?: (partId: PartNodeName) => void;
}

function easeOutCubic(x: number): number {
  const c = Math.max(0, Math.min(1, x));
  return 1 - Math.pow(1 - c, 3);
}

export function TBVectorStageModel({
  explodeProgress = 0,
  focusedPartId = null,
  activeSection = null,
  sectionSlideProgress = 1,
  coughActive = false,
  coughProgress = 0,
  onPartClick,
}: TBVectorStageModelProps) {
  const gltf = useGLTF(MODEL_URL);
  const groupRef = useRef<THREE.Group>(null);
  const ringMatRef = useRef<THREE.ShaderMaterial | null>(null);

  const { clonedScene, nodeMap, basePosMap, partMaterials, ledMaterials, sectionRemovedMats } =
    useMemo(() => {
      const clone = gltf.scene.clone(true);
      const nMap = new Map<string, THREE.Object3D>();
      const bMap = new Map<string, THREE.Vector3>();
      const pMats = new Map<string, ClonedMaterialMeta[]>();
      const leds: ClonedMaterialMeta[] = [];
      const remMats = new Map<string, THREE.MeshStandardMaterial[]>();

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
            if (ownerName.endsWith('_removed')) {
              const rArr = remMats.get(ownerName) || [];
              rArr.push(...clonedMats.map((c) => c.mat));
              remMats.set(ownerName, rArr);
            }
          }
        }
      });

      return {
        clonedScene: clone,
        nodeMap: nMap,
        basePosMap: bMap,
        partMaterials: pMats,
        ledMaterials: leds,
        sectionRemovedMats: remMats,
      };
    }, [gltf.scene]);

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
      ringMaterial.dispose();
    };
  }, [partMaterials, ringMaterial]);

  // Apply assembly/explosion offsets, cross-section node swaps, dimming, and LED state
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

    // 3. Apply active cross-section node replacements & slide-away removed half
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
        remObj.visible = sectionSlideProgress < 0.96;
        remObj.position.set(
          remBase.x + activeSecSpec.removedSlide[0] * slide,
          remBase.y + activeSecSpec.removedSlide[1] * slide,
          remBase.z + activeSecSpec.removedSlide[2] * slide
        );
        const mats = sectionRemovedMats.get(activeSecSpec.removedNode) || [];
        mats.forEach((m) => {
          m.transparent = true;
          m.opacity = Math.max(0, 1 - slide * 1.15);
        });
      }
    }

    // 4. Focus highlighting / dimming during Scroll Tour
    PARTS.forEach((part) => {
      const metas = partMaterials.get(part.id) || [];
      const isDimmed = focusedPartId !== null && focusedPartId !== part.id;
      const isFocused = focusedPartId === part.id;

      metas.forEach((meta) => {
        const isDisplayOrLed = meta.mat.name === '0,255,0' || meta.mat.name === '13,38,62';
        if (isDimmed) {
          meta.mat.transparent = true;
          meta.mat.opacity = 0.24;
          meta.mat.depthWrite = false;
        } else {
          meta.mat.transparent = meta.baseTransparent;
          meta.mat.opacity = meta.baseOpacity;
          meta.mat.depthWrite = true;
        }
        if (!isDisplayOrLed) {
          meta.mat.emissive.copy(isFocused ? new THREE.Color('#0f766e') : meta.baseEmissive);
          meta.mat.emissiveIntensity = isFocused ? 0.14 : meta.baseEmissiveIntensity;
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
    explodeProgress,
    focusedPartId,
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
        onClick={(e: { stopPropagation: () => void; object: THREE.Object3D }) => {
          if (!onPartClick) return;
          let cur: THREE.Object3D | null = e.object;
          while (cur && !cur.name.startsWith('part_')) {
            cur = cur.parent;
          }
          if (cur && cur.name.startsWith('part_')) {
            e.stopPropagation();
            onPartClick(cur.name as PartNodeName);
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
