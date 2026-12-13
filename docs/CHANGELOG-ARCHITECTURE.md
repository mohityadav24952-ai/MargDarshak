<!-- CHANGELOG: text export of initials/Change log.pdf (authoritative). Amendments: see docs/DECISIONS.md (D-001 Supabase replaces Neon). -->

Architecture change log
On 13 Dec 2026 all 8 critical and 19 important review findings and 9 of 10 optional findings 
were applied to the blueprint, plus the user’s additional requirements on testing, Render 
reliability, provenance, design direction and Demo Mode. No previously agreed 
requirement was removed; the only requirement-level changes are additions.
Critical corrections
ID Change Sections
C1 Re-quote only for SUPPLIER/SANDBOX legs; 
simulated bookings of cached offers record 
“booked at cached price”; cached flights served 
up to 7 days with warnings; SerpApi warms 5 
corridors × 3 dates weekly; demo scenarios use 
the nearest warmed date; Ignav marked lifetime 
quota, no QUOTE capability
§2 step 14, §5.2, §5.4, §5.5, §11.5, 
§9.3
C2 Kick-driven Saga runner with no idle DB 
queries; lazy process_due  for approval expiry 
and scheduled faults; startup recovery; --
workers 1 ; keep-awake ping caveat (Render 
hours, Neon untouched by /healthz )
§0 rule 8, §1, §6.8, §9.2, §11.4, §12.5
C3 New sim_ledger  table; simulators write only 
there, in their own transaction; reconciliation 
reads it through get_status()
§5.3, §6.1, §6.4, §7, §11.3
C4 One active Saga per journey (partial unique 
index); recovery supersedes running Sagas; 409 
SAGA_ACTIVE ; second disruption attaches to 
the open case
§6.1, §6.4, §6.7, §7.2, §9.4
C5 State machine: NOT_STARTED → PROCESSING  on 
user click (consent event); AWAITING_APPROVAL 
only for price increases; REPLACED  state; 
rejected cancellations return to the prior status; 
BOOK_LEG  approval kind removed
§6.2, §6.6, §7.2
1 / 6
ID Change Sections
C6 Gemini removed from rag_answer  and every 
user-text task (router flag + test); Cloudflare 
Workers AI 768-dim embeddings
§0 rule 6, §3.6, §3.7, §12.2, §13.1
C7 Datameet timetable: year badge, confidence 
0.5, +60 min buffer into flights, never 
Recommended into a flight; dataset date 
recorded on Day 0
§4.7, §4.9, §4.10, §4.14, §5.2, §5.5, 
§7.2
C8 Schema adds sim_ledger  and 
api_idempotency ; 30 tables
§7.1, §7.2, §7.3
Important corrections
ID Change Sections
I1 Return trips as linked journeys (plan-return , 
parent_journey_id , outbound_journey_id )
§2 step 22, §3.2, §4.12, §7.2, 
§9.3
I2 Hard budget prunes at 100%, preference allows 
115% with flag; same split for deadline and modes
§4.6, §9.4
I3 arrive_by_point  with city-centre egress time §4.2, §9.4
I4 Flexible-timing legs resolved during the join 
(backward, forward, merged)
§4.6
I5 SIMULATED  confidence 0.6; full confidence table §4.9
I6 Typed BusAttributes  with per-field provenance; 
facet contract; mixed coaches; Live Mode hides 
facets
§4.1, §4.13, §9.4
I7 Leg replacement transaction re-points 
dependencies; recovery options store full 
snapshots
§6.7, §3.3, §7.2
I8 offer_provider_id  on legs, 
executor_provider_id  on bookings
§4.1, §5.2, §6.1, §7.2
I9 API idempotency storage and dependency §6.4, §9.2, §10
2 / 6
ID Change Sections
I10 Book-call 5xx treated as unknown and reconciled §6.5, §6.2
I11 Recovery options re-validated before execution; 
approvals voided on regeneration; 409 
OPTION_STALE
§3.3, §6.6, §9.4
I12 LangGraph checkpoint retention §3.7, §7.4
I13 Ignav booking links fetched on click and counted; 
new handoff-link endpoint
§5.2, §9.3
I14 Per-task prompt token budgets; smaller Groq 
model if Day-0 limits favour it
§3.6
I15 Copyright-safe policy corpus (gitignored raw 
copies, own summaries committed)
§3.7, §10, §13.1
I16 Added pyyaml , tzdata , respx , .python-
version , services/due.py , 
services/demo_service.py , 
security/idempotency.py , 
booking/replacement.py , 
route_engine/timetable.py , facets.py , 
simulated/ledger.py , clock.py , 
scripts/export_openapi.py , frontend package 
list
§10, §12
I17 Rahii artwork: original SVG, four core poses, spec 
in the DESIGN.md proposal tab
§8.5, §16, DESIGN.md proposal
I18 Timeline recalculated (58 h + 8 h contingency, 6 
days at ~11 h/day; ~8 days at 8 h/day); Day 0 folded 
into Day 1; cut order
§14
I19 Full test matrix with named tests per area and 
phase
§13.3
3 / 6
Optional corrections
ID Applied Change
O1 Yes Gantt replaced by a day-based plan table (§14)
O2 Yes Flight eligibility threshold 150 km (§4.4)
O3 Deferred Mid-journey hotel for overnight layovers via POST 
/journeys/{id}/stays  stays a future item; hotel 
suggestion is still shown
O4 Yes GET polling uses an in-memory per-IP bucket, no 
DB writes (§9.2, §13.1)
O5 Yes CSP and security headers (§13.1, §10)
O6 Yes Vercel and Render terms added to external 
dependencies (§16)
O7 Yes Task references kept; fourth concurrent search 
gets 429 SEARCH_BUSY  (§6.8, §9.2)
O8 Yes Separate Neon branches for dev, local tests and CI 
(§12.1)
O9 Yes Duration limits applied as post-filters (§4.6)
O10 Yes OpenRouter data-collection deny verified on Day 0 
(§3.6)
User requirements added in this round
Requirement Where it is implemented
Testing beyond route engine and Saga 
(feasibility, ranking, Saga, API contracts, 
Demo isolation, provenance, PII, provider 
failures, quotas, E2E journeys)
§13.3 matrix; phases P1–P8 list their tests
No in-process task trusted across 
sleep/restart/deploy
§0 rule 8, §6.8, §9.2, §12.5, §13.2, 
CLAUDE.md rule 6
4 / 6
Requirement Where it is implemented
Provenance preserved across the whole 
journey; simulated never shown as real
§0 rules 1–2, §5.5, §11.2, §13.3
Premium commercial travel-tech design; 
original SVG Rahii with four core poses; 
DESIGN.md for approval
DESIGN.md proposal tab, §8.5, §8.6, §14.8
Demo Mode ON by default, persistent 
banner, explicit labels, switchable, no silent 
changes to existing journeys, Live Mode 
never shows simulated inventory
§11.1, §11.2, §8.2, §9.3, §16 resolved decisions
Final CLAUDE.md CLAUDE.md tab
Verification performed after the edits
Cross-references: every section reference in the main tab (§1–§16) points to an 
existing section; companion tabs referenced in §0 exist.
Tables vs code: every table named in §2, §5, §6, §9 and §11 exists in the §7.2 DDL; 
table count is 30; new columns (offer_provider_id , executor_provider_id , 
parent_journey_id , outbound_journey_id , heartbeat_at , 
options_generated_at , price_basis , due_at , is_demo  on notifications, 
timetable_year ) are used where described.
State transitions: every leg status used in §6 appears in the journey_legs.status 
CHECK; Saga statuses (incl. SUPERSEDED ), step statuses, approval statuses (incl. 
VOIDED ) and booking statuses match their CHECK lists.
API contracts: every endpoint mentioned in §2, §4, §5, §6 and §11 is in the §9.3 table; 
error codes used in the text are in the §9.4 table.
Folder structure vs roadmap: every file named in §14 phases exists in the §10 tree, 
and every new module in the tree is assigned to a phase.
Feature → phase → test: every MUST and SHOULD row in §14.1 has a phase and at 
least one row in §13.3.
Stale text search: no remaining references to polling every 5 seconds, a 6-hour 
display TTL, Gemini in RAG chains, a 28-table schema or a provider_id  column on 
legs.
5 / 6
Requirements preserved: nothing from the brief or earlier rounds was removed. 
Items still deferred are the same as before (real-money booking, live pan-India buses, 
live train availability, live hotel prices, live delay feeds, email/Telegram, accounts, cab 
APIs, public HTTP MCP, Google Places, international, price prediction) plus O3.
Timeline recalculation
Phase Before After Reason
P0 3 h (separate Day 
0)
3 h (inside Day 
1)
Fits the 6-day maximum
P1 5 h 5.5 h Idempotency, mode switch, OpenAPI export
P2 9 h 10 h Timetable rules, flexible legs, facets, 
warming
P3 8 h 9 h Ledger, exclusivity, process_due , 
scheduled faults
P4 5 h 5.5 h Re-validation, replacement transaction
P5 6 h 6.5 h Privacy routing, Hinglish golden tests
P6 8 h 9 h DESIGN.md reconciliation, Rahii poses
P7 5 h 5 h Return trips added, offset by reuse of 
search flow
P8 4 h 4.5 h Five E2E journeys, redeploy check
P9 8 h 8 h Contingency
Total 61 h 66 h 6 days at ~11 h/day
6 / 6