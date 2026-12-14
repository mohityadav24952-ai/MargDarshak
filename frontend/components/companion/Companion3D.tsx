"use client";
/** Lazy 3D companion (D-016, D-019). Loaded only when the mascot manifest names a GLB. Renders with three.js into
 * one small canvas, maps app states to the GLB's animation clips (manifest `clips`, else a clip whose name
 * contains the state), crossfades between them, plays one-shot clips (wave, jump…) once and returns, blinks via
 * a morph target when the model has one, pauses off-screen / in hidden tabs, and frees GPU memory on unmount.
 * The SVG companion shows until the model is ready, and permanently if WebGL or loading fails. */
import { useEffect, useRef, useState, type ReactNode } from "react";
import type { RahiiState } from "@/components/rahii/poses";
import type { MascotModel } from "./manifest";

/** Which clip to try for each app state, in order (first match in the GLB wins). */
export const CLIP_CANDIDATES: Record<RahiiState, string[]> = {
  idle: ["idle", "breath"],
  listening: ["listen", "look", "idle"],
  explaining: ["talk", "explain", "interact", "idle"],
  thinking: ["think", "idle"],
  working: ["work", "walk", "run", "think"],
  found: ["excited", "happy", "jump", "idle"],
  celebrating: ["celebrate", "dance", "jump", "happy"],
  relieved: ["happy", "idle"],
  concerned: ["disappoint", "sad", "concern", "idle"],
  confused: ["confused", "look", "think", "idle"],
  waking: ["wake", "sleep", "idle"],
  resting: ["sleep", "rest", "idle"],
};
/** Clips that play once and hand back to the state's looping clip. */
const DEFAULT_ONCE = ["wave", "jump", "hop", "yes", "thumbsup", "celebrate"];
const FADE_S = 0.3;
const BLINK_RE = /blink|eyes?_?closed?/i;

export function clipFor(names: string[], state: RahiiState, mapped?: string, wave?: boolean): string | null {
  const lower = names.map((n) => n.toLowerCase());
  const want = [...(wave ? ["wave"] : []), ...(mapped ? [mapped.toLowerCase()] : []), ...CLIP_CANDIDATES[state]];
  for (const w of want) {
    const i = lower.findIndex((n) => n === w || n.includes(w));
    if (i >= 0) return names[i]!;
  }
  return names[0] ?? null;
}

export function isOnce(name: string, once?: string[]): boolean {
  const n = name.toLowerCase();
  return (once ?? DEFAULT_ONCE).some((o) => n.includes(o.toLowerCase()));
}

export default function Companion3D({
  model, state, wave, size, fallback, label, className,
}: {
  model: MascotModel; state: RahiiState; wave: boolean; size: number; fallback: ReactNode; label?: string; className?: string;
}) {
  const host = useRef<HTMLDivElement>(null);
  const [ready, setReady] = useState(false);
  const [failed, setFailed] = useState(false);
  const [clip, setClip] = useState<string>("");
  const api = useRef<{ play: (s: RahiiState, wave: boolean) => void } | null>(null);

  useEffect(() => {
    let disposed = false;
    let cleanup = () => {};
    (async () => {
      try {
        const THREE = await import("three");
        const { GLTFLoader } = await import("three/examples/jsm/loaders/GLTFLoader.js");
        const { MeshoptDecoder } = await import("three/examples/jsm/libs/meshopt_decoder.module.js");
        const el = host.current;
        if (!el || disposed) return;
        const h = (size * 140) / 120;
        const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "low-power" });
        renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.5)); // older GPUs: cap the fill cost
        renderer.setSize(size, h);
        renderer.outputColorSpace = THREE.SRGBColorSpace;
        el.appendChild(renderer.domElement);
        const scene = new THREE.Scene();
        scene.add(new THREE.HemisphereLight(0xfff6e8, 0x2f5d50, 2.2));
        const sun = new THREE.DirectionalLight(0xffffff, 2.2);
        sun.position.set(2, 4, 3);
        scene.add(sun);
        const camera = new THREE.PerspectiveCamera(30, size / h, 0.1, 100);
        const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
        const gltf = await loader.loadAsync(model.glb!);
        if (disposed) { renderer.dispose(); return; }
        const root = gltf.scene;
        if (model.yaw) root.rotation.y = model.yaw;
        const box = new THREE.Box3().setFromObject(root);
        const dim = box.getSize(new THREE.Vector3());
        const centre = box.getCenter(new THREE.Vector3());
        root.position.sub(centre);
        root.scale.setScalar((model.scale || 1) * (1.6 / Math.max(dim.y, dim.x, 1e-6)));
        root.position.multiplyScalar(root.scale.x);
        scene.add(root);
        camera.position.set(0, 0.1, 4.2);
        camera.lookAt(0, 0, 0);

        // Blink: any morph target named like "blink"/"eyesClosed", pulsed every 3–6 s.
        const blinkers: { infl: number[]; i: number }[] = [];
        root.traverse((o) => {
          const m = o as unknown as { morphTargetDictionary?: Record<string, number>; morphTargetInfluences?: number[] };
          if (!m.morphTargetDictionary || !m.morphTargetInfluences) return;
          const key = Object.keys(m.morphTargetDictionary).find((k) => (model.blink ? k === model.blink : BLINK_RE.test(k)));
          if (key !== undefined) blinkers.push({ infl: m.morphTargetInfluences, i: m.morphTargetDictionary[key]! });
        });
        let nextBlink = 2 + Math.random() * 3;
        let blinkT = -1;

        const mixer = new THREE.AnimationMixer(root);
        const names = gltf.animations.map((a) => a.name);
        let current: InstanceType<typeof THREE.AnimationAction> | null = null;
        let base: RahiiState = state;
        const start = (name: string | null, once: boolean) => {
          const c = gltf.animations.find((a) => a.name === name);
          if (!c) return;
          const next = mixer.clipAction(c);
          if (next === current && !once) return;
          next.reset();
          next.setLoop(once ? THREE.LoopOnce : THREE.LoopRepeat, once ? 1 : Infinity);
          next.clampWhenFinished = once;
          next.enabled = true;
          if (current && current !== next) next.crossFadeFrom(current, FADE_S, true);
          else next.fadeIn(FADE_S);
          next.play();
          current = next;
          setClip(c.name);
        };
        mixer.addEventListener("finished", () => start(clipFor(names, base, model.clips[base]), false));
        api.current = {
          play: (s, w) => {
            base = s;
            const name = clipFor(names, s, model.clips[s], w);
            start(name, !!name && (w || isOnce(name, model.once)));
          },
        };
        api.current.play(state, wave);
        const clock = new THREE.Clock();
        let visible = true;
        let raf = 0;
        const io = new IntersectionObserver(([e]) => { visible = !!e?.isIntersecting; });
        io.observe(el);
        const tick = () => {
          raf = requestAnimationFrame(tick);
          const dt = clock.getDelta();
          if (!visible || document.visibilityState !== "visible") return;
          mixer.update(dt);
          if (blinkers.length) {
            nextBlink -= dt;
            if (nextBlink <= 0 && blinkT < 0) { blinkT = 0; nextBlink = 3 + Math.random() * 3; }
            if (blinkT >= 0) {
              blinkT += dt;
              const v = blinkT < 0.08 ? blinkT / 0.08 : Math.max(0, 1 - (blinkT - 0.08) / 0.1);
              for (const b of blinkers) b.infl[b.i] = v;
              if (blinkT > 0.18) blinkT = -1;
            }
          }
          renderer.render(scene, camera);
        };
        tick();
        setReady(true);
        cleanup = () => {
          cancelAnimationFrame(raf);
          io.disconnect();
          mixer.stopAllAction();
          root.traverse((o) => {
            const m = o as unknown as { geometry?: { dispose(): void }; material?: unknown };
            m.geometry?.dispose();
            const mats = Array.isArray(m.material) ? m.material : m.material ? [m.material] : [];
            for (const mat of mats as Record<string, unknown>[]) {
              for (const v of Object.values(mat)) {
                const t = v as { isTexture?: boolean; dispose?: () => void } | null;
                if (t?.isTexture) t.dispose?.();
              }
              (mat as unknown as { dispose(): void }).dispose();
            }
          });
          renderer.dispose();
          renderer.domElement.remove();
        };
      } catch {
        if (!disposed) setFailed(true);
      }
    })();
    return () => { disposed = true; cleanup(); };
    // Model and size define the scene; state changes go through api.play below.
  }, [model, size]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => { api.current?.play(state, wave); }, [state, wave]);

  if (failed) return <>{fallback}</>;
  return (
    <div className={className} style={{ position: "relative", width: size, height: (size * 140) / 120 }}
      data-companion-3d={ready ? "ready" : "loading"} data-clip={clip || undefined}
      role={label ? "img" : undefined} aria-label={label} aria-hidden={label ? undefined : true}>
      {!ready && <div style={{ position: "absolute", inset: 0 }}>{fallback}</div>}
      <div ref={host} style={{ position: "absolute", inset: 0, opacity: ready ? 1 : 0, transition: "opacity 200ms" }} />
    </div>
  );
}
