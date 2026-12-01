import { Component, type ReactNode, useEffect, useRef } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { Group, MathUtils } from 'three';
import { sampleGesture, type Motion } from './gestureClips';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

function Orbit() {
  const { camera, gl } = useThree();
  useEffect(() => {
    const controls = new OrbitControls(camera, gl.domElement);
    controls.target.set(0, 1.65, 0);
    controls.minDistance = 3;
    controls.maxDistance = 9;
    controls.maxPolarAngle = Math.PI / 2;
    controls.update();
    return () => controls.dispose();
  }, [camera, gl]);
  return null;
}

function Joint({ at, size, color = '#b7ccda' }: {
  at: [number, number, number]; size: [number, number, number]; color?: string;
}) {
  return <mesh position={at} scale={size}>
    <sphereGeometry args={[1, 32, 24]} />
    <meshStandardMaterial color={color} metalness={0.28} roughness={0.32} />
  </mesh>;
}

type AnimationEvent = (token: number, event: 'started' | 'finished' | 'unavailable') => void;
type RobotProps = { motion: Motion | null; onAnimation: AnimationEvent };

function Humanoid({ motion, onAnimation }: RobotProps) {
  const head = useRef<Group>(null);
  const left = useRef<Group>(null);
  const right = useRef<Group>(null);
  const clip = useRef<{ token: number; started: number; finished: boolean } | null>(null);
  useFrame((_, delta) => {
    if (!head.current || !left.current || !right.current) return;
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const now = performance.now();
    if (!motion) {
      clip.current = null;
    } else if (clip.current?.token !== motion.token) {
      clip.current = { token: motion.token, started: now, finished: reduced };
      onAnimation(motion.token, reduced ? 'unavailable' : 'started');
    }
    const current = clip.current;
    const progress = motion && current ? (now - current.started) / motion.duration : 1;
    const pose = motion && !current?.finished ? sampleGesture(motion.id, progress)
      : { left: 0, right: 0, pitch: 0, tilt: 0 };
    left.current.rotation.z = MathUtils.damp(left.current.rotation.z, -0.13 - pose.left, 18, delta);
    right.current.rotation.z = MathUtils.damp(right.current.rotation.z, 0.13 + pose.right, 18, delta);
    head.current.rotation.x = MathUtils.damp(head.current.rotation.x, pose.pitch, 18, delta);
    head.current.rotation.z = MathUtils.damp(head.current.rotation.z, pose.tilt, 18, delta);
    if (current && !current.finished && (progress >= 1 || reduced)) {
      current.finished = true;
      onAnimation(current.token, reduced ? 'unavailable' : 'finished');
    }
  });
  return <group>
    <group ref={head} position={[0, 2.56, 0]}>
      <Joint at={[0, 0, 0]} size={[0.49, 0.38, 0.36]} />
      <Joint at={[0, 0.005, 0.24]} size={[0.38, 0.22, 0.16]} color="#17273c" />
      {[-1, 1].map(side => <mesh key={side} position={[side * 0.135, 0.026, 0.385]}>
        <sphereGeometry args={[0.052, 20, 12]} />
        <meshStandardMaterial color="#a6ffeb" emissive="#43f5c2" emissiveIntensity={2} />
      </mesh>)}
    </group>
    <Joint at={[0, 2.21, 0]} size={[0.19, 0.16, 0.18]} color="#23344a" />
    <Joint at={[0, 1.84, 0]} size={[0.47, 0.48, 0.25]} />
    <Joint at={[0, 1.91, 0.225]} size={[0.15, 0.15, 0.04]} color="#45ddb4" />
    <Joint at={[0, 1.42, 0]} size={[0.33, 0.21, 0.22]} color="#506a83" />
    {[-1, 1].map(side => <group key={side}>
      <group ref={side < 0 ? left : right} position={[side * 0.49, 2.06, 0]}>
        <Joint at={[0, 0, 0]} size={[0.17, 0.17, 0.17]} color="#4d6985" />
        <Joint at={[0, -0.25, 0]} size={[0.13, 0.25, 0.13]} />
        <Joint at={[0, -0.47, 0]} size={[0.11, 0.1, 0.11]} color="#425d7a" />
        <Joint at={[0, -0.64, 0.02]} size={[0.12, 0.22, 0.12]} />
      </group>
      <Joint at={[side * 0.21, 1.11, 0]} size={[0.17, 0.33, 0.17]} />
      <Joint at={[side * 0.22, 0.83, 0.018]} size={[0.14, 0.13, 0.14]} color="#425d7a" />
      <Joint at={[side * 0.23, 0.58, 0]} size={[0.145, 0.29, 0.145]} />
      <Joint at={[side * 0.23, 0.34, 0.1]} size={[0.18, 0.105, 0.28]} />
    </group>)}
  </group>;
}

class ViewportBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  render() {
    return this.state.failed
      ? <div className="viewport-fallback">3D rendering is unavailable on this device.</div>
      : this.props.children;
  }
}

export function Robot(props: RobotProps) {
  return <ViewportBoundary><Canvas aria-label="Interactive generic humanoid" camera={{ position: [3.2, 2.25, 6], fov: 36 }}>
    <ambientLight intensity={1.6} />
    <directionalLight position={[3, 5, 5]} intensity={3} />
    <pointLight position={[-3, 2, -3]} intensity={22} color="#48dfc0" />
    <Orbit />
    <Humanoid {...props} />
    <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.21, 0]}>
      <ringGeometry args={[0.97, 0.99, 64]} />
      <meshBasicMaterial color="#46c8ac" />
    </mesh>
    <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.2, 0]}>
      <circleGeometry args={[0.96, 64]} />
      <meshBasicMaterial color="#1a3540" transparent opacity={0.75} />
    </mesh>
  </Canvas></ViewportBoundary>;
}
