# Mascot assets: Rahii, Panda, Meowchu (Explorer Cat)

Decision (user, 2026-12-14): **"3D-ready, models later"**; the user then asked for a real 3D pipeline (D-019). The app ships with hand-built SVG companions
animated with Motion, plus a working 3D (GLB) loading path that switches on per character once a matching,
licensed model is supplied. Recorded as D-016.

## 1. What exists now (implemented and in the UI)

| Character | Personality (drives dialogue) | Outfit and accessories (SVG) |
|---|---|---|
| **Rahii** (bird, default) | curious, cheerful, poetic | teal crest, scarf, saffron backpack |
| **Panda** (Travelling Panda) | funny, warm, food-loving | khaki explorer hat, saffron scarf, camera |
| **Meowchu** (Explorer Cat) | witty, confident, observant | orange tabby, teal bandana, tail |

- One shared 120×140 SVG rig (`frontend/components/companion/CompanionArt.tsx`), so all three share one art direction.
- **States** (from the app's real status via `useRahiiState`): idle, listening, explaining, thinking, working, found, celebrating, relieved, concerned, confused, waking, resting.
- **Implemented motion:** blink (random interval), body bob/hop, arm wave (greeting), celebrate (arms up + confetti), thinking dots, sleeping "Zzz" (resting/waking), concern droplet, sunglasses when a route is found. All animation pauses when the tab is hidden; `prefers-reduced-motion` shows still poses.
- **Not implemented as distinct animations:** walking, jumping, and flying for Rahii. Dialogue metadata that asks for `fly` falls back to `celebrating`, `excited` to `found`, `sleep` to `resting` (mapping in `frontend/lib/content/selector.ts`, `ANIMATION_TO_STATE`; tested). Nothing pretends a missing animation exists.
- **Time of day:** IST greeting ("Good morning/afternoon/evening/night") and companion line context.
- **Picker:** `CompanionPicker` (React Aria radio group) on the home page. The choice is persisted in `localStorage` (zustand store `margdarshak`, field `companion`). Only **one** companion appears per screen, and only one speaks.
- **Dialogue:** 50 original lines per character from `resources/quotes.txt` (see `docs/CONTENT.md` / D-017), shown only on meaningful state changes, for 7 s, never covering controls.

## 2. 3D path (built and browser-tested; waiting for the three models)

Toolchain, licences and step-by-step model production: **`docs/MASCOT_TOOLCHAIN_SETUP.md`** (D-019).

- `frontend/public/mascots/manifest.json`, one entry per companion:
  ```json
  { "rahii": { "glb": "/mascots/rahii.glb", "scale": 1, "clips": { "celebrating": "Celebrate" },
               "once": ["wave", "jump"], "blink": "Blink", "yaw": 0 } }
  ```
  `glb: null` means the SVG companion. `clips` (optional) maps an app state to a clip name; `once` lists clip-name fragments that play once; `blink` names the blink morph target; `yaw` turns the model to face the camera.
- `Companion3D.tsx` (three.js, lazy): loads only when a model is listed, the companion is ≥ 72 px and reduced motion is off. It crossfades between clips, plays one-shots and returns to the loop, blinks via morph target, uses one canvas per screen, pauses off-screen, frees GPU memory on unmount, and falls back to SVG on any error. Meshopt decoder wired (CSP `'wasm-unsafe-eval'`).
- **Tested in Chromium** (`frontend/e2e/companion3d.spec.ts`) with a CC0 test robot (test fixture only): renders, waves once then idles, broken file → SVG, reduced motion → model never downloaded.
- **Clip lookup** when `clips` has no entry (first match wins): idle/breath; listen/look; talk/explain/interact; think; work/walk/run; excited/happy/jump; celebrate/dance/jump; disappoint/sad; confused/look/think; wake/sleep; sleep/rest; wave.
- **Check a model:** `cd frontend && pnpm mascot:check` checks size ≤ 1.5 MB, ≤ 15k triangles, rig, blink morph, Meshopt (not Draco), and coverage of idle, walk, run, jump, wave, think, excited, celebrate, sleep, disappointed, look_around, interact, plus `fly` (Rahii) and `tail` (Meowchu).
- **Model requirements:** glTF 2.0 `.glb`, Meshopt-compressed, one skinned rig, textures ≤ 1024² (WebP), facing +Z, about 1 unit tall, a `Blink` shape key, clips named as above. All three by one artist/pipeline, under a licence allowing commercial use and modification.

## 3. Asset status (honest)

| Asset | Status |
|---|---|
| Rahii / Panda / Meowchu GLB models | **Missing.** No licensed models of these original characters exist; none downloaded. See toolchain §6 for how to get them. |
| Animation clips | **Missing.** Mixamo can supply humanoid clips for Panda and the Meowchu body after you sign in; Rahii (wings) and Meowchu's tail need hand-keyed clips in Blender. |
| Blender, Blender MCP | **Not installed** (5.9 GB RAM is below Blender's 8 GB minimum; your decision). Exact commands are in the toolchain doc. |
| Test model `frontend/e2e/fixtures/models/RobotExpressive.glb` | CC0 (Tomás Laulhé, mods Don McCurdy), 0.46 MB, **tests only** |

The SVG companions remain the live fallback until the models pass `pnpm mascot:check` and the browser test.

## 4. Files

| File | Role |
|---|---|
| `frontend/components/companion/CompanionArt.tsx` | SVG rig, outfits, expressions, blink/bob/wave |
| `frontend/components/companion/Companion.tsx` | chooses SVG vs 3D, greeting wave, data attributes for tests |
| `frontend/components/companion/Companion3D.tsx` | GLB loader, clip crossfades, one-shots, blink, offscreen pause, fallback |
| `frontend/scripts/check-mascots.mjs` | `pnpm mascot:check` model validator (tests: `tests/mascot-glb.test.mjs`) |
| `frontend/e2e/companion3d.spec.ts` | browser test of the 3D path |
| `frontend/components/companion/CompanionPicker.tsx` | persisted choice |
| `frontend/components/companion/manifest.ts` + `public/mascots/manifest.json` | per-character model config |
| `frontend/components/content/MascotDialogue.tsx` | companion + contextual line |
