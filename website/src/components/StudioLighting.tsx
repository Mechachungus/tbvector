import { ContactShadows, Environment, Lightformer } from '@react-three/drei';

interface StudioLightingProps {
  shadowY?: number;
  shadowScale?: number;
}

/**
 * Self-hosted procedural studio environment using drei Lightformer geometry
 * (zero runtime CDN HDRI fetches) plus key, fill, rim directional lights.
 */
export function StudioLighting({ shadowY = -0.115, shadowScale = 0.75 }: StudioLightingProps) {
  return (
    <>
      <ambientLight intensity={0.48} color="#f3f8f7" />
      <hemisphereLight args={['#f4fbf9', '#cbd8d6', 0.88]} />
      <directionalLight position={[1.4, 1.8, 1.6]} intensity={1.55} color="#ffffff" />
      <directionalLight position={[-1.5, 0.8, 1.1]} intensity={0.78} color="#d8f0ec" />
      <directionalLight position={[0.2, 1.1, -1.5]} intensity={0.85} color="#e7f7f5" />
      <directionalLight position={[0.1, -1.5, 0.7]} intensity={0.55} color="#dcebe8" />

      <Environment resolution={128} frames={1}>
        <Lightformer
          form="rect"
          intensity={2.1}
          color="#ffffff"
          position={[0, 3, 1.5]}
          rotation={[Math.PI / 2, 0, 0]}
          scale={[5, 4, 1]}
        />
        <Lightformer
          form="rect"
          intensity={1.2}
          color="#e2f3f0"
          position={[-3, 1, 1]}
          rotation={[0, Math.PI / 2, 0]}
          scale={[4, 3, 1]}
        />
        <Lightformer
          form="rect"
          intensity={1.1}
          color="#f8fafc"
          position={[3, 1.5, -1]}
          rotation={[0, -Math.PI / 2, 0]}
          scale={[4, 3, 1]}
        />
      </Environment>

      <ContactShadows
        position={[0, shadowY, 0]}
        opacity={0.28}
        scale={shadowScale}
        blur={2.4}
        far={0.5}
        resolution={256}
        color="#102438"
      />
    </>
  );
}
