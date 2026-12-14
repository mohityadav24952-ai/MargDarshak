#!/usr/bin/env node
/**
 * Checks the 3D companion models listed in public/mascots/manifest.json (D-019). No dependencies: reads the
 * GLB header and JSON chunk only. Usage: pnpm mascot:check [file.glb ...]
 * Reports size, triangles, skins, morph targets (blink), compression, and which app states have a clip.
 * Exit 1 if a manifest-listed file is missing, not a GLB, or over the hard limits.
 */
import { readFileSync, existsSync, statSync } from "node:fs";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const LIMIT_MB = 1.5;
const LIMIT_TRIS = 15000;
const STATES = {
  idle: ["idle", "breath"], walk: ["walk"], run: ["run"], jump: ["jump", "hop"], wave: ["wave"],
  think: ["think"], excited: ["excited", "happy"], celebrate: ["celebrate", "dance"], sleep: ["sleep", "rest"],
  disappointed: ["disappoint", "sad"], look_around: ["look"], interact: ["interact", "talk", "point"],
};
const EXTRA = { rahii: { fly: ["fly", "flap"] }, panda: {}, meowchu: { tail: ["tail"] } };

export function readGlb(buf) {
  if (buf.length < 20 || buf.readUInt32LE(0) !== 0x46546c67) throw new Error("not a GLB (bad magic)");
  const len = buf.readUInt32LE(12);
  if (buf.readUInt32LE(16) !== 0x4e4f534a) throw new Error("first chunk is not JSON");
  return JSON.parse(buf.subarray(20, 20 + len).toString("utf8"));
}

export function inspect(json) {
  let tris = 0;
  const morphs = new Set();
  for (const m of json.meshes ?? []) {
    for (const t of m.extras?.targetNames ?? []) morphs.add(t);
    for (const p of m.primitives ?? []) {
      const mode = p.mode ?? 4;
      const acc = p.indices !== undefined ? json.accessors[p.indices] : json.accessors[p.attributes.POSITION];
      if (mode === 4 && acc) tris += Math.floor(acc.count / 3);
    }
  }
  const clips = (json.animations ?? []).map((a, i) => a.name || `clip${i}`);
  const ext = json.extensionsUsed ?? [];
  return {
    tris, clips, morphs: [...morphs], skins: (json.skins ?? []).length,
    compressed: ext.includes("EXT_meshopt_compression") || ext.includes("KHR_draco_mesh_compression"),
    draco: ext.includes("KHR_draco_mesh_compression"),
  };
}

export function coverage(clips, id) {
  // Match whole words of the clip's own name ("Armature|Jump_Start" → jump, start), so "Chop" never counts as "hop".
  const words = clips.map((c) => (c.split("|").pop() ?? c).toLowerCase().split(/[^a-z]+/).filter(Boolean));
  const all = { ...STATES, ...(EXTRA[id] ?? {}) };
  const hit = (ws, keys) => ws.some((w) => keys.some((k) => w === k || (k.length >= 4 && w.startsWith(k))));
  return Object.fromEntries(Object.entries(all).map(([k, keys]) => [k, clips[words.findIndex((ws) => hit(ws, keys))] ?? null]));
}

function report(label, file, id) {
  const mb = statSync(file).size / 1e6;
  const info = inspect(readGlb(readFileSync(file)));
  const cov = coverage(info.clips, id);
  const errors = [];
  const warns = [];
  if (mb > LIMIT_MB) errors.push(`${mb.toFixed(2)} MB > ${LIMIT_MB} MB`);
  if (info.tris > LIMIT_TRIS) errors.push(`${info.tris} triangles > ${LIMIT_TRIS}`);
  if (info.draco) errors.push("Draco compression: the app ships the Meshopt decoder only; re-export with meshopt");
  if (!info.compressed) warns.push("not compressed (run the gltf-transform command in docs/MASCOT_TOOLCHAIN_SETUP.md)");
  if (!info.skins) warns.push("no skin/rig");
  if (!info.morphs.some((m) => /blink|eyes?_?closed?/i.test(m))) warns.push("no blink morph target");
  const missing = Object.entries(cov).filter(([, v]) => !v).map(([k]) => k);
  console.log(`\n${label}: ${file}`);
  console.log(`  ${mb.toFixed(2)} MB · ${info.tris} triangles · skins ${info.skins} · compressed ${info.compressed ? "yes" : "no"} · morphs ${info.morphs.join(", ") || "none"}`);
  console.log(`  clips (${info.clips.length}): ${info.clips.join(", ") || "none"}`);
  console.log(`  states covered: ${Object.entries(cov).filter(([, v]) => v).map(([k, v]) => `${k}→${v}`).join(", ") || "none"}`);
  if (missing.length) console.log(`  states without a clip (SVG-equivalent fallback clip will play): ${missing.join(", ")}`);
  for (const w of warns) console.log(`  WARN  ${w}`);
  for (const e of errors) console.log(`  ERROR ${e}`);
  return errors.length;
}

function main(args) {
  let errors = 0;
  if (args.length) {
    for (const f of args) errors += report("file", f, "");
    return errors;
  }
  const manifest = JSON.parse(readFileSync(join(root, "public", "mascots", "manifest.json"), "utf8"));
  for (const id of ["rahii", "panda", "meowchu"]) {
    const glb = manifest[id]?.glb;
    if (!glb) { console.log(`${id}: no model yet (SVG companion in use)`); continue; }
    const file = join(root, "public", glb.replace(/^\//, ""));
    if (!existsSync(file)) { console.log(`${id}: ERROR ${glb} listed in manifest but missing`); errors++; continue; }
    try { errors += report(id, file, id); } catch (e) { console.log(`${id}: ERROR ${e.message}`); errors++; }
  }
  return errors;
}

if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) process.exit(main(process.argv.slice(2)) ? 1 : 0);
