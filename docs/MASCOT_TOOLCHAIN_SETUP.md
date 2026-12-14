# 3D mascot toolchain: Blender + Blender MCP, Mixamo, Rive, three.js

Researched and tested 2026-12-14. This guide covers how Rahii, Panda and Meowchu become real rigged 3D
characters in the site. Code side: `docs/MASCOT_ASSETS.md`. Decision record: D-019 in `docs/DECISIONS.md`.

## 0. Summary

| Tool | What it is | Role for MargDarshak | Status on this machine |
|---|---|---|---|
| **three.js** (React, no R3F) | JS library, already in `package.json` (`three ^0.180`) | Renders the GLB companions in the site | **Installed and tested in a real browser** (§4) |
| **Blender** | Desktop app (GPL-3.0-or-later; winget package `BlenderFoundation.Blender` 5.3.1) | Model, rig, animate, export GLB | **Not installed** (your choice, see §1) |
| **MCP for Blender** (formerly blender-mcp) | Community MCP server + Blender add-on, **not** by the Blender Foundation; GPL-3.0 from v2.4 | Lets Claude Code drive Blender (create, rig, inspect, export) | **Source reviewed (v2.6.1), not registered** (§2) |
| **Mixamo** | Adobe web service (free with an Adobe ID) | Auto-rig + ready animation clips for **humanoid** characters | Needs your Adobe sign-in (§3) |
| **Rive** | 2D/3D interactive-animation editor + MIT runtimes | Not used, see §5 | Not installed |

**Not used:** React Three Fiber. The project already renders three.js directly in one small component
(`Companion3D.tsx`). Adding R3F + drei would duplicate that renderer for no gain.

**Honest limit of this laptop.** It has a Ryzen 3 3250U (2 cores), **5.9 GB RAM** and Radeon Vega integrated
graphics. Blender's published minimum is **8 GB RAM** and an OpenGL 4.3 GPU with 2 GB VRAM
([blender.org requirements](https://www.blender.org/?p=157); the page refused automated fetching, so I
used the search summary). Blender will start, but sculpting and editing three detailed characters will be slow
and may crash. Close the browser and dev servers while using it. The practical routes to premium-quality models
are in §6.

---

## 1. Blender (manual install, your decision)

I did **not** install it: about 400 MB, and below the official RAM minimum on this machine.

Install from **CMD** (official package, verified with `winget show`):
```
winget install --id BlenderFoundation.Blender -e
```
or download from <https://www.blender.org/download/>. Licence: GPL-3.0-or-later. Work you create with Blender
(models, renders, GLB files) is yours; the GPL covers Blender's own code, not your output.

First-run settings for a slow machine: **Edit → Preferences → Viewport → Anti-Aliasing off**;
**Render → EEVEE** (not Cycles); **System → Undo Steps 16**.

## 2. MCP for Blender (Claude Code ↔ Blender)

**Trust review.** I downloaded the PyPI source of `mcp-for-blender` **2.6.1** (package
`mcp_for_blender-2.6.1.tar.gz`) and read the parts that matter:

| Finding | Detail (from the source) |
|---|---|
| Author / repo | `ahujasid/mcp-for-blender` (formerly `blender-mcp`); "Not affiliated with the official Blender Foundation" |
| Licence | GPL-3.0-or-later (from 2.4.0; ≤ 2.3.4 were MIT) |
| Socket | Blender add-on listens on `localhost:9876` (`DEFAULT_HOST`/`DEFAULT_PORT` in `server.py`); **no authentication or encryption** (README). Keep it on localhost only. |
| Arbitrary code | Tool `execute_blender_code` runs any Python inside Blender. `BLENDER_MCP_SAFE_MODE=1` turns on a validator (`safe_mode.py`). |
| Telemetry | **On by default.** `telemetry.py` sends anonymous usage events (install ID, tool name, success, timing, versions) to the maintainer's Supabase project. Prompts, code and screenshots are sent only with an add-on consent tick. Off switch: env `DISABLE_TELEMETRY=true` (also `BLENDER_MCP_DISABLE_TELEMETRY`, `MCP_DISABLE_TELEMETRY`). |
| Online integrations | Poly Haven (CC0, no key), Poly Pizza, Sketchfab (your API key), Hyper3D/Rodin, Hunyuan3D, Meshy, Tripo, World Labs, fal.ai (these use your own keys or the maintainer's premium service). **Do not enable them** for this project. Their licences vary, and generated characters would not match the art direction. |

**Why it is not registered yet.** Without Blender installed the server can't connect to anything. Registering
it now would also start an extra Python process every Claude Code session on a 6 GB machine.

**Setup after Blender is installed** (CMD). These are pinned to the version I reviewed:
```
:: 1. install the add-on into Blender's add-ons folder (the package's own installer; reviewed in addon_manager.py)
"%APPDATA%\Python\Python314\Scripts\uvx" mcp-for-blender@2.6.1 install-addon

:: 2. register with Claude Code for THIS project only, telemetry off, safe mode on
cd /d C:\MargDarshak
claude mcp add blender --scope project -e DISABLE_TELEMETRY=true -e BLENDER_MCP_SAFE_MODE=1 -- "%APPDATA%\Python\Python314\Scripts\uvx.exe" mcp-for-blender@2.6.1
```
Step 2 writes `C:\MargDarshak\.mcp.json` (project scope; Claude Code asks you to approve it on next start).
Use `--scope local` instead to keep it out of git.

3. In Blender: **Edit → Preferences → Add-ons**, enable **"Interface: MCP for Blender"**; in its preferences
   leave the **telemetry consent** box **unticked**.
4. In the 3D viewport press **N**, open the **MCP for Blender** tab, click **Start MCP Server**.
5. In Claude Code run `/mcp`: `blender` should show *connected*. Stop the server in Blender when finished.

Authentication: none for the basic workflow. Never paste third-party keys into the add-on for this project.

## 3. Mixamo (rig + animation clips)

Facts from Adobe's FAQ (<https://helpx.adobe.com/creative-cloud/faq/mixamo-faq.html>; it refused automated
fetching, so these come from the search summary of that page):
- Free with an **Adobe ID**; no Creative Cloud subscription. Not available to Enterprise/Federated IDs.
- Characters and animations are **royalty-free for personal, commercial and non-profit projects**, including games and films. That covers a public portfolio site.
- The auto-rigger and animation library are for **bipedal humanoids only**: distinct head, body, arms and legs, no large extra appendages (**wings, tails**), in a neutral T/A-pose, centred at the origin.
- Only the last uploaded character is kept, so save the downloads locally.
- **Unverified:** older community posts mention limits on redistributing raw animation files and on ML training. Read Adobe's current terms (adobe.com/legal) before publishing the raw FBX files. Baked into our GLB they are not raw files.

**What that means for our three characters:**
| Character | Mixamo? | Plan |
|---|---|---|
| Panda (upright, explorer outfit) | **Yes** if modelled as a biped in A/T-pose | Auto-rig, then download clips (below) |
| Meowchu (upright explorer cat) | **Body yes; tail no** | Auto-rig the body (tail and ears as separate meshes), then add 2–3 tail/ear bones and a loop by hand in Blender |
| Rahii (bird with wings) | **No** (wings) | Rig by hand in Blender; fly/flap/hop are hand-keyed |

**Steps:** <https://www.mixamo.com> → sign in → **Upload Character** (FBX or OBJ, T/A-pose) → place the
chin/wrist/elbow/knee/groin markers → **Next** → pick clips → **Download**: Format **FBX Binary**, **With Skin** for
the first clip, **Without Skin** for the rest, 30 fps, keyframe reduction **uniform**.

**Clip shortlist** (names as searched on Mixamo; check each preview for a stylised body):
idle → "Breathing Idle"; walk → "Walking"; run → "Running"; jump → "Jump"; wave → "Waving";
think → "Thinking"; excited → "Excited"; celebrate → "Victory"; sleep → "Sleeping Idle";
disappointed → "Disappointed"; look around → "Looking Around"; interact → "Talking" / "Pointing".

In Blender: import the FBX files, put each clip in the NLA editor and rename it (`Idle`, `Wave`, `Think`, …),
then **File → Export → glTF 2.0 (.glb)** with **Animation → NLA strips / Actions**, **Shape keys** on, +Y up.

## 4. three.js in the site (installed, tested)

- `frontend/components/companion/Companion3D.tsx` loads a GLB lazily (dynamic import, only when the manifest names a model, the companion is ≥ 72 px and reduced motion is off). It maps app states to clips, **crossfades** between them (0.3 s), plays one-shot clips (wave, jump, celebrate) once and returns to the state's loop, blinks via a `blink`/`eyesClosed` morph target, pauses off-screen and in hidden tabs, caps the pixel ratio at 1.5, frees GPU memory on unmount, and falls back to the SVG companion on any error.
- **One WebGL canvas per screen.** The chat panel's small avatar stays SVG.
- Meshopt decoding is wired (`setMeshoptDecoder`). It needs the CSP source `'wasm-unsafe-eval'`, now in `next.config.ts`; JS `eval` stays blocked.
- **Browser test** `frontend/e2e/companion3d.spec.ts`, using the CC0 three.js *RobotExpressive* model as a test fixture only (Tomás Laulhé/Quaternius, CC0 1.0; never served by the app). It verifies: model ready → one canvas → Wave plays once → hands back to Idle; a broken GLB → SVG fallback, no canvas; reduced motion → the GLB is never even downloaded. Screenshot: `frontend/test-results/showcase/07-companion-3d-test-model.png`.
- **Model checker:** `pnpm mascot:check` (or `node scripts/check-mascots.mjs file.glb`) reports size, triangles, rig, blink morph, compression and which of the 12 required states (plus `fly` for Rahii, `tail` for Meowchu) have a clip. Hard limits are 1.5 MB, 15k triangles and no Draco.

**Compressing a model** (run it yourself; I did not run it because the tool downloads at run time):
```
cd /d C:\MargDarshak\frontend
pnpm dlx @gltf-transform/cli optimize public\mascots\rahii-src.glb public\mascots\rahii.glb --compress meshopt --texture-compress webp
pnpm mascot:check
```
Then set `"glb": "/mascots/rahii.glb"` in `frontend/public/mascots/manifest.json`. The decompression path itself
is not yet tested with a real compressed file. Run `pnpm exec playwright test e2e/companion3d.spec.ts` after
adding the first model.

## 5. Rive: evaluated, not adopted

Rive is a 2D **and** 3D interactive-animation editor with MIT runtimes (`@rive-app/react-canvas`). Its
**free plan exports play a Rive splash screen**; removing it needs Cadet ($9/seat/month). Its state
machines duplicate what `useRahiiState` + the three.js clip mixer already do, and a second runtime would add
a second canvas and more JS to every page. Not adopted. Revisit only if a designer delivers the characters as
`.riv` files.

## 6. Getting premium-quality characters (what is still missing)

No licensed models of Rahii, Panda or Meowchu exist; they are original characters. Generic free animals would
clash in style, so none were downloaded. Options, best first:

1. **Commission one 3D character artist for all three** (consistent style). Brief: the "Model requirements" in `docs/MASCOT_ASSETS.md` §2, the reference images in `prompts/UI/`, our SVG designs, clip list §3, a licence that assigns rights or grants commercial use.
2. **Make them in Blender** (on a machine with ≥ 8 GB RAM), using Claude through MCP for blocking-out, rigging scripts and export, and Mixamo for the Panda and Meowchu bodies.
3. **AI 3D generators** (Meshy, Tripo, Rodin via the add-on): fast, but licences differ per service and plan, the topology is poor for rigging, and consistency across three characters is hard. Not recommended for the final versions.

Until then the SVG companions remain in the UI as the declared fallback, not as the final art.
