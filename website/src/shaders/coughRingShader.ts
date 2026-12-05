import * as THREE from 'three';

/**
 * Custom GLSL shader for TBVector's illustrative acoustic cough rings.
 * Draws soft anti-aliased expanding concentric wave fronts in fragment space
 * rather than tessellating high-poly torus geometry.
 */
export function createCoughRingMaterial(): THREE.ShaderMaterial {
  return new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    side: THREE.DoubleSide,
    uniforms: {
      uTime: { value: 0 },
      uProgress: { value: 0 }, // 0..1 animation progress while cough cue is active
      uColor: { value: new THREE.Color('#ef4444') },
    },
    vertexShader: /* glsl */ `
      varying vec2 vUv;
      void main() {
        vUv = uv;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
      }
    `,
    fragmentShader: /* glsl */ `
      uniform float uTime;
      uniform float uProgress;
      uniform vec3 uColor;
      varying vec2 vUv;

      void main() {
        // Map UVs to centered unit disk coordinates [-1, 1]
        vec2 p = vUv * 2.0 - 1.0;
        float dist = length(p);

        if (dist > 1.0 || uProgress <= 0.001) {
          discard;
        }

        // Three staggered concentric pulses travelling outward
        float alpha = 0.0;
        for (int i = 0; i < 3; i++) {
          float phase = fract(uTime * 0.72 - float(i) * 0.33);
          float ringRadius = mix(0.14, 0.96, phase);
          float band = smoothstep(0.055, 0.0, abs(dist - ringRadius));
          float fadeOut = (1.0 - phase) * (1.0 - smoothstep(0.82, 1.0, dist));
          alpha += band * fadeOut * 0.85;
        }

        // Smooth envelope during activation / fade
        float envelope = sin(clamp(uProgress, 0.0, 1.0) * 3.14159265);
        float finalAlpha = clamp(alpha * envelope, 0.0, 0.9);
        if (finalAlpha < 0.01) discard;

        gl_FragColor = vec4(uColor, finalAlpha);
      }
    `,
  });
}
