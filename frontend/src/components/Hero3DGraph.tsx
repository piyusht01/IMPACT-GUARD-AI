import React, { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { Activity, Pause, Play, RotateCcw } from "lucide-react";

interface DemoNode {
  id: string;
  label: string;
  role: string;
  pos: [number, number, number];
  impactDepth: number; // 0 = target, 1 = direct, 2 = indirect, -1 = unaffected
  confidence: "CONFIRMED" | "INFERRED" | "UNKNOWN";
}

const DEMO_NODES: DemoNode[] = [
  {
    id: "db",
    label: "user_repository.py",
    role: "Database Access Layer (Target)",
    pos: [-2.4, -0.4, 0.2],
    impactDepth: 0,
    confidence: "CONFIRMED",
  },
  {
    id: "svc",
    label: "user_service.py",
    role: "Domain Service (Direct Impact)",
    pos: [-0.9, 0.6, 0.5],
    impactDepth: 1,
    confidence: "CONFIRMED",
  },
  {
    id: "api",
    label: "routes/users.py",
    role: "FastAPI Endpoint (Indirect L2)",
    pos: [0.6, 0.2, -0.2],
    impactDepth: 2,
    confidence: "CONFIRMED",
  },
  {
    id: "client",
    label: "usersApi.ts",
    role: "Frontend API Client (Indirect L3)",
    pos: [1.9, 0.9, 0.3],
    impactDepth: 3,
    confidence: "INFERRED",
  },
  {
    id: "ui",
    label: "UserDashboard.tsx",
    role: "React UI Component (Indirect L4)",
    pos: [2.7, -0.3, 0.6],
    impactDepth: 4,
    confidence: "INFERRED",
  },
  {
    id: "unknown",
    label: "webhook_consumer",
    role: "External Consumer (Unverified)",
    pos: [0.8, -1.3, -0.5],
    impactDepth: 2,
    confidence: "UNKNOWN",
  },
  {
    id: "isolated",
    label: "billing_utils.py",
    role: "Unaffected Module",
    pos: [-2.0, 1.3, -0.7],
    impactDepth: -1,
    confidence: "CONFIRMED",
  },
];

const DEMO_EDGES: Array<[number, number, "CONFIRMED" | "INFERRED" | "UNKNOWN"]> = [
  [1, 0, "CONFIRMED"],
  [2, 1, "CONFIRMED"],
  [3, 2, "INFERRED"],
  [4, 3, "INFERRED"],
  [5, 2, "UNKNOWN"],
];

export function Hero3DGraph() {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [webglSupported, setWebglSupported] = useState(true);
  const [simulating, setSimulating] = useState(true);
  const [reducedMotion, setReducedMotion] = useState(() =>
    typeof window !== "undefined" &&
    window.matchMedia?.("(prefers-reduced-motion: reduce)").matches
  );
  const [selectedNode, setSelectedNode] = useState<DemoNode>(DEMO_NODES[0]);
  const [pulseStep, setPulseStep] = useState(0);

  const simulatingRef = useRef(simulating && !reducedMotion);
  simulatingRef.current = simulating && !reducedMotion;

  useEffect(() => {
    const timer = setInterval(() => {
      if (simulatingRef.current) {
        setPulseStep((s) => (s + 1) % 6);
      }
    }, 900);
    return () => clearInterval(timer);
  }, []);

  useEffect(() => {
    const container = containerRef.current;
    if (!container || reducedMotion) return;

    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({
        antialias: true,
        alpha: true,
        powerPreference: "high-performance",
      });
    } catch {
      setWebglSupported(false);
      return;
    }

    const width = container.clientWidth || 560;
    const height = container.clientHeight || 360;
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(width, height);
    container.innerHTML = "";
    container.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(44, width / height, 0.1, 50);
    camera.position.set(0, 0.2, 6.2);

    const group = new THREE.Group();
    scene.add(group);

    const ambient = new THREE.AmbientLight(0xffffff, 0.8);
    scene.add(ambient);
    const point = new THREE.PointLight(0x3b82f6, 2.4, 20);
    point.position.set(3, 4, 5);
    scene.add(point);

    const sphereGeo = new THREE.SphereGeometry(0.24, 24, 24);
    const meshes: THREE.Mesh[] = [];

    DEMO_NODES.forEach((node) => {
      const baseColor =
        node.impactDepth === 0
          ? 0xef4444
          : node.confidence === "UNKNOWN"
          ? 0xa855f7
          : node.impactDepth > 0
          ? 0x3b82f6
          : 0x475569;
      const mat = new THREE.MeshStandardMaterial({
        color: baseColor,
        emissive: baseColor,
        emissiveIntensity: node.impactDepth === 0 ? 0.55 : 0.25,
        roughness: 0.3,
        metalness: 0.4,
      });
      const mesh = new THREE.Mesh(sphereGeo, mat);
      mesh.position.set(...node.pos);
      mesh.userData = { node };
      group.add(mesh);
      meshes.push(mesh);
    });

    DEMO_EDGES.forEach(([srcIdx, tgtIdx, conf]) => {
      const p1 = new THREE.Vector3(...DEMO_NODES[srcIdx].pos);
      const p2 = new THREE.Vector3(...DEMO_NODES[tgtIdx].pos);
      const geo = new THREE.BufferGeometry().setFromPoints([p1, p2]);
      const color =
        conf === "CONFIRMED"
          ? 0x38bdf8
          : conf === "INFERRED"
          ? 0xf59e0b
          : 0xa855f7;
      const mat = new THREE.LineBasicMaterial({
        color,
        transparent: true,
        opacity: conf === "UNKNOWN" ? 0.45 : 0.78,
      });
      group.add(new THREE.Line(geo, mat));
    });

    const raycaster = new THREE.Raycaster();
    const pointer = new THREE.Vector2();

    const handleClick = (e: MouseEvent) => {
      const rect = renderer.domElement.getBoundingClientRect();
      pointer.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
      pointer.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
      raycaster.setFromCamera(pointer, camera);
      const hits = raycaster.intersectObjects(meshes);
      if (hits.length > 0) {
        const picked = hits[0].object.userData?.node as DemoNode | undefined;
        if (picked) setSelectedNode(picked);
      }
    };
    renderer.domElement.addEventListener("click", handleClick);

    const handleResize = () => {
      if (!container) return;
      const w = container.clientWidth || 560;
      const h = container.clientHeight || 360;
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h);
    };
    window.addEventListener("resize", handleResize);

    let rafId = 0;
    let t = 0;
    const animate = () => {
      rafId = requestAnimationFrame(animate);
      t += 0.012;
      if (simulatingRef.current) {
        group.rotation.y = Math.sin(t * 0.45) * 0.28;
        group.rotation.x = Math.cos(t * 0.3) * 0.07;
      }

      const activeWave = Math.floor((t * 1.4) % 5);
      meshes.forEach((m, idx) => {
        const node = DEMO_NODES[idx];
        const mat = m.material as THREE.MeshStandardMaterial;
        const isLit =
          node.impactDepth >= 0 &&
          (node.impactDepth === 0 || node.impactDepth <= activeWave);
        const targetScale = isLit && node.impactDepth === activeWave ? 1.32 : 1.0;
        m.scale.lerp(new THREE.Vector3(targetScale, targetScale, targetScale), 0.12);
        mat.emissiveIntensity = isLit ? 0.7 : 0.15;
      });

      renderer.render(scene, camera);
    };
    animate();

    return () => {
      cancelAnimationFrame(rafId);
      window.removeEventListener("resize", handleResize);
      renderer.domElement.removeEventListener("click", handleClick);
      renderer.dispose();
    };
  }, [reducedMotion]);

  return (
    <div className="relative rounded-2xl border border-slate-800/90 bg-navy-900/80 backdrop-blur-md overflow-hidden shadow-2xl shadow-blue-950/30">
      <div className="flex items-center justify-between px-4 py-3 border-b border-slate-800/80 bg-navy-950/60">
        <div className="flex items-center gap-2 text-xs font-medium text-slate-300">
          <Activity className="w-4 h-4 text-cyan-400" />
          <span>Interactive Change-Propagation Topology</span>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setSimulating((s) => !s)}
            className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-medium bg-blue-600/20 text-blue-300 border border-blue-500/30 hover:bg-blue-600/30 transition"
          >
            {simulating ? (
              <>
                <Pause className="w-3.5 h-3.5" /> Pause Wave
              </>
            ) : (
              <>
                <Play className="w-3.5 h-3.5" /> Simulate Impact
              </>
            )}
          </button>
          <button
            type="button"
            onClick={() => setReducedMotion((r) => !r)}
            title="Toggle reduced motion fallback"
            className="inline-flex items-center gap-1 px-2 py-1 rounded-md text-xs text-slate-400 border border-slate-700 hover:text-slate-200 transition"
          >
            <RotateCcw className="w-3 h-3" />
            {reducedMotion ? "3D View" : "Static"}
          </button>
        </div>
      </div>

      {webglSupported && !reducedMotion ? (
        <div ref={containerRef} className="w-full h-[320px] cursor-pointer" />
      ) : (
        <div className="w-full h-[320px] flex items-center justify-center p-6 bg-navy-950/40">
          <svg
            viewBox="0 0 600 220"
            className="w-full h-full"
            aria-label="Dependency impact topology fallback diagram"
          >
            <line x1="80" y1="110" x2="200" y2="80" stroke="#38bdf8" strokeWidth="2" />
            <line x1="200" y1="80" x2="330" y2="110" stroke="#38bdf8" strokeWidth="2" />
            <line x1="330" y1="110" x2="450" y2="70" stroke="#f59e0b" strokeWidth="2" strokeDasharray="5,4" />
            <line x1="450" y1="70" x2="540" y2="120" stroke="#f59e0b" strokeWidth="2" strokeDasharray="5,4" />
            <line x1="330" y1="110" x2="370" y2="180" stroke="#a855f7" strokeWidth="2" strokeDasharray="3,4" />
            {DEMO_NODES.slice(0, 6).map((n, i) => {
              const coords = [
                [80, 110],
                [200, 80],
                [330, 110],
                [450, 70],
                [540, 120],
                [370, 180],
              ][i];
              const active = n.impactDepth <= pulseStep;
              const fill =
                n.impactDepth === 0
                  ? "#ef4444"
                  : n.confidence === "UNKNOWN"
                  ? "#a855f7"
                  : active
                  ? "#3b82f6"
                  : "#334155";
              return (
                <g
                  key={n.id}
                  onClick={() => setSelectedNode(n)}
                  className="cursor-pointer"
                >
                  <circle cx={coords[0]} cy={coords[1]} r="16" fill={fill} />
                  <text
                    x={coords[0]}
                    y={coords[1] + 30}
                    textAnchor="middle"
                    fill="#cbd5e1"
                    fontSize="10"
                  >
                    {n.label}
                  </text>
                </g>
              );
            })}
          </svg>
        </div>
      )}

      <div className="px-4 py-3 border-t border-slate-800/80 bg-navy-950/80 flex flex-wrap items-center justify-between gap-3 text-xs">
        <div>
          <span className="text-slate-400">Inspected Node: </span>
          <span className="font-mono text-white font-semibold">{selectedNode.label}</span>
          <span className="text-slate-400 ml-2">— {selectedNode.role}</span>
        </div>
        <div className="flex items-center gap-3 text-[11px]">
          <span className="flex items-center gap-1 text-red-300">
            <span className="w-2 h-2 rounded-full bg-red-500" /> Target
          </span>
          <span className="flex items-center gap-1 text-cyan-300">
            <span className="w-2 h-2 rounded-full bg-cyan-400" /> Confirmed Path
          </span>
          <span className="flex items-center gap-1 text-amber-300">
            <span className="w-2 h-2 rounded-full bg-amber-400" /> Inferred API
          </span>
          <span className="flex items-center gap-1 text-purple-300">
            <span className="w-2 h-2 rounded-full bg-purple-400" /> Unknown
          </span>
        </div>
      </div>
    </div>
  );
}
