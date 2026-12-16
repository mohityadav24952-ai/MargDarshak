<!-- docs/DESIGN.md — committed at Phase 6 (2026-12-14) from the approved proposal (docs/DESIGN-proposal.md, approved 13 Dec 2026). The proposal text below is unchanged; the "Implementation" section maps it to code. -->

# DESIGN.md: "Milestone"

## Night Route (D-023, approved 2026-12-15): overrides §3–§5 below
The cinematic direction from `prompts/UI2/` replaces the Milestone light palette. Principles §1, provenance (§7), the
Demo banner, ticket language and accessibility rules are unchanged.
- **Palette** (`frontend/styles/tokens.css`, one dark theme): night `#050b18 / #0d1a33 / #1a2c52` (scene), page `#0a1324`,
  panel `#111c33`, inset `#16223d`, control `#1a2945`; ivory ink `#f4ecdc`, muted `#a9b4ca`; antique gold `#dcb76c`
  (actions, route, brand), champagne `#f0d9a8` (active nav, focus), saffron `#f2a24e` (selected places only);
  success `#52c48f`, warning `#eab45a`, danger `#f07d6e`, info `#86b6ea`, Simulation lilac `#b7b2ff` + hatch.
- **Surfaces:** scene → page → panel → inset → control. Panels over a scene use `--panel-scene` (mostly solid, no blur
  glass). Shadows are cast light (`--shadow-panel`), never grey card shadows.
- **Type:** Fraunces (hero 40→68 px on home only, display 32→52 px once per page), IBM Plex Sans for UI and data,
  Plex Mono for IDs/codes only. Sentence case; no all-caps eyebrows.
- **Shape and motion:** radius by hierarchy (control 8, panel 14, planner 22). One orchestrated entrance per screen
  (`--dur-scene`); other motion answers an action. Reduced motion and the STATIC tier stop all non-essential motion.
- **Tiers:** STATIC / 2D / 3D (`lib/visual.ts`); 3D is progressive enhancement, one canvas per screen, lazy, on demand. Chosen automatically (no user control since D-028).
- **Rahii (D-024, replaces the D-023 3D target and §9 below):** Rahii, the blue explorer bird of the `prompts/UI2`
  character sheet (warm brown eyes, orange beak, explorer hat with compass badge, orange scarf, backpack with
  bedroll, cream chest), is the only mascot. One modular SVG (viewBox 120×140) whose parts (body, head, eyes with
  separate pupils and eyelids, brows, two-part beak, wings, feet, hat, scarf, pack) move independently; expressions
  are data set as CSS custom properties, so a mood never swaps the drawing. Motion is CSS keyframes on transform and
  opacity, paused when the tab is hidden or Rahii is off screen; reduced motion is scoped to Rahii. No filters, glow
  or emoji; a thin gold rim light ties it to the night scene. One contextual slot per screen (compact in chat, large
  on WakeGate and home). Behaviour comes from the pure engine in `components/rahii/engine/` (D-024). Status: engine
  built (step 1); character, motion, host and screen replacement are later steps. Until then the existing SVG
  companion (`RahiiFigure.tsx`, `CompanionArt.tsx`) stays in use.

## Night Route implementation map (stages 3–11, D-023)
| Screen / pattern | Code | Classes |
|---|---|---|
| Search activity | `components/results/SearchActivity.tsx` | segments grouped by mode, one combining step |
| Route card | `components/results/RouteCard.tsx`, `RiskChip.tsx`, `JourneyStrip.tsx` | timetable times, +day mark, `--mode-*` tokens |
| Itinerary rail + leg details | `components/option/LegTimeline.tsx`, `LegDetails.tsx` | `.leg-details` disclosure, badge per attribute |
| Journeys list | `app/journeys/page.tsx` | `.journey-row`, upcoming / past |
| Booking workspace | `components/booking/BookingWorkspace.tsx`, `LegBookingCard.tsx`, `TravellerForm.tsx`, `EventTimeline.tsx` | `.journey-head`, `.callout[data-tone]`, `.step`, `.booking-card.ticket`, `.booking-facts`, `.history` |
| Trip progress | `components/booking/TripProgress.tsx` | `.progress-*`; phases by schedule; live sources below it, each labelled (D-027) |
| Status | `components/booking/StatusPill.tsx`, `lib/status.ts` (`journeyTone`) | `.status-pill[data-tone]` + text, never colour alone |
| Recovery | `app/recovery/[caseId]/page.tsx`, `components/recovery/RecoveryOptionCard.tsx` | recommended marker + label |
| About / Demo | `app/about/page.tsx`, `app/demo/page.tsx` | `.about-*`, `.scenario-grid`, two-step confirm |
| Dialogs, drawer, popover | `ApprovalDialog`, `ModeSwitchDialog`, `PolicyAssistantDrawer`, `NotificationBell` | `.modal-overlay`, `.modal`, `.drawer`, `.popover` |
| Shared states | `components/ui/EmptyState.tsx`, `ErrorState.tsx`, `app/not-found.tsx`, `app/error.tsx` | `.empty-state`, `.error-state` (request ID), `.fallback-page` |
| Forms | travellers, return date, hotel nights | `.form-card`, `.field-label`, `.field-input` |
| Live tracking (D-027) | `components/booking/LiveTracking.tsx`, `usePhoneLocation.ts`, `lib/tracking.ts`; markers in `RouteMap` (`markers` prop) | `.track-block`, `.track-line`, `.track-risk` (`.callout[data-tone]`); phone = champagne ring "Your phone", aircraft = gold arrow by track |
| Calendar (D-027) | `components/booking/CalendarPanel.tsx` | `.cal-panel`, `.cal-item`, `.cal-actions`, `.cal-reminders` |
| Work in progress (D-026) | `components/shell/BusyNotice.tsx`, `lib/busy.ts` (`useBusyNotice`) | `.busy-notice`, `.busy-glyph`; same place and surface as `.wake-notice`, never shown with it |

Rules kept: one WebGL canvas per screen; Simulation is lilac + hatch + the word; buttons carry no glow; small screens wrap the nav rather than hide items.

## Implementation map (Phase 6)
| Spec | Code |
|---|---|
| §3 colour tokens (light + dark) | `frontend/styles/tokens.css`; Tailwind aliases in `app/globals.css` (`bg-paper`, `text-ink-muted`, `border-line`, `bg-teal`, `bg-saffron`, `text-sim`, …) |
| §4 type: Fraunces / IBM Plex Sans / IBM Plex Mono | `app/fonts.ts` (next/font, self-hosted at build); `.display` (once per page), `.mono` (tabular figures) |
| §5 radii, motion durations, elevation | `--radius-*`, `--dur-*`, `--shadow-float`; global reduced-motion override in `globals.css` |
| §8 Button variants | `.btn` + `.btn-primary / -secondary / -quiet / -danger` |
| §6 ticket notch (booking cards only), perforation | `.ticket`, `.perforation` |
| §6 journey strip | `components/results/JourneyStrip.tsx` (duration-scaled, gaps hatched, overnight shaded, aria-hidden; facts are in text) |
| §7 provenance badges, Simulation hatch | `components/provenance/ProvenanceBadge.tsx` (only renderer), `.sim-hatch` |
| §7 Demo banner | `components/shell/DemoBanner.tsx` |
| §9 Rahii (D-024) | `components/rahii/character/{RahiiSvg.tsx,expressions.ts}` + `app/rahii.css`: one modular SVG (viewBox 0 0 120 140), 11 expressions as CSS variables, CSS keyframe motions on transform/opacity, paused when hidden or off screen, still under reduced motion / STATIC tier / user setting. Engine `components/rahii/engine/*`, store + runtime + bridges, slot `Rahii.tsx`. Screens: home (180), plan (72), journey (72), recovery (72), chat (40, compact), WakeGate (120). Dev lab `/rahii-preview`. *Earlier row (Phase 6): `Rahii.tsx`/`poses.ts`/`useRahiiState.ts`, 4 poses + 8 states, Motion library; superseded.* |

Contrast rule applied: saffron is never used for text (≈2.4:1 on paper); the Recommended card uses a saffron border and marker plus the text label.
No UI/UX, frontend-design, accessibility or design-system skill is installed in this Claude Code environment (checked at Phase 6); DESIGN.md is the sole design authority (DECISIONS D-014).

---


DESIGN.md proposal (for approval)
MargDarshak should look like a calm, confident Indian travel product with an editorial feel: 
warm paper backgrounds, deep teal actions, saffron highlights, a soft serif for headlines 
and a precise sans for data, and a mascot built from the most familiar object on Indian 
roads, the milestone. Approve or edit this tab; at Phase 6 Claude Code reconciles it with 
the installed design skills and commits it as docs/DESIGN.md .
1. Design principles
1. Journeys, not search results. Every screen shows the whole trip as one connected 
line; legs are segments of that line, never isolated cards.
2. Truth is visible. Provenance badges are first-class design elements with a fixed visual 
language. Simulation is unmistakable without being alarming.
3. Calm density. Show the decision-relevant numbers (total, duration, arrival, transfers, 
risk) large; put everything else one click away (progressive disclosure).
4. Time is spatial. Durations and waiting times are drawn to scale wherever a journey 
appears, so a 6-hour layover looks long.
5. Warm, not loud. One accent colour per screen region, flat surfaces, hairline borders, 
no decorative gradients.
6. Rahii reacts, never interrupts. The mascot lives in one fixed slot per screen and 
mirrors real state.
2. Visual identity: “Milestone”
The identity borrows from Indian highway milestones (white stone, coloured cap, a place 
code and a distance) and from railway timetables (dense, aligned, monospaced numbers). 
It should feel like a well-made printed ticket and timetable, brought to a modern screen.
3. Colour tokens
Token Light Dark Use
--paper #FAF7F2 #101716 Page background
--surface #FFFFFF #17201F Cards, panels
1 / 7
Token Light Dark Use
--surface-2 #F2EEE6 #1E2928 Insets, table stripes, input fills
--line #E3DDD2 #2C3A38 Hairline borders, dividers
--ink #14201F #ECF1EF Primary text
--ink-muted #5E6B69 #9FAFAC Secondary text, quiet badges
--marg-teal #0E6B63 #3FB3A6 Primary actions, links, selected states
--marg-teal-
strong
#0B5751 #62C7BB Hover/pressed
--saffron #E8912D #F0A64F Recommended label, Rahii cap, key 
highlights (sparingly)
--success #2E7D4F #5CB884 Confirmed, SAFE
--warning #B7791F #E0A84A TIGHT, stale cache, CACHED amber
--danger #C0392B #E8766A Failed, RISKY, disruption
--info #2F6FA3 #6FA7D6 Live data, neutral notices
--sim #4B4FA6 #8E92E6 Simulation badge and banner (always with 
hatch pattern + text)
--sim-tint #ECECF8 #23244A Simulation banner background
Rules: no gradients on surfaces; saffron never used for large areas; status colours always 
paired with an icon and text; contrast ≥ 4.5:1 for text.
4. Typography
Role Font (Google Fonts) Size / line height Notes
Display (page 
titles, hero)
Fraunces, opsz auto, 
weight 560
40/44 desktop, 
30/34 mobile
Used once per page at most
Heading IBM Plex Sans, 600 22/28, 18/24 Section and card titles
Body IBM Plex Sans, 400 15/22 All prose and labels
Small IBM Plex Sans, 500 13/18 Badges, meta
2 / 7
Role Font (Google Fonts) Size / line height Notes
Data IBM Plex Mono, 500, 
tabular figures
15/20, 13/18 Times, prices, codes (DEL, 
12018, SIM-8KQ2), durations
IBM Plex has a Devanagari family, so Hindi UI can be added later without changing the 
system.
5. Layout, spacing, shape and motion
Grid: 12 columns, max content width 1200 px, 24 px gutters desktop, 16 px mobile side 
gutters.
Spacing scale: 4, 8, 12, 16, 24, 32, 48, 64.
Radii: 6 (inputs, badges), 10 (cards), 16 (sheets and dialogs); tickets use a notched 
edge on booking cards only.
Elevation: borders first; one soft shadow level for floating elements (dropdowns, 
dialogs).
Motion: 120 ms (hover, press), 200 ms (expand, tab), 320 ms (sheet, route reveal); 
ease-out for enter, ease-in for exit; route cards stagger by 40 ms on first reveal only; 
everything respects prefers-reduced-motion .
Icons: Phosphor icons, regular weight, 20 px default; custom mode glyphs (bus, train, 
flight, hotel, cab) drawn in the same stroke style. No emoji anywhere in the UI.
6. Screen layouts
Screen Layout Signature element
Landing / search Paper background, Fraunces 
headline left, a ticket-shaped 
search panel (From ⇄ To, date, 
travellers, budget, preferences) 
spanning the width; “Tell Rahii 
instead” switches the panel to chat 
in place
Ticket panel with perforated 
divider between From/To and the 
rest
3 / 7
Screen Layout Signature element
Planning 
workspace
Desktop: 360 px left rail 
(conversation or requirement 
summary, filters), main column of 
route cards; mobile: requirements 
collapse to a summary chip bar
Search progress as a list of 
sources with live provenance 
chips
Route card One row: departure → arrival times 
in mono, a time-scaled journey 
strip (mode segments sized by 
duration, transfer gaps hatched, 
overnight shaded), total price 
range, transfers, risk chip, labels; 
expands in place to legs
Journey strip
Route detail Vertical timeline of legs with 
transfer blocks showing buffer and 
margin; per-leg alternatives in a 
side sheet with facet filters; hotels 
below the arrival
Buffer gauge in each transfer 
block
Bus alternatives Grouped list: Real, Book on partner 
sites, Demo inventory (hatched 
header); facet chips for AC, seat 
type, berth, coach make, operator
Seat-type icons and layout (2+1) 
inline
Booking 
workspace
Left: legs as boarding-pass cards 
(status stamp, booking mode, 
reference in mono, actions); right: 
journey summary and event 
timeline
Status “stamps” (Confirmed by 
supplier / Demo booking / You 
reported)
Recovery board Top: what happened (incident strip 
on the journey line); middle: 
dependency chain showing which 
legs are at risk; bottom: options as 
side-by-side columns with cost 
delta, fees, arrival change, risk, 
approval needed
Journey line with the broken 
segment highlighted
Itinerary Day-grouped timeline, references, 
check-in reminders, return trip 
attached below
Printable layout
4 / 7
Screen Layout Signature element
Demo control 
centre
Scenario cards with “Start”, fault 
injector per leg, disrupt-now 
buttons
Hatched Simulation styling 
throughout
7. Provenance and Demo visuals
Badges are small pill shapes with an icon and text: Live (info dot), Cached · age 
(clock), Timetable snapshot (year) (book), Estimate (tilde), Book on site (arrow-out), 
Not available (dash).
Simulation uses --sim  with a 45° hatch fill and the word “Simulation”; it is never 
colour alone and never smaller than other badges.
Demo banner: full-width, 40 px, --sim-tint  background with hatch at the left edge, 
text “Demo Mode: some buses, hotel rooms and all bookings here are simulated. No 
real tickets are issued.”, plus the mode switch. Sticky under the top bar; not 
dismissable.
Journey pages carry a Demo/Live tag next to the title regardless of current session 
mode.
8. Components to specify in DESIGN.md
Button (primary, secondary, quiet, danger), IconButton, Input, LocationCombobox 
(results grouped by city with stations/airports indented, kind icon, code in mono, state), 
DateField, Stepper, Chips (filter, choice), ProvenanceBadge, StatusStamp, RiskChip, 
JourneyStrip, LegRow, TransferBlock, RouteCard, BoardingPassCard, ApprovalDialog 
(lists exact actions, amounts, fees, expiry countdown), EventTimeline, Toast, EmptyState, 
ErrorState (with request ID), Skeletons sized to final content, DemoBanner, ModeTag.
9. Rahii: original mascot specification
[Superseded by D-024: Rahii is the explorer bird described in the Night Route section at the top of this file. The
"living milestone" text below is the original approved proposal, kept unchanged as history.]
Concept: Rahii is a small, living Indian highway milestone: a rounded white stone body 
with a saffron cap, two large expressive eyes on the face plate, short legs, and a tiny 
satchel strap. The face plate shows a three-letter place code and a number (for example 
“BLR 214”) that can reflect the current destination. The silhouette (rounded tombstone 
shape with a cap) is recognisable at 32 px and unlike generic robot mascots.
5 / 7
SVG structure: one viewBox="0 0 120 140"  with named groups: body , cap , plate 
(text), eyes  (pupils as separate shapes), brows , mouth , satchel , legs , shadow . Poses 
are transforms and shape swaps on these groups, animated with Motion; no raster 
images.
Core pose Look Motion Cap colour
idle Neutral smile, eyes 
forward
Blink every 4–6 s, 2 px float 
on a 3 s loop
Saffron
thinking Eyes up-left, one brow 
raised, mouth small
Pupils drift, a dotted path 
draws itself above the cap
Saffron
celebrating Eyes closed in a happy 
arc, open smile
One hop with squash-and-
stretch, cap pops up and 
settles, small ticket confetti 
(once)
Teal
concerned Brows angled, mouth 
flat, small sweat drop
Slight lean back, sweat drop 
slides once
Amber (--
warning )
Other states (waking , listening , confused , found , explaining , working , relieved , 
resting ) reuse these poses with brow, eye and cap-colour variants until extra poses are 
drawn in Phase 9. Simulated confirmations use celebrating  with demo copy.
Budgets: under 60 KB gzipped for all poses; transforms and opacity only; paused when 
off-screen or tab hidden; static poses under reduced motion; sizes 40 px (inline), 72 px 
(panels), 120 px (empty states and WakeGate).
10. Explicitly avoided
Purple/blue gradient backgrounds, glassmorphism, glowing borders, generic grids of 
identical cards, oversized headings over empty space, emoji as icons, stock travel photos, 
decorative blobs, dark-mode-only design, and any visual that makes simulated data look 
like real inventory.
11. Approval checklist
Overall direction (“Milestone”: warm paper, teal actions, saffron highlights)
Colour tokens, including the Simulation colour and hatch
6 / 7
Typography (Fraunces + IBM Plex Sans + IBM Plex Mono)
Screen layouts and signature elements (journey strip, boarding-pass cards, recovery 
journey line)
Rahii concept (living milestone) and the four core poses
Avoid list
7 / 7