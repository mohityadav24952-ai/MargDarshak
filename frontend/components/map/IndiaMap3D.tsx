"use client";
/** Cinematic India relief (D-023), the 3D tier of the home hero. Lazy: three.js is imported only here and only on
 * the 3D tier. The slab is the existing Natural Earth India-POV outline (lib/map/indiaGeo.ts) extruded, with the
 * same public-domain relief texture as the SVG tier draped on top, so geography is never reshaped. Renders on
 * demand only: the entrance (one camera move), resize, pointer parallax and marker changes; no idle loop, nothing
 * while the tab is hidden or the scene is off-screen. Place labels are DOM (legible, translatable) positioned from
 * the camera projection. Any failure → onFail and the parent keeps the SVG map. */
import { useEffect, useRef } from "react";
import { INDIA_PATH, MAP_H, MAP_W, project } from "@/lib/map/indiaGeo";
import { RELIEF_TEXTURE } from "./IndiaRelief";

export type MapMark = { id: string; name: string; role: "From" | "To"; lat: number; lon: number };

const S = 1 / 100;          // SVG user units → world units (India ≈ 10 × 10.5)
const DEPTH = 0.42;         // slab thickness in world units
const ENTRANCE_MS = 1800;

/** SVG map point → world x/z (north is −z, away from the camera). */
function world(x: number, y: number): [number, number] {
  return [(x - MAP_W / 2) * S, (y - MAP_H / 2) * S];
}

export default function IndiaMap3D({ marks, onReady, onFail }: {
  marks: MapMark[]; onReady: () => void; onFail: () => void;
}) {
  const host = useRef<HTMLDivElement>(null);
  const labelEls = useRef(new Map<string, HTMLDivElement>());
  const marksRef = useRef(marks);
  const renderRef = useRef<(() => void) | null>(null);
  const cbs = useRef({ onReady, onFail });
  cbs.current = { onReady, onFail };
  marksRef.current = marks;

  useEffect(() => { renderRef.current?.(); }, [marks]);

  useEffect(() => {
    let disposed = false;
    let cleanup = () => {};
    (async () => {
      try {
        const THREE = await import("three");
        const { SVGLoader } = await import("three/examples/jsm/loaders/SVGLoader.js");
        const el = host.current;
        if (!el || disposed) return;

        const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "high-performance" });
        renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.5));
        renderer.outputColorSpace = THREE.SRGBColorSpace;
        renderer.toneMapping = THREE.ACESFilmicToneMapping;
        renderer.toneMappingExposure = 1.08;
        renderer.shadowMap.enabled = true;
        renderer.shadowMap.type = THREE.PCFSoftShadowMap;
        renderer.shadowMap.autoUpdate = false; // the scene is static: one shadow pass after load
        const canvas = renderer.domElement;
        canvas.setAttribute("aria-hidden", "true");
        canvas.className = "map3d-canvas";
        el.prepend(canvas);

        const scene = new THREE.Scene();
        const camera = new THREE.PerspectiveCamera(26, 1, 0.1, 120);
        const target = new THREE.Vector3(0.2, -0.1, 0.35);

        // --- slab: extrude the outline, UVs from map coordinates so the texture sits exactly on the outline
        const parsed = new SVGLoader().parse(`<svg xmlns="http://www.w3.org/2000/svg"><path d="${INDIA_PATH}"/></svg>`);
        const shapes = parsed.paths.flatMap((p) => SVGLoader.createShapes(p));
        const geo = new THREE.ExtrudeGeometry(shapes, { depth: DEPTH / S, bevelEnabled: false, curveSegments: 1 });
        const pos = geo.getAttribute("position");
        const uv = new Float32Array(pos.count * 2);
        for (let i = 0; i < pos.count; i++) {
          uv[i * 2] = pos.getX(i) / MAP_W;
          uv[i * 2 + 1] = 1 - pos.getY(i) / MAP_H;
        }
        geo.setAttribute("uv", new THREE.BufferAttribute(uv, 2));
        geo.rotateX(Math.PI / 2); // shape y (south) → +z; extrusion → downwards
        geo.translate(-MAP_W / 2, 0, -MAP_H / 2);
        geo.scale(S, S, S);
        geo.computeVertexNormals();
        // cliff colour: lit gold at the rim, dark earth at the foot
        const col = new Float32Array(pos.count * 3);
        const top = new THREE.Color("#e3b768"), foot = new THREE.Color("#2a1b09"), c = new THREE.Color();
        for (let i = 0; i < pos.count; i++) {
          const t = Math.min(1, Math.max(0, (pos.getY(i) + DEPTH) / DEPTH));
          c.copy(foot).lerp(top, t ** 1.6);
          col.set([c.r, c.g, c.b], i * 3);
        }
        geo.setAttribute("color", new THREE.BufferAttribute(col, 3));

        const tex = await new THREE.TextureLoader().loadAsync(RELIEF_TEXTURE);
        if (disposed) { tex.dispose(); geo.dispose(); renderer.dispose(); return; }
        tex.colorSpace = THREE.SRGBColorSpace;
        tex.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
        const landMat = new THREE.MeshStandardMaterial({ map: tex, roughness: 0.92, metalness: 0 });
        const cliffMat = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.78, metalness: 0.15 });
        const slab = new THREE.Mesh(geo, [landMat, cliffMat]);
        slab.castShadow = true;
        scene.add(slab);

        // --- shadow catcher on the sea
        const groundGeo = new THREE.PlaneGeometry(60, 60);
        const groundMat = new THREE.ShadowMaterial({ opacity: 0.6 });
        const ground = new THREE.Mesh(groundGeo, groundMat);
        ground.rotation.x = -Math.PI / 2;
        ground.position.y = -DEPTH - 0.002;
        ground.receiveShadow = true;
        scene.add(ground);

        // --- coastline light: a thin core and a soft additive halo, as ribbons lying on the rim
        const ribbon = (width: number) => {
          const verts: number[] = [], across: number[] = [], index: number[] = [];
          for (const sh of shapes) {
            const pts = sh.extractPoints(1).shape;
            const n = pts.length;
            if (n < 3) continue;
            const base = verts.length / 3;
            for (let i = 0; i < n; i++) {
              const a = pts[(i - 1 + n) % n]!, b = pts[(i + 1) % n]!, p = pts[i]!;
              const [tx, tz] = [b.x - a.x, b.y - a.y];
              const len = Math.hypot(tx, tz) || 1;
              const [nx, nz] = [(-tz / len) * (width / S) / 2, (tx / len) * (width / S) / 2];
              for (const sgn of [-1, 1]) {
                const [wx, wz] = world(p.x + sgn * nx, p.y + sgn * nz);
                verts.push(wx, 0.004, wz);
                across.push(sgn < 0 ? 0 : 1);
              }
              const j = base + i * 2, k = base + ((i + 1) % n) * 2;
              index.push(j, j + 1, k, j + 1, k + 1, k);
            }
          }
          const g = new THREE.BufferGeometry();
          g.setAttribute("position", new THREE.Float32BufferAttribute(verts, 3));
          g.setAttribute("across", new THREE.Float32BufferAttribute(across, 1));
          g.setIndex(index);
          return g;
        };
        const glowMat = (color: string, strength: number) => new THREE.ShaderMaterial({
          transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide,
          uniforms: { uColor: { value: new THREE.Color(color) }, uStrength: { value: strength } },
          vertexShader: "attribute float across; varying float vA; void main(){ vA = across; gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0); }",
          fragmentShader: "uniform vec3 uColor; uniform float uStrength; varying float vA; void main(){ float d = 1.0 - abs(vA*2.0-1.0); gl_FragColor = vec4(uColor, pow(d, 2.2) * uStrength); }",
        });
        const halo = new THREE.Mesh(ribbon(0.16), glowMat("#f3c776", 0.55));
        const core = new THREE.Mesh(ribbon(0.028), glowMat("#ffe3a6", 1.0));
        halo.renderOrder = 2; core.renderOrder = 3;
        scene.add(halo, core);

        // --- light: warm low sun from the north-west, a warm front fill for the cliffs, cool sky
        scene.add(new THREE.HemisphereLight("#9db6ee", "#1d1408", 0.85));
        const sun = new THREE.DirectionalLight("#ffd9a0", 2.4);
        sun.position.set(-6, 10, -7);
        sun.castShadow = true;
        sun.shadow.mapSize.set(2048, 2048);
        Object.assign(sun.shadow.camera, { left: -9, right: 9, top: 9, bottom: -9, near: 1, far: 40 });
        sun.shadow.radius = 6;
        sun.shadow.bias = -0.0006;
        const fill = new THREE.DirectionalLight("#ffbf7a", 1.3);
        fill.position.set(-5, 3, 11);
        const cool = new THREE.DirectionalLight("#7f9ce0", 0.45);
        cool.position.set(8, 5, 6);
        scene.add(sun, fill, cool);

        // --- camera: final framing, entrance from above, pointer parallax (all on demand)
        const final = { el: 0.74, az: -0.12, dist: 1 };
        const view = { el: 1.22, az: -0.02, dist: 1.22 };
        const par = { x: 0, y: 0, tx: 0, ty: 0 };
        let w = 1, h = 1, baseDist = 23;
        const place = () => {
          const el2 = view.el + par.y * 0.04;
          const az = view.az + par.x * 0.06;
          const d = baseDist * view.dist;
          camera.position.set(target.x + d * Math.cos(el2) * Math.sin(az), target.y + d * Math.sin(el2), target.z + d * Math.cos(el2) * Math.cos(az));
          camera.lookAt(target);
        };
        const v = new THREE.Vector3();
        const render = () => {
          if (disposed || document.hidden) return;
          place();
          renderer.render(scene, camera);
          for (const m of marksRef.current) {
            const node = labelEls.current.get(m.id);
            if (!node) continue;
            const [x, y] = project(m.lat, m.lon);
            const [wx, wz] = world(x, y);
            v.set(wx, 0.01, wz).project(camera);
            node.style.transform = `translate(${((v.x + 1) / 2) * w}px, ${((1 - v.y) / 2) * h}px)`;
            node.style.visibility = v.z < 1 ? "visible" : "hidden";
          }
        };
        renderRef.current = render;
        const resize = () => {
          w = el.clientWidth || 1; h = el.clientHeight || 1;
          renderer.setSize(w, h, false);
          camera.aspect = w / h;
          camera.updateProjectionMatrix();
          // fit: the slab must stay whole on narrow (portrait) boxes
          baseDist = 23 * Math.max(1, 1.05 / camera.aspect);
          render();
        };
        const ro = new ResizeObserver(resize);
        ro.observe(el);
        resize();

        let visible = true;
        const io = new IntersectionObserver(([e]) => { visible = !!e?.isIntersecting; });
        io.observe(el);

        let raf = 0;
        const start = performance.now();
        const ease = (t: number) => 1 - (1 - t) ** 3;
        const tick = (now: number) => {
          raf = 0;
          const t = Math.min(1, (now - start) / ENTRANCE_MS);
          const k = ease(t);
          view.el = 1.22 + (final.el - 1.22) * k;
          view.az = -0.02 + (final.az + 0.02) * k;
          view.dist = 1.22 + (final.dist - 1.22) * k;
          par.x += (par.tx - par.x) * 0.08;
          par.y += (par.ty - par.y) * 0.08;
          if (visible) render();
          const settling = Math.abs(par.tx - par.x) > 0.002 || Math.abs(par.ty - par.y) > 0.002;
          if (t < 1 || settling) raf = requestAnimationFrame(tick);
        };
        renderer.shadowMap.needsUpdate = true;
        raf = requestAnimationFrame(tick);

        const onPointer = (e: PointerEvent) => {
          if (e.pointerType !== "mouse" || !visible) return;
          par.tx = (e.clientX / window.innerWidth) * 2 - 1;
          par.ty = (e.clientY / window.innerHeight) * 2 - 1;
          if (!raf) raf = requestAnimationFrame(tick);
        };
        window.addEventListener("pointermove", onPointer, { passive: true });
        const onVis = () => { if (!document.hidden) render(); };
        document.addEventListener("visibilitychange", onVis);

        cbs.current.onReady();
        cleanup = () => {
          if (raf) cancelAnimationFrame(raf);
          window.removeEventListener("pointermove", onPointer);
          document.removeEventListener("visibilitychange", onVis);
          ro.disconnect(); io.disconnect();
          renderRef.current = null;
          for (const g of [geo, groundGeo, halo.geometry, core.geometry]) g.dispose();
          for (const m of [landMat, cliffMat, groundMat, halo.material, core.material]) m.dispose();
          tex.dispose();
          renderer.dispose();
          renderer.forceContextLoss();
          canvas.remove();
        };
      } catch {
        if (!disposed) cbs.current.onFail();
      }
    })();
    return () => { disposed = true; cleanup(); };
  }, []);

  return (
    <div ref={host} className="map3d">
      {marks.map((m) => (
        <div key={m.id} className="map3d-mark" data-role={m.role} style={{ visibility: "hidden" }}
          ref={(n) => { if (n) labelEls.current.set(m.id, n); else labelEls.current.delete(m.id); }}>
          <span className="map-pin" aria-hidden />
          <span className="map-label">{m.name}</span>
        </div>
      ))}
    </div>
  );
}
