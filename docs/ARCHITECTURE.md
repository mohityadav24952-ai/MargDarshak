<!-- ARCHITECTURE: text export of initials/margdarshak1.pdf (authoritative). Amendments: see docs/DECISIONS.md (D-001 Supabase replaces Neon). -->

> **Amendment D-001 (13 Dec 2026):** wherever this document says Neon, read Supabase Postgres (session pooler). Anonymous sessions are backed by Supabase Auth anonymous sign-in JWTs verified by FastAPI; the X-Session-Token path remains as fallback. See DECISIONS.md.

MargDarshak: Technical Architecture & 
Implementation Blueprint
Dec 13, 2026  · mohit
0. Scope, inputs and guiding principles
MargDarshak is built as a modular monolith: one FastAPI backend on Render, one Next.js 
frontend on Vercel, one Neon Postgres database with pgvector. Everything below is 
designed for a solo developer using Claude Code over a 3-day core build plus 2–3 days of 
polish, deployment and contingency.
Inputs this blueprint consolidates. The original project brief, both clarification rounds, 
the verified integration research and the critical engineering review of 13 Dec 2026 (all 
accepted amendments are applied; see the Change log tab). No separate PRD file exists; 
every agreed requirement is restated where it is implemented, and §15 lists them as a 
validation checklist. Companion tabs: DESIGN.md proposal (for approval before Phase 6), 
CLAUDE.md (instructions for Claude Code) and Change log.
Non-negotiable rules (copy into CLAUDE.md ).
1. Never fabricate live inventory, prices, availability or booking confirmations. Every 
value carries a provenance label: LIVE , CACHED , STATIC , ESTIMATED , SIMULATED , 
HANDOFF  or UNAVAILABLE , and that label travels with the value through search, 
comparison, journey, booking, itinerary, recovery, notifications and exports.
2. Simulated data exists only inside Demo Mode and is labelled on every screen where it 
appears. Live Mode never shows simulated inventory, prices or bookings. Switching 
modes never modifies existing journeys or bookings.
3. Booking state transitions, money calculations, feasibility, route ranking and Saga 
compensation are deterministic code. An LLM never changes booking state.
4. A confirmed booking is never cancelled without an explicit, unexpired user approval 
for that exact action.
5. No unauthorized scraping, private-app APIs, or bypassing of OTP, CAPTCHA, payment 
or identity checks. Train booking goes through IRCTC handoff.
6. Passenger names, phone numbers, emails and ID numbers never reach an LLM 
provider, logs or analytics. User-written text never goes to a provider whose free tier 
uses content for product improvement (Gemini free tier).
7. Free tiers only. No Redis, Kafka, Docker, Kubernetes or local models.
1 / 116
8. Render reliability: never assume an in-process task survives sleep, restart or deploy. 
All critical state is persisted in Postgres before work starts, every pending operation 
is recoverable on startup or on the next request, and time-based events are evaluated 
lazily from persisted timestamps, never from in-memory timers.
9. One active Saga per journey; every supplier call carries an idempotency key; every 
state change writes an event in the same transaction.
10. The UI follows the installed design skills and the approved docs/DESIGN.md . Claude 
Code inspects installed skills before writing any styled frontend component.
How Claude Code should use this document. Work phase by phase from §14. Each phase 
names its files, tests and Definition of Done. When a detail is missing here, choose the 
simplest option that respects the rules above and record it in docs/DECISIONS.md ; never 
invent a provider capability.
Units and conventions. Money is stored as integer paise (amount_minor , currency INR ). 
Times are stored as timestamptz  in UTC and displayed in Asia/Kolkata . IDs are UUIDv4 
except reference data, which uses readable text keys (for example city:dehradun , 
stn:DDN , apt:DEL ).
1. Overall system architecture
The system has three deployables and no message broker: the browser talks to FastAPI 
over HTTPS/JSON, FastAPI talks to Neon and to external providers, and all long-running 
work (searches, Saga steps) runs as in-process asyncio tasks whose state lives in 
Postgres.
flowchart LR 
  subgraph Browser[Browser - Next.js on Vercel] 
    UI[Pages and components] 
    RQ[TanStack Query cache] 
    ST[Zustand: session token, demo flag] 
  end 
  subgraph Render[FastAPI on Render - single instance] 
    API[API routers /api/v1] 
    SEC[Session, rate limit, PII scrub] 
    SVC[Domain services] 
    RE[Route engine] 
    ORCH[Booking orchestrator + Saga coordinator] 
    RUN[Saga runner loop] 
    AG[LangGraph agents: Planner, Recovery Advisor] 
2 / 116
    RAG[RAG retriever + answerer] 
    LLM[LLM router + fallback chain] 
    REG[Provider registry] 
  end 
  subgraph Ext[External services] 
    IG[Ignav flights] 
    SA[SerpApi Google Flights] 
    LLMs[Groq / Cloudflare / Gemini / OpenRouter] 
  end 
  DB[(Neon Postgres + pgvector)] 
  MCP[MCP server - stdio, local] 
  UI --> RQ --> API 
  API --> SEC --> SVC 
  SVC --> RE --> REG 
  SVC --> ORCH --> REG 
  RUN --> ORCH 
  SVC --> AG --> LLM --> LLMs 
  AG --> RAG --> DB 
  AG --> RE 
  REG --> IG 
  REG --> SA 
  REG --> DB 
  SVC --> DB 
  ORCH --> DB 
  MCP --> SVC
Components and responsibilities
Component Responsibility Talks to Never does
Next.js 
frontend
Rendering, forms, 
optimistic UI, polling, 
Rahii states
Backend REST only Hold API keys, 
compute prices or 
feasibility
API routers HTTP contract, 
validation, auth by 
session token, status 
codes
Services Contain business 
logic or SQL
3 / 116
Component Responsibility Talks to Never does
Security layer Anonymous session 
tokens, per-
IP/session rate limits, 
PII scrubbing
usage_counters , 
app_sessions
Block health 
checks
Domain 
services
Use-case logic: 
locations, 
requirements, 
searches, journeys, 
hotels, notifications
Repositories, route engine, 
orchestrator, agents
Call providers 
directly (they go 
through the 
registry)
Route engine Candidate 
generation, 
combination, 
feasibility, buffers, 
scoring, ranking
Provider registry, 
reference data
Call an LLM
Provider 
registry + 
adapters
Normalize provider 
data into LegOption , 
declare capabilities, 
attach provenance, 
enforce Demo 
isolation
External APIs, local 
reference tables, cache
Rank or combine 
routes
Booking 
orchestrator
Public booking API: 
create journey, book 
leg, request cancel, 
record handoff
Saga coordinator, state 
machine, approvals
Execute supplier 
calls inline from an 
HTTP request 
without a Saga 
step
Saga 
coordinator + 
runner
Durable steps, 
idempotency, retries, 
reconciliation, 
compensation, 
restart recovery
Adapters 
(book/status/cancel), 
saga_steps , 
booking_events
Cancel a 
confirmed 
booking without 
an approval row
4 / 116
Component Responsibility Talks to Never does
LangGraph 
agents
Planner 
(conversation, 
extraction, 
clarification, 
explanation) and 
Recovery Advisor 
(explains 
deterministic 
options)
LLM router, route engine, 
RAG, services
Change booking 
state, invent 
options
RAG Policy ingestion, 
hybrid retrieval, cited 
answers
policy_documents , 
policy_chunks , LLM 
router
Provide fares, 
availability or 
schedules
LLM router Task-based provider 
chains, budgets, 
timeouts, circuit 
breaker, JSON 
validation
Groq, Cloudflare Workers 
AI, Gemini, OpenRouter
Receive 
passenger PII
MCP server Read-only external 
tool interface over 
the same services
Domain services Book, cancel or 
approve anything
Communication rules
1. Frontend → backend: REST JSON at /api/v1 , headers X-Session-Token  and (on 
POST/PUT/PATCH) Idempotency-Key . Long operations return 202 Accepted  plus a 
resource ID; the frontend polls every 1.5–3 seconds. No WebSockets or SSE in v1, 
because polling survives Render cold starts and proxy timeouts.
2. Backend → providers: one shared httpx.AsyncClient  with per-provider timeouts, 
wrapped by cache and quota checks.
3. Backend internal: plain Python calls between modules. Work that outlives a request 
(search runs, Saga steps) is written to Postgres first and then executed by an in-
process task. If the instance sleeps, restarts or redeploys, the work is resumed from 
the database on startup or on the next request (§6.8); nothing critical lives only in 
memory.
5 / 116
4. Agents → domain: LangGraph nodes call service functions directly. MCP is an 
outward-facing interface only, not an internal bus.
Notification architecture
Notifications are in-app only for v1: rows in notifications , created by the orchestrator, 
Saga runner and journey monitor, and fetched by the frontend with a 15-second poll (3 
seconds on active booking and recovery screens). Email and Telegram are deferred (see 
§15) because they add credential handling and deliverability work without improving the 
demo.
Authentication
No mandatory login. POST /api/v1/sessions  issues a random 256-bit token; the 
backend stores only its SHA-256 hash in app_sessions . Every journey, search and 
booking belongs to a session, and every request checks ownership. Optional accounts are 
deferred; the app_sessions.user_id  column is reserved so they can be added without a 
data migration.
2. Complete user journey and system workflows
Only four of the 22 steps use an LLM (extraction, clarification wording, explanations, 
recovery wording), and each has a deterministic fallback, so the whole journey still works 
with every LLM provider down. Every step that outlives its HTTP request persists its state 
first (rule 8).
# Step Component → 
function
Data in → out Tables LLM? On failure
1 User opens app WakeGate  → GET 
/healthz ; POST 
/sessions  if no 
token
none → session 
token, 
demo_mode=true
app_sessions No Backend asleep: Rahii 
waking  state, retry 
every 3 s up to 90 s, 
then error state with 
retry button
2 Demo Mode init session_service.cr
eate_session
first visit → 
demo_mode=true ; 
persistent banner
app_sessions No Token rejected: 
frontend discards it 
and creates a new 
session
3 Enter 
requirements
Structured form 
( SearchForm ) or 
chat (ChatComposer )
form fields or free 
text
search_sessions , 
chat_messages
No Validation errors 
inline; nothing is sent 
until valid
6 / 116
# Step Component → 
function
Data in → out Tables LLM? On failure
4 Conversational 
extraction
planner_graph  node 
extract_requiremen
ts  via 
llm.router.structu
red()
scrubbed text + 
current requirements 
→ 
RequirementsPatch  
JSON
search_sessions.re
quirements , 
LangGraph 
checkpoints
Yes All providers fail or 
JSON invalid twice: 
fallbacks.parse_re
quirements  (regex, 
English + Hinglish 
relative dates, 
location lookup) and a 
prompt to use the 
form
5 Autocomplete + 
entity resolution
location_service.s
earch(q) ; 
location_service.r
esolve(name)
prefix text → ranked 
LocationSuggestion
[]  (with state for 
same-name places); 
free-text city → 
location ID or 
candidates
locations  (pg_trgm 
index)
No Zero matches: “Did 
you mean” from 
trigram similarity; 
ambiguous or 
unresolved city 
becomes a 
clarification
6 Missing info 
detection + 
clarification
requirements_servi
ce.validate()  then 
node 
ask_clarification
requirements → 
missing_fields[] , 
conflicts[]  → one 
question
chat_messages Wording only LLM down: template 
question per missing 
field 
( fallbacks.CLARIFY
_TEMPLATES )
7 Multimodal 
discovery
search_service.sta
rt_search()  persists 
a search_runs  row, 
then a background 
task runs 
route_engine.engin
e.search()  → 
ProviderRegistry.s
earch_leg()  per 
unique segment
TripRequirements  → 
LegOption[]  per 
segment with per-
facet provenance
search_runs , 
provider_cache , 
usage_counters , 
trains , 
train_stops , 
locations
No Provider error or 
quota exhausted: 
that facet 
UNAVAILABLE , search 
continues and 
progress says why. 
Instance restarted 
mid-run: run marked 
failed  
(“interrupted”) on 
next read, user 
retries in one click. 
Live Mode never 
queries simulated 
adapters
8 Combination 
generation
route_engine.templ
ates.build()  + 
combine.beam_join(
)
hubs + leg options → 
candidate itineraries
none (in memory, 
results persisted at 
step 11)
No No candidates: widen 
hubs once (K 4→7), 
then return empty 
result with reasons
9 Feasibility 
validation
route_engine.feasi
bility.check()
itinerary → pass/fail + 
violated rule codes
none No Infeasible itineraries 
dropped; counts kept 
for the “why so few 
results” note
10 Cost, duration, 
buffers
buffers.required_b
uffer() , 
fares.estimate() , 
scoring.metrics()
itinerary → totals, 
margins, risk level
transfer_times No Missing fare: 
estimated range with 
ESTIMATED ; missing 
time: flexible-timing 
leg resolved against 
the next fixed leg 
(§4.6)
11 Ranking + 
recommendation
ranking.rank()  
(Pareto front, 
weighted score, 
diversity, dedup, 
post-filters)
candidates → up to 6 
JourneyOption  with 
labels and reason 
codes
journey_options No Ranking never fails; 
ties broken by 
departure time
11b Explanation planner_graph  node 
explain_results
reason codes of top 3 
→ 2–3 sentence 
summary
chat_messages Yes Template sentences 
from reason codes
7 / 116
# Step Component → 
function
Data in → out Tables LLM? On failure
12 Detailed 
exploration + leg 
swap
GET /options/{id} , 
GET 
.../legs/{seq}/alt
ernatives  (with 
facets), POST 
/options/{id}/swap
-leg
option → legs; 
alternative choice → 
new re-evaluated 
option 
( derived_from_opti
on_id )
journey_options No Swap infeasible: 
response lists broken 
rules (for example 
“buffer 40 min < 180 
min required”), 
original option 
unchanged
13 Hotel discovery hotel_service.sear
ch(city, dates)
city + dates → OSM 
properties (STATIC ); 
room offers HANDOFF  
in Live Mode, 
SIMULATED  
(separately labelled) 
in Demo Mode
hotels , 
provider_cache
No No properties: 
handoff search link 
only
14 Select journey journey_service.cr
eate_from_option()
option ID (+ hotel 
choice) → Journey  
with normalized legs 
and dependencies; 
is_demo  copied from 
the session and 
immutable
journeys , 
journey_legs , 
leg_dependencies
No Re-quote is required 
only for legs whose 
booking mode is 
SUPPLIER  or 
SANDBOX  and whose 
price is older than 30 
min. HANDOFF  legs 
show “price 
confirmed on 
supplier site”; 
SIMULATED  bookings 
of cached offers 
record “booked at 
cached price fetched 
<date>”. No re-
search is triggered 
automatically 
(protects quotas)
15 Booking 
workspace init
GET 
/journeys/{id}  
(runs 
process_due(journe
y)  first)
journey → legs, 
bookings, booking 
modes, travellers 
form, allowed actions
journeys , 
journey_legs , 
bookings , 
journey_traveller
s
No Ownership mismatch: 
404
16 Book a leg orchestrator.book_
leg()  creates 
saga_executions  + 
saga_steps  
(persisted), then 
kicks the runner, 
which executes 
adapter.book()
leg + travellers + 
idempotency key → 
booking in 
PROCESSING  → 
terminal state
bookings , saga_* , 
booking_events , 
api_idempotency , 
sim_ledger  (Demo)
No Another Saga active 
on the journey: 409 
SAGA_ACTIVE . Reject 
→ FAILED  + recovery 
case. Timeout or 5xx 
→ UNKNOWN  → 
reconcile. Handoff → 
HANDOFF_REQUIRED
17 Status tracking Frontend polls GET 
/journeys/{id}  and 
/events?after=
event cursor → new 
events
booking_events No Poll errors back off to 
10 s and show a stale-
data chip
18 Unified itinerary journey_service.it
inerary()  (+ .ics  
export)
journey → ordered 
timeline with refs, 
buffers, provenance 
labels on every row
journeys , 
journey_legs , 
bookings
No Missing references 
shown as “pending”; 
simulated rows 
prefixed “[DEMO]”
19 Disruption 
detection
journey_monitor.ev
aluate(journey) , 
called from 
process_due  on 
every journey read, 
after Saga events, 
and on demo 
disruption injection
leg status/time 
change or due 
scheduled fault → 
DISRUPTED  + 
downstream 
AT_RISK
booking_events , 
notifications , 
demo_faults
No No live feed 
connected: monitor 
only reacts to 
supplier and demo 
events and says so in 
the UI. Scheduled 
demo disruptions fire 
on the first read after 
their time, never from 
a timer
8 / 116
# Step Component → 
function
Data in → out Tables LLM? On failure
20 Alternative 
discovery
recovery_graph  
nodes load_context  
→ 
find_alternatives  
(route engine 
anchored search) → 
assess_impacts
disrupted leg + 
downstream 
deadlines → 
RecoveryOption[]  
with full offer 
snapshots, costs, 
fees, feasibility
recovery_cases No (LLM only in 
draft_recommend
ation )
No feasible 
alternative: options 
become “keep and 
travel later”, “rebook 
downstream” or 
“cancel journey”
21 Saga recovery + 
compensation
recovery_graph.awa
it_approval  
(interrupt) → 
orchestrator.execu
te_recovery()  re-
validates the option, 
supersedes any 
running Saga, then 
creates Saga steps
chosen option + 
approval → 
compensation and 
new booking steps
approvals , saga_* , 
bookings , 
booking_events
No Option no longer 
valid: options 
regenerated, user 
chooses again. 
Cancel fails: retried 3 
times, then 
CANCEL_FAILED  + 
manual-action 
notification; 
dependent new 
bookings are not 
made
22 Plan return trip POST 
/journeys/{id}/pla
n-return
journey → new search 
session with origin 
and destination 
swapped, return date, 
same travellers 
count; resulting 
journey has 
parent_journey_id
search_sessions , 
journeys
No No return date: the 
form asks for it
3. Agentic AI architecture
MargDarshak has exactly two LLM-backed agents, the Travel Planner and the Recovery 
Advisor, plus a RAG answerer used by both. Everything that decides money, feasibility, 
ranking or booking state is a deterministic service the agents call.
3.1 Responsibility split
Responsibility Owner Why
Understand free-text 
requirements, handle 
edits (“make it cheaper”, 
“leave Friday instead”)
Planner agent (LLM 
structured output)
Natural language is the one thing code 
cannot parse well
Phrase clarifying 
questions
Planner agent (LLM, 
template fallback)
Wording only; which field is missing is 
decided by 
requirements_service.validate()
Explain 
recommendations
Planner agent (LLM 
over reason codes)
Explains facts computed by the ranker; 
cannot add new facts
9 / 116
Responsibility Owner Why
Policy and FAQ answers RAG answerer Grounded in curated documents with 
citations
Explain recovery 
options and trade-offs
Recovery Advisor 
(LLM over 
deterministic 
options)
Options, fees and feasibility come from 
code
Route generation, 
combination, feasibility, 
buffers, cost, duration, 
scoring, ranking
route_engine Must be correct and testable
Provider normalization, 
provenance
providers Data honesty
Booking state 
transitions, Saga, 
idempotency, retries, 
compensation
booking Financial correctness
3.2 Travel Planner graph
flowchart TD 
  START((message or form)) --> ingest[ingest_message - scrub PII, store] 
  ingest --> intent{classify_intent} 
  intent -- policy question --> rag[rag_answer] 
  intent -- requirements or edit --> extract[extract_requirements - LLM JSON] 
  intent -- select or compare --> respond[respond_about_options] 
  extract --> resolve[resolve_entities - locations] 
  resolve --> validate[validate_requirements] 
  validate -- missing or ambiguous --> clarify[ask_clarification] 
  validate -- complete --> search[run_route_search - route engine] 
  search --> explain[explain_results] 
  rag --> END((END)) 
  clarify --> END 
  explain --> END 
  respond --> END
10 / 116
classify_intent : deterministic first (form submissions and button actions carry an 
explicit intent ); free text goes to a small LLM classification with keyword fallback 
(policy , refund , baggage , cancel  → policy; option references → select).
extract_requirements : returns a RequirementsPatch , never a full replacement, so 
edits mid-conversation do not wipe earlier answers. The patch is validated by 
Pydantic; invalid output is retried once on the next provider, then the regex fallback 
runs. Golden tests cover English and Hinglish inputs (“kal”, “parso”, “agle shukravar”, 
“8k ke andar”).
validate_requirements : essential fields are origin, destination, departure date and 
traveller count. Budget, deadline, comfort, modes, hotel need and return date are 
optional with defaults. Conflicts (deadline before departure, hard budget below the 
cheapest feasible estimate) produce a question.
run_route_search : persists a search_runs  row and starts the background search; 
the graph does not block on providers.
respond_about_options : answers questions about existing results (“why is option 2 
slower?”) from stored reason codes and metrics only; it never invents options or 
prices.
Changing requirements after results exist bumps requirements_version ; results 
from older versions are marked stale and a new search starts automatically.
A return date in the requirements produces a “Plan return” action after the outbound 
journey is selected (§4.12); the outbound search stays one-way.
3.3 Recovery Advisor graph
flowchart TD 
  T((disruption or failed step)) --> load[load_context - legs, bookings, 
dependencies] 
  load --> find[find_alternatives - route engine anchored search] 
  find --> assess[assess_impacts - fees, deadlines, feasibility] 
  assess --> draft[draft_recommendation - LLM wording + RAG policy snippets] 
  draft --> wait[await_decision - interrupt] 
  wait -- option chosen --> approve{needs approval?} 
  approve -- cancels a confirmed booking --> appr[await_approval - interrupt] 
  approve -- no --> exec[hand to Saga coordinator] 
  appr -- approved --> exec 
  appr -- rejected or expired --> wait 
  exec --> END((END))
11 / 116
The options list is built in assess_impacts  with stable IDs (opt_keep_wait , 
opt_rebook_leg_1 , opt_shift_downstream , opt_cancel_all ), and each option stores 
full offer snapshots for any leg it would book. The LLM may order and explain them but its 
output is validated so that every option ID it mentions exists; unknown IDs are dropped. 
Before execution, orchestrator.execute_recovery()  re-validates the chosen option 
(feasibility, availability through the adapter where supported, quote age); if anything 
changed, the case returns to OPTIONS_READY  with regenerated options and any approval 
is voided.
3.4 State schemas
class PlannerState(TypedDict): 
    search_session_id: str 
    is_demo: bool 
    last_user_text: str            # already PII-scrubbed 
    intent: Literal['requirements', 'policy', 'select', 'smalltalk'] | None 
    requirements: dict             # TripRequirements.model_dump() 
    requirements_version: int 
    missing_fields: list[str] 
    conflicts: list[str] 
    clarification: str | None 
    search_id: str | None 
    reply: str | None 
    citations: list[dict] 
    llm_trace: list[dict]          # provider, model, latency_ms, 
fallback_used 
class RecoveryState(TypedDict): 
    recovery_case_id: str 
    journey_id: str 
    trigger: dict                  # event type, leg_id, saga_step_id 
    context: dict                  # legs, bookings, dependencies snapshot 
    options: list[dict]            # RecoveryOption.model_dump() 
    recommendation_text: str | None 
    chosen_option_id: str | None 
    approval_id: str | None 
    status: str
12 / 116
3.5 Tool calling, checkpointing, approval
Tool calling is deliberately narrow. Graph nodes call services deterministically. The 
LLM is never handed booking, cancel or payment tools. Structured extraction uses 
the provider’s JSON-schema or function-calling mode where Day-0 tests confirm 
support, otherwise JSON mode plus Pydantic validation. This keeps behaviour 
identical across providers with different tool-calling quality.
Checkpointing: langgraph-checkpoint-postgres  (PostgresSaver , async) on the 
same Neon database. thread_id  is search_session_id  for the planner and 
recovery_case_id  for recovery. Checkpoint tables are created by 
checkpointer.setup()  and excluded from Alembic autogenerate.
Human approval: await_decision  and await_approval  use LangGraph 
interrupt() . The API resumes the graph with Command(resume=...)  when the user 
posts a decision. The approval itself is also written to the approvals  table, which the 
Saga coordinator checks independently; the graph is never the only guard.
3.6 LLM router and fallback strategy
Task Chain (first → 
last)
Input sensitivity Timeout Prompt 
budget
Output
classify_intent , 
extract_requirements
Groq → 
Cloudflare 
Workers AI → 
OpenRouter 
:free  (non-
training 
endpoints only)
User-written 
text, scrubbed
10 s per 
call
≤ 1,200 
input 
tokens
JSON 
validated by 
Pydantic
rag_answer Groq → 
Cloudflare 
Workers AI → 
OpenRouter 
:free  (non-
training only)
User question, 
scrubbed, + 
public policy 
text
15 s ≤ 2,500 
input 
tokens (5 
chunks)
Text + citation 
IDs
ask_clarification , 
explain_results
Groq → 
Cloudflare → 
Gemini
System-built 
facts only (field 
names, reason 
codes)
10 s ≤ 800 Plain text, ≤ 80 
words
13 / 116
Task Chain (first → 
last)
Input sensitivity Timeout Prompt 
budget
Output
draft_recommendation Gemini → Groq → 
Cloudflare
Option facts 
only, no 
traveller data, 
no user text
15 s ≤ 1,500 JSON: ordered 
option IDs + 
text
Query embeddings (RAG) Cloudflare 
Workers AI 
embedding model 
(768-dim)
User question, 
scrubbed
5 s n/a 768-float 
vector; on 
failure, full-
text retrieval 
only
Rules implemented in agents/llm/router.py :
1. Gemini’s free tier is excluded from every task whose input contains user-written text, 
including RAG questions and embeddings, because free-tier content is used for 
product improvement. The router enforces this from a per-task contains_user_text 
flag; a unit test asserts no such task can route to Gemini.
2. Each call checks the provider’s daily budget in usage_counters  (set to 80% of the 
limit observed in the provider console on Day 0) before sending.
3. 429, 5xx or timeout opens a 60-second circuit for that provider (in memory; losing it 
on restart is harmless) and moves to the next in the chain. Total budget per task is 25 
seconds.
4. Prompts are kept within the per-task token budget above because Groq’s free tier 
has low tokens-per-minute limits on large models; if Day-0 checks show a smaller 
Groq model has higher limits and passes the extraction golden tests, it is used for 
classify_intent  and extract_requirements .
5. OpenRouter requests set its provider data-collection preference to deny; if no free 
endpoint remains under that setting (verify on Day 0), OpenRouter is dropped from 
the chains.
6. Every response is logged as metadata only: task, provider, model, latency, tokens, 
fallback flag. Prompt and response text are not logged.
7. Identical requests (hash of task + normalized input) are cached in provider_cache 
for 24 hours.
When all LLMs are unavailable: the chat panel shows “Rahii is resting; use the form”, the 
structured search form remains fully functional, explanations and clarifications use 
templates, recovery options are listed with template text, and the policy assistant returns 
the top retrieved passages with citations instead of a generated answer.
14 / 116
3.7 Where LangChain, LangGraph, RAG and MCP fit
LangGraph: the two agent graphs, checkpointing and interrupts. Nothing else. 
Checkpoints older than 7 days are purged (§7.4).
LangChain: only langchain-core  message types (a LangGraph dependency) and 
langchain-text-splitters  for RAG chunking. Model calls go through our own 
router on the OpenAI-compatible APIs, which is simpler to make provider-agnostic 
than LangChain model wrappers.
RAG architecture: policy sources (railway refund rules, class descriptions, airline 
baggage and cancellation pages, hotel and bus FAQs) are collected on Day 0. Because 
airline and hotel pages are copyrighted, raw copies live in 
backend/data/policies_raw/  which is gitignored and never published; what is 
committed is backend/data/policies/*.md  written as the developer’s own 
summaries with front-matter (title, publisher, source URL, fetched date). Government 
railway rules may be kept verbatim. scripts/ingest_policies.py  chunks (~800 
characters, 100 overlap, header-aware), embeds with the Cloudflare Workers AI 768-
dimension embedding model (exact model ID verified on Day 0, because the 
dimension is fixed in the schema), and writes policy_chunks . Retrieval is hybrid: 
pgvector cosine top 8 plus Postgres full-text top 8, merged with reciprocal-rank 
fusion to the top 5; if embeddings fail, full-text only. Answers must cite chunk IDs; the 
answerer rejects citations that were not retrieved; the UI shows short snippets with a 
link to the source and “policy as of <date>, verify with the operator”. RAG never 
answers fare, availability or schedule questions; those intents are routed to search.
MCP architecture: backend/app/mcp_server/server.py  uses the official Python 
mcp  SDK (FastMCP) over stdio for local use in Claude Desktop or Claude Code; it is a 
separate entrypoint and is never imported by the web app. Tools: search_locations , 
plan_journey  (returns ranked options), get_journey_option , 
get_journey_status , ask_policy , list_demo_scenarios . All tools are read-only or 
create search sessions only, validate inputs with the same Pydantic schemas, run with 
a demo session, and respect the same rate limits. A public HTTP MCP endpoint is 
deferred because it needs real authentication.
4. Multimodal route engine
The engine is a bounded hub-and-template search: at most 3 legs and 2 transfers, at most 
7 transfer hubs, at most 15 options per leg and a beam of 20 partial itineraries per 
template. This keeps one search under ~40 provider segment lookups and well under a 
15 / 116
second of CPU, while still finding combinations like Dehradun → Delhi (bus) → Bangalore 
(flight) and Dehradun → Haridwar (bus) → Delhi (train) → Bangalore (flight).
4.1 Core data structures
@dataclass(frozen=True) 
class LegQuery: 
    mode: Mode                      # FLIGHT | TRAIN | BUS | HOTEL 
    origin: LocationRef             # city or concrete station/airport/bus 
point 
    destination: LocationRef 
    date: date                      # local date in Asia/Kolkata 
    earliest_departure: datetime | None 
    passengers: int 
    is_demo: bool 
@dataclass(frozen=True) 
class LegOption: 
    option_ref: str                 # stable hash: provider + service id + 
times 
    mode: Mode 
    offer_provider_id: str          # who supplied the offer (ignav, 
datameet_trains, sim_bus ...) 
    service_name: str               # 'IndiGo 6E 2134', '12018 Shatabdi', 'AC 
Sleeper (2+1)' 
    from_loc: str                   # location id (stn:DDN, apt:DEL, 
busp:...) 
    to_loc: str 
    depart_at: datetime | None      # None = flexible timing (road estimate) 
    arrive_at: datetime | None 
    duration_min: int 
    price: PriceRange               # min/max minor units, per passenger + 
total 
    classes: list[FareClass]        # train classes, flight fare families 
    attributes: FlightAttributes | TrainAttributes | BusAttributes | None 
    provenance: ProvenanceSet       # schedule, price, availability, booking 
-> label + fetched_at 
    booking_mode: BookingMode       # SUPPLIER | SANDBOX | SIMULATED | 
HANDOFF | NONE 
    handoff_url: str | None         # may be resolved lazily (Ignav links 
cost quota) 
    is_simulated: bool 
16 / 116
class Attr(BaseModel, Generic[T]):   # every attribute carries its own 
provenance 
    value: T | None                  # None = not known; never a guessed 
default 
    provenance: Provenance 
class BusAttributes(BaseModel): 
    operator_id: Attr[str]; operator_name: Attr[str] 
    ac: Attr[bool] 
    seat_types: Attr[set[Literal['sleeper', 'seater', 'semi_sleeper']]]   # 
several = mixed coach 
    berth_types: Attr[set[Literal['single', 'double']]]                  # 
sleepers only 
    layout: Attr[Literal['1+1', '2+1', '2+2', '1+1+1']] 
    coach_make: Attr[Literal['volvo', 'scania', 'mercedes_benz', 
'bharatbenz', 'ashok_leyland', 'eicher', 'tata', 'other']] 
    multi_axle: Attr[bool] 
    class_tier: Attr[Literal['luxury', 'premium', 'standard']] 
    amenities: Attr[set[str]]        # charging_point, water, blanket, wifi, 
washroom, reading_light ... 
    boarding_points: Attr[list[StopPoint]]; dropping_points: 
Attr[list[StopPoint]] 
    seats_available: Attr[int] 
    seat_map: Attr[SeatMap]          # per-seat type, deck, berth, price, 
availability 
    cancellation_rules: Attr[list[FeeRule]] 
class TrainAttributes(BaseModel): 
    train_number: str; train_type: str | None 
    classes_available: set[str]      # SL, 3A, 2A, 1A, CC, EC, 2S, 3E 
    running_days_verified: bool 
    timetable_year: int | None       # from the dataset; shown in the badge 
class FlightAttributes(BaseModel): 
    airline: str; flight_numbers: list[str]; stops: int 
    cabin_bag_kg: Attr[int]; checked_bag_kg: Attr[int] 
    fare_family: Attr[str]; refundable: Attr[bool] 
@dataclass 
class Itinerary: 
    legs: tuple[LegOption, ...] 
17 / 116
    transfers: tuple[TransferInfo, ...]   # hub, transfer_min, 
required_buffer_min, margin_min 
    metrics: Metrics | None = None        # cost range, duration, waiting, 
comfort, risk, confidence
4.2 Location, station and airport resolution
1. Every searchable place is a row in locations  with a kind  (city , rail_station , 
airport , bus_point ) and a city_id  linking stations, airports and bus points to their 
city. Suggestions show the state, so same-name places (Aurangabad, Bilaspur) are 
distinguishable.
2. The user always picks a city (or a specific station/airport). The engine expands a city 
to its members: airports with IATA codes, railway stations by code and a default bus 
point.
3. Cities without an airport or major station are still valid: the engine reaches them 
through nearby hubs (for example Dehradun’s airport DED  and stations DDN , HW  via 
Haridwar).
4. Intra-city transfers (station → airport) use transfer_times ; if a pair is missing, the 
estimate is haversine_km × 1.4 / 22 km/h + 20 min  with ESTIMATED  provenance.
5. Arrival point: requirements carry arrive_by_point  (city_centre  by default, or 
station_or_airport ). For city_centre , deadline checks and displayed “arrive by” 
include egress time from the last airport, station or bus point to the city centre (from 
transfer_times , else the estimate above). Bengaluru’s airport is far from the city, so 
this changes real results.
4.3 Transfer-hub discovery
hubs.select(origin_city, dest_city)  returns up to K = 4 hubs (widened once to 7 if 
no result):
Candidate pool: cities with hub_rank  set (≈ 40 cities with a major airport and/or rail 
junction, seeded from data/seeds/hubs.csv ) plus access hubs: any city within 300 
km of the origin or destination that has an airport or a major station.
Detour filter: keep hub h only if d(o,h) + d(h,dest) ≤ 1.35 × d(o,dest) , or h is an 
access hub.
Score: detour_ratio − 0.1 × hub_rank_bonus , lowest first.
18 / 116
4.4 Candidate templates and mode eligibility
Template Shape Used when
T0 o → d (any eligible mode) Always
T1 o → h → d For each selected hub h
T2 o → a1 → a2 → d a1 is an access hub near origin, a2 an access hub or 
hub near destination, a1 ≠ a2; at most 3 such pairs
Mode eligibility per leg (deterministic, from straight-line distance and available 
stations/airports):
Mode Eligible if Source in v1
Flight Both ends have an airport and straight-
line distance ≥ 150 km (so short real 
routes like Dehradun–Delhi are 
considered)
Ignav, SerpApi fallback, cache
Train Both ends have stations and at least one 
train in train_stops  serves them in 
order on that date (§4.14)
Datameet static timetable
Bus Distance ≤ 900 km Road estimate + handoff in both modes; 
simulated inventory additionally in 
Demo Mode
User mode preferences remove modes; they never add ineligible ones.
4.5 Segment search and search budget
1. Collect unique segments (mode, from_city, to_city, date)  across all templates. 
Later legs search both the departure date and the next day.
2. Run segment searches concurrently (asyncio.gather , max 6 in flight) through 
ProviderRegistry.search_leg() , which applies cache, quotas and Demo isolation.
3. Cap each segment at 15 options after provider-side sorting (cheapest + fastest + 
spread across the day).
4. Hard budget: 40 segment lookups and 20 seconds per search; remaining segments 
are marked UNAVAILABLE  (“not searched: time budget”).
19 / 116
4.6 Combination and pruning (beam join)
For each template, legs are joined left to right. A partial itinerary is extended by leg option 
x  only if all of these hold:
x.depart_at ≥ prev.arrive_at + required_buffer(prev, x)  (flexible-timing legs: 
see below).
Waiting time at the hub ≤ 12 h, or the user allows an overnight stay and a hotel 
suggestion is attached.
Budget: if strictness.budget = hard , running lower-bound cost ≤ budget (100%); if 
preference , ≤ budget × 1.15 with an over-budget flag and reason code.
Deadline: if strictness.arrive_by = hard , earliest possible arrival (including 
egress for city_centre ) ≤ deadline; if preference , late options are kept with a 
LATE_BY_X  reason and ranked lower.
User-selected modes: hard  removes other modes; preference  only weights them.
Post-filters after all templates finish (they need the complete set): total duration ≤ 2 × 
the fastest complete itinerary + 4 h; max_duration_min  if set.
After each leg, keep the best 20 partials by partial score. Complexity per template is O(L 
× B × N) with L ≤ 3, B = 20, N ≤ 15.
Flexible-timing legs (road estimates in Live Mode) have a duration but no clock time. 
During the join they are carried as pending_duration . When the next fixed leg is joined, 
the flexible leg is scheduled backwards: arrive = next.depart_at − required_buffer , 
depart = arrive − duration , and the itinerary is kept only if that departure is not 
before the user’s earliest departure. A flexible last leg is scheduled forward from the 
previous arrival plus buffer. Two consecutive flexible legs are merged into one road 
estimate. Unit tests cover all three cases.
4.7 Connection buffers (buffers.py )
Arriving by → 
departing by
Base buffer Extra Notes
Train → train, 
same station
45 min +45 min if inbound 
train runs > 12 h
Long-distance trains 
run late more often
Train → train, 
different station
60 min + intra-city transfer 
time
20 / 116
Arriving by → 
departing by
Base buffer Extra Notes
Bus → train 90 min + transfer time Road delay variance
Bus → flight 120 min before 
departure at the 
airport
+ transfer time + 60 
min road-delay 
margin
Domestic check-in 
and bag-drop cut-
offs
Train → flight 120 min before 
departure at the 
airport
+ transfer time + 30 
min
Flight → any 45 min after arrival 
(60 with checked 
bags)
+ transfer time Deplaning and 
baggage
Any → hotel none Check-in time from 
hotel data, default 
12:00
Early arrival flagged, 
not pruned
margin = actual_gap − required_buffer . Risk: SAFE  if margin ≥ 60 min, TIGHT  if 0–59 
min, infeasible if negative. Legs whose schedule provenance is a timetable snapshot 
(STATIC  from Datameet) add a further 60 minutes to any buffer into a flight, because 
their times may be outdated. Values live in one module with a docstring table and are unit-
tested; they are product assumptions, not airline or railway rules, and the UI says so.
4.8 Overnight and time handling
All times are timezone-aware; train stop times use day_offset  from the timetable to 
cross midnight.
A layover overlapping 23:00–05:00 longer than 4 h is flagged overnight_layover  and 
triggers a hotel suggestion at the hub.
Overnight legs (sleeper bus, overnight train, red-eye flight) carry overnight=true , 
which the comfort score uses and the UI shows with a moon marker.
4.9 Scoring and ranking
Metrics per itinerary: cost_mid  (midpoint of range), duration_min , transfers , 
waiting_min , comfort  (0–1, mode/class table in scoring.py ), risk  (worst transfer 
margin), confidence  (weakest price/schedule facet: LIVE  1.0, CACHED  0.9 (0.7 if older 
21 / 116
than 48 h), STATIC  0.7, Datameet timetable snapshot 0.5, ESTIMATED  0.4, SIMULATED 
0.6). Simulated data gets 0.6 so that clean demo inventory never outranks real data simply 
for being complete.
score = w_c \hat{c} + w_d \hat{d} + w_t \cdot transfers + w_r \cdot risk + 
w_k (1 - comfort) + w_u (1 - confidence)
Each metric is min-max normalized within the result set. Weight profiles: balanced  (0.30, 
0.30, 0.10, 0.15, 0.10, 0.05), cheapest  (0.60, 0.15, 0.05, 0.10, 0.05, 0.05), fastest  (0.15, 0.60, 
0.10, 0.10, 0.0, 0.05), comfort  (0.20, 0.20, 0.15, 0.10, 0.30, 0.05).
Ranking pipeline (ranking.py ):
1. Dedup: signature = sequence of (mode, from_loc, to_loc, provider service 
id) . Itineraries sharing modes and hubs with departures within 60 minutes collapse 
into one card with variants.
2. Pareto front on (cost, duration, transfers, risk).
3. Labelled picks: Recommended (best weighted score), Cheapest, Fastest, Most 
comfortable.
4. Diversity: fill up to 6 cards with Pareto members that differ in mode mix or hub from 
cards already chosen.
5. Reason codes per card (CHEAPEST_OVERALL , SAVES_X_MIN_VS_DIRECT , 
SAFE_BUFFER_X_MIN , CONTAINS_ESTIMATED_FARE , CONTAINS_SIMULATED_LEG , 
OVER_BUDGET_BY_X ), which the explainer turns into text.
Itineraries containing a simulated leg can only exist in Demo Mode and always carry 
CONTAINS_SIMULATED_LEG .
4.10 Missing or incomplete provider data
Missing Handling Provenance
Train fare Distance-slab estimate per class 
(fares.py ), shown as a ±15% range
ESTIMATED
Train availability Not shown; “Check on IRCTC” handoff UNAVAILABLE  + 
HANDOFF
22 / 116
Missing Handling Provenance
Train timings Dataset snapshot; badge shows 
“Timetable snapshot (<year>)”; 
confidence 0.5; +60 min buffer into 
flights; never the Recommended 
connection into a flight, only an 
alternative
STATIC
Train running days If the dataset lacks them, leg is shown 
with “running days not verified” and 
confidence 0.4
STATIC
Bus schedule (Live 
Mode)
Flexible-timing road leg: duration = road 
km / 45 km/h, fare range ₹1.2–2.4 per km; 
bus attributes all UNAVAILABLE , so filters 
are hidden with an explanation
ESTIMATED  + 
HANDOFF
Flight result for a 
segment
Segment skipped; other modes still 
combine
UNAVAILABLE
Flight baggage or fare 
rules
Shown as “not provided by source”, 
never assumed
UNAVAILABLE
Hotel price Handoff link in Live Mode; simulated 
room offers only in Demo Mode, in their 
own labelled block
HANDOFF  / 
SIMULATED
4.11 Last-mile suggestions
lastmile.suggest()  adds a cab suggestion to a transfer or to the first/last leg when the 
distance is over 8 km: estimated duration and a fare range from a per-km table 
(ESTIMATED ), plus a map directions link. No cab API is integrated; Ola, Uber and Rapido 
deep links are optional once their official URL schemes are verified.
4.12 Return trips
Requirements may include return_date . The outbound search is one-way. After the 
outbound journey is selected, “Plan return” (POST /journeys/{id}/plan-return ) 
creates a new search session with origin and destination swapped, the return date, the 
same traveller count and preferences, and an optional hotel check-out constraint from the 
23 / 116
outbound stay. The resulting journey stores parent_journey_id , and the itinerary view 
shows both journeys together. Each journey keeps its own Saga and recovery, so a 
disruption on the outbound never silently changes the return.
4.13 Bus attributes, operators and filters
Every bus option carries a typed BusAttributes  (§4.1). Filters are computed from the 
options actually returned for that leg:
// facets in GET /options/{id}/legs/{seq}/alternatives 
[{"field": "ac", "values": [{"value": true, "count": 7}, {"value": false, 
"count": 3}]}, 
 {"field": "seat_types", "values": [{"value": "sleeper", "count": 6}, 
{"value": "seater", "count": 5}, {"value": "semi_sleeper", "count": 1}]}, 
 {"field": "coach_make", "values": [{"value": "volvo", "count": 4}, {"value": 
"scania", "count": 2}]}, 
 {"field": "operator_id", "values": [{"value": "op_himgiri", "label": 
"Himgiri Travels (demo)", "count": 3}]}]
A facet appears only if at least one option has a known value for it; values with zero 
options never appear, so unavailable categories are never offered.
Mixed coaches (sleeper + seater) match both the sleeper and seater filters; per-seat 
type, deck and berth live in seat_map .
Berth filter (single/double) appears only when sleepers exist.
Filter logic: OR within a field, AND across fields. Sort options: departure, duration, 
price, seats available.
Operators: each option is one operator’s departure; the alternatives list shows every 
operator returned. Real operator brands appear only as handoff destinations or real 
data; simulated inventory uses the operator naming decided in §16.
Live Mode: buses are road estimates with handoff links, so all bus attributes are 
UNAVAILABLE  and the filter panel says “bus categories appear when real listings are 
available; book on the operator or aggregator site”.
4.14 Train timetable specifics
Running days in the dataset apply to the train’s departure from its origin station. For a 
passenger boarding mid-route, the date at the origin is travel_date − 
day_offset(boarding_station) , and that date’s weekday is checked against 
running_days .
24 / 116
Arrival date at the alighting station = origin date + its day_offset .
Searches for a train leg on day D also consider trains that left their origin on D−1 or 
D−2 and reach the boarding station on D.
On Day 0 the dataset’s date is recorded in trains.dataset_version , and its year is 
shown in every train badge.
5. Provider integration and data provenance
Every provider is an adapter that declares its capabilities and returns normalized 
LegOption s with a provenance label per data facet. The route engine and orchestrator 
only talk to the registry, so adding a provider is one new file plus one registry line.
5.1 Adapter contract (providers/base.py )
class Capability(Flag): 
    SEARCH = auto(); QUOTE = auto(); AVAILABILITY = auto() 
    BOOK = auto(); STATUS = auto(); CANCEL = auto() 
    REFUND_INFO = auto(); HANDOFF = auto() 
class ProviderAdapter(ABC): 
    id: ClassVar[str] 
    mode: ClassVar[Mode] 
    capabilities: ClassVar[Capability] 
    is_simulated: ClassVar[bool] = False 
    default_provenance: ClassVar[Provenance] 
    async def search(self, q: LegQuery) -> SearchResult: ...            # 
options + per-facet provenance 
    async def quote(self, option_ref: str, pax: int) -> Quote: ...      # 
fresh price, expires_at 
    async def availability(self, option_ref: str) -> Availability: ... 
    async def book(self, req: BookRequest) -> BookResult: ...           # 
req.idempotency_key is mandatory 
    async def get_status(self, idempotency_key: str, supplier_ref: str | 
None) -> BookResult: ... 
    async def cancel(self, req: CancelRequest) -> CancelResult: ...     # 
req.idempotency_key is mandatory 
    def handoff_url(self, option: LegOption) -> str | None: ...
25 / 116
The base class implementation of every method raises CapabilityNotSupported . Callers 
check adapter.capabilities  first; the orchestrator picks the booking mode from the 
capability set (BOOK  → SUPPLIER / SANDBOX / SIMULATED ; otherwise HANDOFF  if HANDOFF ; 
otherwise not bookable). Errors are typed: ProviderTimeout , ProviderRateLimited , 
ProviderRejected(reason) , ProviderUnavailable , QuotaExhausted .
5.2 Provider inventory for v1
Provider ID Mode Capabilities Real or 
simulated
Provenance Notes
ignav Flight SEARCH, 
HANDOFF
Real LIVE  on fresh 
call, CACHED  from 
cache
One-time 1,000 free 
requests (lifetime, 
not monthly); hard 
cap 900 lifetime, 
30/day. Booking 
links are a separate 
billable call: fetched 
only when the user 
clicks “Book on 
site”, counted 
against the cap, 
cached 6 h. No 
QUOTE capability: 
prices are never 
“re-quoted” 
through Ignav
serpapi_flights Flight SEARCH, 
HANDOFF
Real LIVE  / CACHED Free tier 
250/month, 
50/hour; caps 
200/month, 
40/hour. Used to 
warm demo 
corridors (§5.4) and 
as a gap-filler. 
Handoff is a pre-
filled Google 
Flights search URL, 
not a billable 
booking-options 
call
26 / 116
Provider ID Mode Capabilities Real or 
simulated
Provenance Notes
datameet_trains Train SEARCH, 
HANDOFF
Real reference 
data 
(snapshot)
schedule STATIC 
(“Timetable 
snapshot 
(<year>)”), price 
ESTIMATED , 
availability 
UNAVAILABLE , 
booking HANDOFF
Local tables, no 
network calls; 
IRCTC handoff
road_estimate Bus SEARCH Computed ESTIMATED Flexible-timing road 
leg, never 
presented as a bus 
service
bus_handoff Bus HANDOFF Real links HANDOFF Pre-filled search 
links to bus 
aggregators where 
an official URL 
pattern is verified, 
else their home 
page
osm_hotels Hotel SEARCH, 
HANDOFF
Real property 
data
property STATIC , 
price and 
availability 
UNAVAILABLE
From local hotels 
table, © 
OpenStreetMap 
contributors
sim_bus Bus SEARCH, QUOTE, 
AVAILABILITY, 
BOOK, STATUS, 
CANCEL, 
REFUND_INFO
Simulated 
(Demo only)
SIMULATED Deterministic 
generator per 
corridor and date; 
operators per §16 
decision; writes 
only to sim_ledger
sim_rooms Hotel QUOTE, 
AVAILABILITY, 
BOOK, STATUS, 
CANCEL, 
REFUND_INFO
Simulated 
(Demo only)
SIMULATED Room offers 
attached to real 
OSM properties, 
labelled demo-only; 
writes only to 
sim_ledger
sim_supplier Any BOOK, STATUS, 
CANCEL, 
REFUND_INFO
Simulated 
(Demo only)
booking 
SIMULATED
Executes simulated 
bookings of real 
flight or train offers 
in Demo Mode; 
issues no ticket; 
writes only to 
sim_ledger
27 / 116
Provider ID Mode Capabilities Real or 
simulated
Provenance Notes
duffel_sandbox Flight SEARCH, QUOTE, 
BOOK, STATUS, 
CANCEL
Sandbox 
(OPTIONAL)
SANDBOX  booking Duffel test mode, 
Duffel Airways only; 
never mixed with 
Indian inventory; 
idempotency 
support verified 
before use
A leg records two providers: offer_provider_id  (where the offer came from, e.g. 
ignav ) on journey_legs , and the executor (sim_supplier , sim_bus , duffel_sandbox 
or none for handoff) on each bookings  row.
5.3 Registry and Demo isolation (providers/registry.py )
registry.for_search(mode, is_demo)  returns real adapters always, and simulated 
adapters only when is_demo=True . In Live Mode simulated adapters are never 
constructed for a request, so no simulated inventory, price or booking can appear.
Simulated adapters assert q.is_demo  in every method and raise 
DemoIsolationError  otherwise. A unit test calls each simulated adapter with 
is_demo=False  and expects the error.
registry.for_booking(leg)  returns sim_supplier  or the simulated adapter only if 
leg.is_demo ; the database enforces the same rule with a check constraint (§7).
Results from simulated adapters are kept in a separate list in each segment result 
(real_options , simulated_options ). The ranker may combine them only in Demo 
Mode and tags the itinerary; the UI groups simulated listings under “Demo inventory, 
not real”.
Simulated adapters never read or write bookings ; their “supplier side” is 
sim_ledger , written in its own transaction (§6.4), so reconciliation tests exercise two 
independent records.
28 / 116
5.4 Caching, quotas and freshness
Data Cache key Freshness rule Shown as
Flight search 
(Ignav/SerpApi), 
public use
provider + 
from + to + 
date + pax
Served from cache up to 7 days old; 
amber warning after 24 h; a live call 
happens only on a cache miss and 
within daily caps
CACHED , 
“fetched 2 h 
ago” / “fetched 
3 days ago, 
prices may 
have changed”
Demo corridors same scripts/warm_flight_cache.py 
warms 5 corridors × 3 dates (+7, 
+14, +21 days) weekly via SerpApi 
(~60 calls/month); demo scenarios 
pick the nearest warmed date
CACHED  with 
fetch date
Ignav booking links ignav_id 6 h, fetched on click HANDOFF
LLM responses task + input 
hash
24 h not shown
Location search none (DB 
query, < 20 
ms)
none none
Quota checks happen before every external call in providers/quota.py  using 
usage_counters , and quota counters are incremented in the same transaction that 
records the call. When Ignav reaches its cap, the registry uses cache only for Ignav and 
SerpApi for misses within its caps; the search progress shows “live flight quota reached; 
showing cached prices”. When both are exhausted, flight facets are UNAVAILABLE  and 
other modes still combine. Development uses separate low caps (IGNAV_DEV_CAP ) and 
recorded fixtures, so tests never spend quota.
29 / 116
5.5 Provenance model
class Provenance(StrEnum): 
    LIVE = 'LIVE'; CACHED = 'CACHED'; STATIC = 'STATIC'; ESTIMATED = 
'ESTIMATED' 
    SIMULATED = 'SIMULATED'; HANDOFF = 'HANDOFF'; UNAVAILABLE = 'UNAVAILABLE' 
class ProvenanceTag(BaseModel): 
    label: Provenance 
    source: str                 # provider id or dataset id 
    fetched_at: datetime | None 
    expires_at: datetime | None 
    note: str | None            # 'timetable snapshot, verify on IRCTC' 
class ProvenanceSet(BaseModel):  # one tag per facet 
    schedule: ProvenanceTag 
    price: ProvenanceTag 
    availability: ProvenanceTag 
    booking: ProvenanceTag
Storage: ProvenanceSet  is stored inside each leg snapshot (journey_options.legs 
JSON and journey_legs.provenance ). bookings.confirmation_source  (SUPPLIER , 
SANDBOX , SIMULATED , USER_REPORTED ) records who asserted a confirmation.
Propagation: an itinerary’s summary label is the weakest facet across its legs, ordered 
LIVE > CACHED > STATIC > ESTIMATED ; any SIMULATED  facet makes 
contains_simulated=true , which overrides the summary. Labels are copied, never 
recomputed, at every hop: LegOption  → journey_options.legs  → 
journey_legs.provenance  → bookings.confirmation_source  → itinerary rows → 
recovery options → notifications → .ics  (“[DEMO]” prefix). Re-quote rule by booking 
mode: SUPPLIER / SANDBOX  legs with a price older than 30 minutes need REQUOTE_LEG 
(and a price-increase approval above 5%) before booking; HANDOFF  legs never re-quote 
(the supplier site shows the real price); SIMULATED  bookings of cached real offers record 
“booked at cached price fetched <date>” and do not re-quote, so demos never drain 
quotas.
Display rules (frontend lib/provenance.ts  + ProvenanceBadge ):
Label Badge text Visual weight Extra rule
LIVE Live · <time> Quiet Time since fetch shown
30 / 116
Label Badge text Visual weight Extra rule
CACHED Cached · <age> Quiet Amber after 24 h, “prices 
may have changed” after 
72 h
STATIC Timetable snapshot 
(<year>) / Map data
Quiet Tooltip: verify with 
operator; OSM attribution
ESTIMATED Estimate Medium Prices shown as ranges, 
never single numbers
SIMULATED Simulation Strong, distinct colour 
+ hatch pattern + text 
(never colour alone)
Always visible: route 
cards, leg rows, booking 
cards, confirmations 
(“Demo booking, no ticket 
issued”), itinerary, 
recovery options, 
notifications, .ics
HANDOFF Book on <site> Medium Opens external site in a 
new tab
UNAVAILABLE Not available Quiet Explains why (quota, no 
source, not provided by 
source)
The badge legend lives on /about#data-sources  together with attributions for 
OpenStreetMap and the Datameet railways dataset.
6. Booking orchestrator and Saga architecture
Each journey leg is booked independently, but every supplier interaction runs as a 
persisted Saga step with an idempotency key, so a crash, timeout or duplicate click can 
never create a second booking or lose track of one. Recovery is eventual consistency with 
compensation and explicit user approval, not distributed ACID.
6.1 Concepts
Journey: the selected itinerary, frozen as normalized journey_legs  plus 
leg_dependencies . is_demo  is copied from the session at creation and never 
changes. A return journey links to its outbound through parent_journey_id .
31 / 116
Leg: one transport segment or one hotel stay. Has offer_provider_id  (offer source), 
a booking_mode  (SUPPLIER , SANDBOX , SIMULATED , HANDOFF , NONE ) and a current 
booking state.
Booking: one attempt to book a leg (bookings  row) with its executor in 
executor_provider_id (null for handoff) . A leg may have several attempts; 
journey_legs.active_booking_id  points to the current one. Retrying the same 
offer = new attempt on the same leg; a different offer = a replacement leg (§6.7).
Dependency: upstream_leg → downstream_leg  with min_buffer_min  and the hub, 
or arrival_leg → hotel  with check-in date.
Saga execution: a durable plan of steps (saga_executions , saga_steps ). Kinds: 
BOOK  (book one or all remaining legs), RECOVERY  (execute a chosen recovery option), 
CANCEL  (user-requested cancellation). At most one active Saga per journey 
(statuses RUNNING , PAUSED , RECOVERY_NEEDED ), enforced by a partial unique index.
Event log: booking_events , append-only, written in the same transaction as every 
state change.
Supplier-side ledger (Demo): sim_ledger , owned only by the simulated adapters; 
MargDarshak never writes it and learns its contents only through get_status() .
6.2 Leg booking state machine
stateDiagram-v2 
  [*] --> NOT_STARTED 
  NOT_STARTED --> AWAITING_INFO: travellers missing 
  AWAITING_INFO --> NOT_STARTED: info complete 
  NOT_STARTED --> PROCESSING: user clicks Book (consent event) 
  NOT_STARTED --> AWAITING_APPROVAL: re-quote shows price increase over 5% 
  AWAITING_APPROVAL --> PROCESSING: user approves new price 
  AWAITING_APPROVAL --> NOT_STARTED: user rejects or approval expires 
  NOT_STARTED --> HANDOFF_REQUIRED: mode HANDOFF 
  HANDOFF_REQUIRED --> AWAITING_EXTERNAL_CONFIRMATION: user opened supplier 
site 
  PROCESSING --> CONFIRMED: supplier or simulator confirms 
  PROCESSING --> FAILED: definitive rejection 
  PROCESSING --> AWAITING_EXTERNAL_CONFIRMATION: timeout, 5xx or unknown 
result, reconciliation inconclusive 
  AWAITING_EXTERNAL_CONFIRMATION --> CONFIRMED: status check or user-reported 
reference 
  AWAITING_EXTERNAL_CONFIRMATION --> FAILED: status check says not booked 
  FAILED --> NOT_STARTED: retry same offer as a new attempt 
32 / 116
  CONFIRMED --> DISRUPTED: supplier or demo disruption event 
  CONFIRMED --> CANCELLATION_PENDING_APPROVAL: user or recovery requests 
cancel 
  DISRUPTED --> CANCELLATION_PENDING_APPROVAL: recovery option chosen 
  CANCELLATION_PENDING_APPROVAL --> CANCELLING: approval granted 
  CANCELLATION_PENDING_APPROVAL --> CONFIRMED: approval rejected or expired 
(was CONFIRMED) 
  CANCELLATION_PENDING_APPROVAL --> DISRUPTED: approval rejected or expired 
(was DISRUPTED) 
  CANCELLING --> CANCELLED: cancel confirmed 
  CANCELLING --> CANCEL_FAILED: retries exhausted 
  CANCEL_FAILED --> CANCELLING: manual retry 
  FAILED --> REPLACED: recovery books a different offer 
  DISRUPTED --> REPLACED: recovery books a different offer 
  CANCELLED --> REPLACED: recovery books a different offer 
  CANCELLED --> [*] 
  REPLACED --> [*]
Normal booking needs no approval row: the click is the consent and is recorded as a 
BOOK_REQUESTED  event with the session and the price shown. Approvals are reserved for 
price increases, cancelling confirmed bookings and recovery plans. REPLACED  marks a leg 
whose role was taken over by a replacement leg (§6.7); a stored prior_status  on the 
approval decides whether a rejected cancellation returns to CONFIRMED  or DISRUPTED .
domain/state_machine.py  holds this as a transition table {(from_state, event): 
to_state} ; any other transition raises IllegalTransition . Every transition writes 
booking_events(from_status, to_status, actor, payload)  in the same transaction 
and bumps the row’s version  (optimistic locking: UPDATE ... WHERE id = :id AND 
version = :v ).
CONFIRMED  always carries confirmation_source . The UI shows “Confirmed by supplier”, 
“Sandbox booking”, “Demo booking, no ticket issued” or “You reported this booking” 
accordingly.
Journey status is derived, never set directly: PLANNED  (no bookings), 
BOOKING_IN_PROGRESS , PARTIALLY_BOOKED , FULLY_BOOKED , AT_RISK  (any leg 
DISRUPTED / FAILED  with confirmed dependants), RECOVERING  (open recovery case), 
CANCELLED , COMPLETED  (after last arrival).
33 / 116
6.3 Saga step lifecycle
Step status Meaning Next
PENDING Persisted, not yet claimed Runner claims with FOR UPDATE SKIP 
LOCKED , sets lease_until = now + 
60 s  → RUNNING
WAITING_APPROVAL Needs an approvals  row in APPROVED 
with matching payload_hash
PENDING  after approval; SKIPPED  
after rejection or expiry
RUNNING Adapter call in flight SUCCEEDED , FAILED , UNKNOWN
UNKNOWN Timeout or ambiguous response RECONCILING
RECONCILING Calls 
adapter.get_status(idempotency_key) 
with backoff 2 s, 5 s, 15 s
SUCCEEDED , FAILED , or 
NEEDS_ATTENTION  (leg → 
AWAITING_EXTERNAL_CONFIRMATION )
SUCCEEDED  / FAILED 
/ SKIPPED  / 
NEEDS_ATTENTION
Terminal Saga advances or pauses
Actions: BOOK_LEG , CANCEL_BOOKING  (compensation), RECONCILE_STATUS , REQUOTE_LEG . 
Compensation is not a separate table: it is a saga_steps  row with 
is_compensation=true  and compensates_step_id .
6.4 Idempotency and duplicates
API level: every POST/PUT/PATCH carries an Idempotency-Key  header generated by 
the frontend per user action. The idempotent()  dependency stores (session_id, 
key) → endpoint, request hash, status code, response body  in 
api_idempotency  before returning. A repeat with the same key and same body 
returns the stored response; the same key with a different body returns 422. Rows 
expire after 24 hours.
Step level: saga_steps.idempotency_key = sha256(journey_id, leg_id, action, 
attempt_no) , unique in the database, and passed to the supplier. The simulator stores 
it as the primary key of sim_ledger , so a repeated book with the same key returns 
the original result. Duffel is used only if Day-0 verification confirms idempotent order 
creation; otherwise get_status  by our reference.
Leg level: starting a booking moves the leg from NOT_STARTED  to PROCESSING  with an 
optimistic-lock update (WHERE status = 'NOT_STARTED' AND version = :v ), so two 
tabs with different keys cannot both start a booking; the loser gets 409 
34 / 116
LEG_NOT_BOOKABLE .
Journey level: the partial unique index on saga_executions(journey_id)  for active 
statuses means a second concurrent Saga insert fails; the API returns 409 
SAGA_ACTIVE .
Supplier duplicates: a second confirmation with the same supplier_ref  for a leg is 
recorded as DUPLICATE_CONFIRMATION_IGNORED ; a confirmation with a different ref 
for an already-confirmed leg is flagged NEEDS_ATTENTION  (never silently accepted).
6.5 Retry policy
Error Book step Cancel step Status 
step
Timeout Never blindly retried → 
UNKNOWN  → reconcile
UNKNOWN  → reconcile, 
then retry up to 3
Retry 3 (2 
s, 5 s, 15 s)
5xx after the request 
was sent
Treated like a timeout: 
UNKNOWN  → reconcile
Reconcile, then retry 
up to 3
Retry 3
429, or connection error 
before the request was 
sent
Retry 2 with the same 
key (5 s, 20 s)
Retry 3 Retry 3
Definitive rejection 
(sold out, invalid)
FAILED , no retry CANCEL_FAILED  if non-
cancellable
n/a
Price changed REQUOTE_LEG  + price-
increase approval
n/a n/a
Backoff uses jitter, and the next attempt time is persisted in 
saga_steps.next_attempt_at , so retries survive restarts.
6.6 Approvals
approvals  rows hold the exact action set: leg IDs, booking IDs, amounts, estimated fees 
and refund amounts, the prior leg statuses, plus payload_hash = sha256(canonical 
JSON) . The UI shows that summary; the decision endpoint must echo the hash. Approvals 
expire 30 minutes after creation; expiry is evaluated from expires_at  whenever the 
35 / 116
approval or its journey is read (no timer), so it works across Render sleeps. The Saga 
coordinator re-reads the approval and recomputes the hash right before executing each 
CANCEL_BOOKING  step, so a stale or edited plan cannot run.
Required for: cancelling any CONFIRMED  or DISRUPTED  booking, accepting a price 
increase above 5%, and executing any recovery option that changes a confirmed leg. Not 
required for an ordinary first booking (§6.2).
6.7 Partial success and handoff legs
Book-all runs legs in order of scarcity: flights first, then hotel, then trains (handoff), 
then buses, unless the user books legs individually.
If a step fails, the Saga stops with status RECOVERY_NEEDED . Confirmed legs stay 
confirmed. The coordinator opens a recovery case; nothing is compensated 
automatically.
Saga exclusivity: opening a recovery case first supersedes the journey’s active Saga 
in one transaction: its PENDING  and WAITING_APPROVAL  steps become SKIPPED , a 
RUNNING  step is allowed to finish (or is reconciled if its lease expired), and the Saga is 
marked SUPERSEDED . The recovery Saga is created only after that. A second 
disruption while a case is open is attached to the same case, which regenerates its 
options.
Leg replacement (one transaction): mark the old leg is_active=false  and status 
REPLACED ; insert the new leg with the same seq  and the offer snapshot stored in the 
recovery option; copy every leg_dependencies  row of the old leg to the new leg 
(both directions) with buffers recomputed; write a LEG_REPLACED  event. The partial 
unique index on active (journey_id, seq)  guarantees one active leg per position.
Handoff legs participate in the same model: the Saga step becomes 
NEEDS_ATTENTION  with a handoff link; when the user reports a reference, the leg 
becomes CONFIRMED  with confirmation_source=USER_REPORTED . Cancelling a 
handoff leg is an instruction plus a user-reported outcome: its compensation step 
goes to NEEDS_ATTENTION  with the supplier’s cancellation link and waits for the user 
to report the result.
6.8 Restart and cold-start recovery
In-process tasks are treated as disposable accelerators; Postgres is the only source of 
progress. booking/runner.py  follows these rules:
36 / 116
1. Persist before execute: every Saga and step is committed before the runner touches 
it; an adapter call happens only for a step claimed with FOR UPDATE SKIP LOCKED  and 
a lease (lease_until = now + 60 s ).
2. Kick-driven, not polling: the runner runs when kicked (after any booking, approval, 
recovery or demo API call, and once at startup) and keeps looping only while some 
step has next_attempt_at ≤ now + 30 s . When nothing is due it stops and issues no 
database queries, so Neon can scale to zero. PAUSED , RECOVERY_NEEDED  and 
NEEDS_ATTENTION  never keep it alive.
3. Startup recovery: on startup, recover()  moves RUNNING  steps with expired leases 
to RECONCILING  (never re-executes a book call), marks running  search runs as 
failed  (“interrupted, retry”), and kicks the runner once.
4. Lazy due-processing: process_due(journey)  runs at the start of every journey, 
recovery and approval read. It (a) expires approvals past expires_at , (b) fires 
scheduled demo faults whose time has passed, (c) kicks the runner if any step is due, 
and (d) re-derives journey status. No timer is ever relied on.
5. Sleep, restart, deploy: if the instance sleeps or redeploys mid-Saga, nothing is lost; 
the next request that wakes it triggers startup recovery, and the journey page shows 
“resuming” until steps settle.
6. Single worker: uvicorn runs with --workers 1 ; SKIP LOCKED  still makes accidental 
concurrency safe.
7. Task references: in-process tasks are kept in a module-level set so they are not 
garbage-collected; losing them on restart is harmless by rules 1–4.
8. LangGraph recovery threads resume from Postgres checkpoints; their decisions are 
also in recovery_cases  and approvals , so the API can rebuild state even without 
the checkpoint.
6.9 Worked example: Dehradun → Delhi (bus) → Bangalore (flight) + Bangalore 
hotel
Setup in Demo Mode: leg 1 bus sim_bus  Dehradun 07:00 → Delhi ISBT 13:00; leg 2 flight 
(real cached offer, booked through sim_supplier ) Delhi 18:30 → Bangalore 21:20; leg 3 
hotel (real OSM property, sim_rooms  offer) check-in that night. Dependencies: leg1 → 
leg2 (bus → flight requires arrival at the airport by 16:30 plus ~60 min transfer and 60 min 
road margin, so the bus must reach ISBT by 14:30), leg2 → leg3 (late check-in).
Scenario A: bus booking fails after flight and hotel are confirmed. User booked leg 2 and 
leg 3 first; scenario bus-sold-out  arms a REJECT  fault on sim_bus  for leg 1.
37 / 116
sequenceDiagram 
  participant U as User 
  participant API as FastAPI 
  participant O as Orchestrator 
  participant R as Saga runner 
  participant S as sim_bus 
  participant RA as Recovery Advisor 
  participant DB as Postgres 
  U->>API: POST /journeys/J/legs/L1/book (Idempotency-Key k1) 
  API->>O: book_leg(J, L1) 
  O->>DB: insert saga + step BOOK_LEG(L1), leg L1 PROCESSING, event 
  API-->>U: 202 booking B1 PROCESSING 
  R->>DB: claim step (lease) 
  R->>S: book(idempotency_key) 
  S-->>R: rejected SOLD_OUT 
  R->>DB: step FAILED, L1 FAILED, saga RECOVERY_NEEDED, J AT_RISK, events, 
notification 
  R->>RA: start recovery case C1 
  RA->>DB: load legs, bookings, dependencies 
  RA->>RA: find_alternatives(Dehradun to Delhi airport, arrive by 14:30) 
  RA->>RA: assess_impacts: fees from stored fare rules 
  RA->>DB: case C1 OPTIONS_READY (3 options) 
  U->>API: GET /recovery/C1 
  API-->>U: options + explanation 
  U->>API: POST /recovery/C1/choose opt_rebook_leg_1 (09:30 sleeper bus) 
  API->>O: execute_recovery(C1, option) 
  O->>DB: new leg L1b replaces L1, step BOOK_LEG(L1b) 
  R->>S: book(L1b) 
  S-->>R: confirmed SIM-REF-77 
  R->>DB: L1b CONFIRMED (SIMULATED), J FULLY_BOOKED, C1 RESOLVED
Options produced by assess_impacts  in this case: (1) another simulated bus leaving 
09:30 arriving 13:45, margin 45 min, TIGHT ; (2) a train from the static timetable via 
Haridwar arriving earlier, SAFE , fare estimated, booking by IRCTC handoff; (3) keep 
nothing: cancel flight and hotel (requires approval; shows fees). No confirmed booking 
changes in options 1–2, so no approval is needed.
Scenario B: confirmed bus is cancelled by the operator on the morning of travel. 
Scenario bus-cancelled-after-confirmation  lets the presenter press “Disrupt leg 1 
now”.
38 / 116
1. POST /demo/journeys/{id}/legs/{L1}/disrupt  (or a scheduled 
DISRUPT_AFTER_CONFIRM  fault fired by process_due  on the next read) emits a 
supplier event; L1 CONFIRMED → DISRUPTED ; refund estimate recorded from L1’s fare 
rules; L2 and L3 become at risk; journey AT_RISK ; notification created; any active 
book Saga is superseded.
2. Recovery Advisor searches Dehradun → Delhi airport arriving by 16:30 minus buffers. 
Suppose none is feasible after 09:00.
3. Options: (a) take the next-day flight: cancel L2 (fee from fare rules) and book a new 
flight, shift hotel by one night (cancel L3, book new stay); (b) cancel everything; (c) 
keep flight and attempt a flexible road estimate leg (flagged RISKY , not 
recommended).
4. User picks (a). The orchestrator re-validates it (new flight still in cache and feasible). 
Approval A1 lists: cancel booking B2 (flight, estimated fee ₹3,000, refund ₹2,400), 
cancel B3 (hotel, free cancellation), book new flight and new stay. User approves with 
the hash.
5. Saga RECOVERY  steps: CANCEL_BOOKING(B2)  (compensation) → CANCEL_BOOKING(B3) 
→ BOOK_LEG(L2b)  → BOOK_LEG(L3b)  → BOOK_LEG(L1b next day) ; L2, L3 and L1 end 
as REPLACED  with replacement legs linked.
6. Failure injection: CANCEL_FAIL  makes the first cancel of B2 fail twice, then succeed; 
the UI shows retry attempts. If retries are exhausted, B2 becomes CANCEL_FAILED , 
the Saga pauses with NEEDS_ATTENTION , and the new flight is not booked until the 
user decides (avoids paying twice).
7. Every transition is visible in the journey’s event timeline, which is the audit trail for the 
demo.
7. Database architecture
The schema has 30 application tables in five groups (reference data, sessions and search, 
journeys and booking, operations including the simulated supplier ledger, RAG) plus 
LangGraph’s own checkpoint tables. Status columns are text  with CHECK  constraints 
instead of Postgres enums, so adding a state is a one-line migration.
39 / 116
7.1 Table inventory
Group Table Purpose Key relationships
Reference locations Cities, rail stations, 
airports, bus points
city_id  → 
locations
Reference transfer_times Intra-city transfer 
minutes between 
two locations
both FKs → 
locations
Reference providers Mirror of code-
declared adapters 
and capabilities for 
UI/admin
referenced by legs, 
bookings, ledger
Reference trains , train_stops Datameet static 
timetable (with 
snapshot year)
stops → trains, → 
locations
Reference hotels OSM properties for 
supported cities
city_id  → 
locations
Session/search app_sessions Anonymous sessions, 
demo flag, 
preferences
owner of searches and 
journeys
Session/search search_sessions One planning 
conversation; holds 
current 
requirements; may 
be a return plan
→ app_sessions , 
optional → journeys 
(outbound)
Session/search chat_messages Scrubbed 
conversation for the 
UI
→ search_sessions
Session/search search_runs One execution of the 
route engine with 
progress and 
heartbeat
→ search_sessions
Session/search journey_options Ranked itineraries 
(leg snapshots as 
JSON)
→ search_runs
40 / 116
Group Table Purpose Key relationships
Booking journeys Selected itinerary; 
return journeys link 
to outbound
→ app_sessions , 
journey_options , 
self
Booking journey_travellers Passenger details 
(minimal, demo-
grade)
→ journeys
Booking journey_legs Normalized legs with 
offer provider, 
booking mode and 
state
→ journeys , 
providers , self 
(replaced_by )
Booking leg_dependencies Connection and 
check-in constraints 
between legs
→ journey_legs  × 2
Booking bookings Booking attempts 
per leg with executor
→ journey_legs , 
providers
Booking booking_events Append-only audit 
log
→ journeys  (+ leg, 
booking, saga)
Booking saga_executions , 
saga_steps
Durable Saga plans 
and steps (incl. 
compensation); one 
active Saga per 
journey
→ journeys ; steps → 
legs, bookings, 
approvals
Booking approvals User consent for 
sensitive actions
→ journeys , 
saga_executions
Booking recovery_cases Disruption/failure 
context and 
deterministic options
→ journeys , 
saga_executions
Operations api_idempotency Stored responses for 
idempotent API calls
→ app_sessions
Operations sim_ledger Supplier-side record 
of the simulated 
suppliers (Demo 
only)
→ providers
41 / 116
Group Table Purpose Key relationships
Operations provider_cache Cached provider and 
LLM responses
none
Operations usage_counters Rate limits, quotas, 
LLM budgets
none
Operations notifications In-app notifications → app_sessions , 
journeys
Operations demo_scenarios , 
demo_faults
Scripted demo 
scenarios and armed 
(optionally 
scheduled) faults
faults → journeys
RAG policy_documents , 
policy_chunks
Policy corpus and 
embeddings
chunks → documents
No separate tables for users, preferences, travel requirements or compensation actions: 
users are deferred (app_sessions.user_id  reserved), preferences live in 
app_sessions.preferences , requirements live in search_sessions.requirements 
(validated by Pydantic), and compensation actions are saga_steps  rows.
7.2 DDL (first migration)
CREATE EXTENSION IF NOT EXISTS pg_trgm; 
CREATE EXTENSION IF NOT EXISTS vector; 
-- Reference data ------------------------------------------------------- 
CREATE TABLE locations ( 
  id text PRIMARY KEY,                       -- city:dehradun, stn:DDN, 
apt:DEL, busp:dehradun-isbt 
  kind text NOT NULL CHECK (kind IN 
('city','rail_station','airport','bus_point')), 
  name text NOT NULL, 
  alt_names text[] NOT NULL DEFAULT '{}', 
  code text,                                 -- IATA or station code 
  city_id text REFERENCES locations(id), 
  state text, country text NOT NULL DEFAULT 'IN', 
  lat double precision, lon double precision, 
  popularity int NOT NULL DEFAULT 0, 
  hub_rank int, 
42 / 116
  has_airport boolean NOT NULL DEFAULT false, 
  has_major_station boolean NOT NULL DEFAULT false, 
  source text NOT NULL,                      -- ourairports | datameet | seed 
  search_text text NOT NULL                  -- lower(name || alt_names || 
code), maintained by loaders 
); 
CREATE INDEX locations_search_trgm ON locations USING gin (search_text 
gin_trgm_ops); 
CREATE INDEX locations_code ON locations (code); 
CREATE INDEX locations_city ON locations (city_id); 
CREATE TABLE transfer_times ( 
  from_location_id text REFERENCES locations(id), 
  to_location_id text REFERENCES locations(id), 
  minutes int NOT NULL CHECK (minutes > 0), 
  distance_km numeric(7,1), 
  provenance text NOT NULL CHECK (provenance IN ('STATIC','ESTIMATED')), 
  PRIMARY KEY (from_location_id, to_location_id) 
); 
CREATE TABLE providers ( 
  id text PRIMARY KEY, 
  mode text NOT NULL CHECK (mode IN ('FLIGHT','TRAIN','BUS','HOTEL','ANY')), 
  display_name text NOT NULL, 
  capabilities text[] NOT NULL, 
  is_simulated boolean NOT NULL, 
  enabled boolean NOT NULL DEFAULT true, 
  attribution text, 
  updated_at timestamptz NOT NULL DEFAULT now() 
); 
CREATE TABLE trains ( 
  number text PRIMARY KEY, 
  name text NOT NULL, 
  train_type text, 
  classes text[] NOT NULL DEFAULT '{}', 
  running_days smallint,                     -- bitmask Mon=1..Sun=64 at 
origin, NULL = unknown 
  dataset_version text NOT NULL, 
  timetable_year smallint                    -- shown in every train badge 
); 
CREATE TABLE train_stops ( 
  train_number text REFERENCES trains(number) ON DELETE CASCADE, 
43 / 116
  seq int NOT NULL, 
  station_id text NOT NULL REFERENCES locations(id), 
  arrival_time time, departure_time time, 
  day_offset smallint NOT NULL DEFAULT 0,    -- days after departure from 
origin 
  distance_km int, 
  PRIMARY KEY (train_number, seq) 
); 
CREATE INDEX train_stops_station ON train_stops (station_id, train_number, 
seq); 
CREATE TABLE hotels ( 
  id text PRIMARY KEY,                       -- osm:node/123 
  city_id text NOT NULL REFERENCES locations(id), 
  kind text NOT NULL CHECK (kind IN 
('hotel','hostel','guest_house','motel')), 
  name text NOT NULL, 
  lat double precision NOT NULL, lon double precision NOT NULL, 
  address text, website text, stars smallint, 
  tags jsonb NOT NULL DEFAULT '{}', 
  osm_version int, fetched_at timestamptz NOT NULL 
); 
CREATE INDEX hotels_city_kind ON hotels (city_id, kind); 
-- Sessions and search -------------------------------------------------- 
CREATE TABLE app_sessions ( 
  id uuid PRIMARY KEY, 
  token_hash bytea NOT NULL UNIQUE, 
  user_id uuid,                              -- reserved for optional 
accounts 
  demo_mode boolean NOT NULL DEFAULT true, 
  mode_changed_at timestamptz, 
  preferences jsonb NOT NULL DEFAULT '{}', 
  ip_hash bytea, 
  created_at timestamptz NOT NULL DEFAULT now(), 
  last_seen_at timestamptz NOT NULL DEFAULT now() 
); 
CREATE TABLE search_sessions ( 
  id uuid PRIMARY KEY,                       -- also LangGraph thread_id 
  session_id uuid NOT NULL REFERENCES app_sessions(id) ON DELETE CASCADE, 
  is_demo boolean NOT NULL,                  -- copied from session at 
creation, immutable 
44 / 116
  trip_direction text NOT NULL DEFAULT 'outbound' CHECK (trip_direction IN 
('outbound','return')), 
  outbound_journey_id uuid,                  -- set for return plans (FK 
added below) 
  status text NOT NULL CHECK (status IN 
('collecting','ready','searching','results','failed')), 
  requirements jsonb NOT NULL DEFAULT '{}', 
  requirements_version int NOT NULL DEFAULT 0, 
  created_at timestamptz NOT NULL DEFAULT now(), 
  updated_at timestamptz NOT NULL DEFAULT now() 
); 
CREATE INDEX search_sessions_owner ON search_sessions (session_id, created_at 
DESC); 
CREATE TABLE chat_messages ( 
  id bigserial PRIMARY KEY, 
  search_session_id uuid NOT NULL REFERENCES search_sessions(id) ON DELETE 
CASCADE, 
  role text NOT NULL CHECK (role IN ('user','assistant','system')), 
  content text NOT NULL,                     -- PII-scrubbed 
  meta jsonb NOT NULL DEFAULT '{}', 
  created_at timestamptz NOT NULL DEFAULT now() 
); 
CREATE INDEX chat_messages_session ON chat_messages (search_session_id, id); 
CREATE TABLE search_runs ( 
  id uuid PRIMARY KEY, 
  search_session_id uuid NOT NULL REFERENCES search_sessions(id) ON DELETE 
CASCADE, 
  requirements_version int NOT NULL, 
  requirements_snapshot jsonb NOT NULL, 
  status text NOT NULL CHECK (status IN 
('queued','running','completed','failed','stale')), 
  progress jsonb NOT NULL DEFAULT '[]', 
  stats jsonb NOT NULL DEFAULT '{}', 
  error text, 
  heartbeat_at timestamptz,                  -- run with heartbeat older than 
60 s = interrupted 
  started_at timestamptz, finished_at timestamptz 
); 
CREATE INDEX search_runs_session ON search_runs (search_session_id, 
started_at DESC); 
45 / 116
CREATE TABLE journey_options ( 
  id uuid PRIMARY KEY, 
  search_run_id uuid NOT NULL REFERENCES search_runs(id) ON DELETE CASCADE, 
  rank int NOT NULL, 
  label text CHECK (label IN 
('recommended','cheapest','fastest','comfort','alternative')), 
  signature text NOT NULL, 
  score numeric(8,4) NOT NULL, 
  cost_min_minor bigint NOT NULL, cost_max_minor bigint NOT NULL, 
  duration_min int NOT NULL, transfers int NOT NULL, 
  depart_at timestamptz, arrive_at timestamptz, 
  risk_level text NOT NULL CHECK (risk_level IN ('SAFE','TIGHT','RISKY')), 
  provenance_summary text NOT NULL, 
  contains_simulated boolean NOT NULL, 
  legs jsonb NOT NULL, 
  reasons jsonb NOT NULL, 
  derived_from_option_id uuid REFERENCES journey_options(id),   -- leg swaps 
  created_at timestamptz NOT NULL DEFAULT now() 
); 
CREATE UNIQUE INDEX journey_options_rank ON journey_options (search_run_id, 
rank) WHERE derived_from_option_id IS NULL; 
-- Journeys and booking ------------------------------------------------- 
CREATE TABLE journeys ( 
  id uuid PRIMARY KEY, 
  session_id uuid NOT NULL REFERENCES app_sessions(id) ON DELETE CASCADE, 
  source_option_id uuid REFERENCES journey_options(id) ON DELETE SET NULL, 
  parent_journey_id uuid REFERENCES journeys(id) ON DELETE SET NULL,   -- 
return trip -> outbound 
  is_demo boolean NOT NULL,                  -- immutable 
  title text NOT NULL, 
  origin_id text NOT NULL REFERENCES locations(id), 
  destination_id text NOT NULL REFERENCES locations(id), 
  start_at timestamptz, end_at timestamptz, 
  passengers int NOT NULL CHECK (passengers BETWEEN 1 AND 9), 
  status text NOT NULL,                      -- derived, cached for listing 
  version int NOT NULL DEFAULT 0, 
  created_at timestamptz NOT NULL DEFAULT now(), 
  updated_at timestamptz NOT NULL DEFAULT now() 
); 
CREATE INDEX journeys_owner ON journeys (session_id, created_at DESC); 
ALTER TABLE search_sessions ADD CONSTRAINT search_sessions_outbound_fk 
  FOREIGN KEY (outbound_journey_id) REFERENCES journeys(id) ON DELETE SET 
46 / 116
NULL; 
CREATE TABLE journey_travellers ( 
  id uuid PRIMARY KEY, 
  journey_id uuid NOT NULL REFERENCES journeys(id) ON DELETE CASCADE, 
  idx smallint NOT NULL, 
  full_name text NOT NULL, 
  age smallint CHECK (age BETWEEN 0 AND 120), 
  traveller_type text NOT NULL CHECK (traveller_type IN 
('adult','child','infant')), 
  UNIQUE (journey_id, idx) 
); 
CREATE TABLE journey_legs ( 
  id uuid PRIMARY KEY, 
  journey_id uuid NOT NULL REFERENCES journeys(id) ON DELETE CASCADE, 
  is_demo boolean NOT NULL,                  -- copied from journey for the 
check below 
  seq int NOT NULL, 
  kind text NOT NULL CHECK (kind IN ('transport','stay')), 
  mode text NOT NULL CHECK (mode IN ('FLIGHT','TRAIN','BUS','HOTEL','CAB')), 
  offer_provider_id text NOT NULL REFERENCES providers(id), 
  offer_snapshot jsonb NOT NULL, 
  from_location_id text REFERENCES locations(id), 
  to_location_id text REFERENCES locations(id), 
  depart_at timestamptz, arrive_at timestamptz,   -- check-in / check-out for 
stays 
  price_min_minor bigint, price_max_minor bigint, 
  provenance jsonb NOT NULL, 
  booking_mode text NOT NULL CHECK (booking_mode IN 
('SUPPLIER','SANDBOX','SIMULATED','HANDOFF','NONE')), 
  handoff_url text, 
  status text NOT NULL CHECK (status IN 
('NOT_STARTED','AWAITING_INFO','AWAITING_APPROVAL','PROCESSING', 
    
'HANDOFF_REQUIRED','AWAITING_EXTERNAL_CONFIRMATION','CONFIRMED','FAILED','DIS
RUPTED', 
    
'CANCELLATION_PENDING_APPROVAL','CANCELLING','CANCELLED','CANCEL_FAILED','REP
LACED')), 
  active_booking_id uuid, 
  is_active boolean NOT NULL DEFAULT true, 
  replaced_by_leg_id uuid REFERENCES journey_legs(id), 
47 / 116
  version int NOT NULL DEFAULT 0, 
  created_at timestamptz NOT NULL DEFAULT now(), 
  CONSTRAINT simulated_only_in_demo CHECK (booking_mode <> 'SIMULATED' OR 
is_demo) 
); 
CREATE UNIQUE INDEX journey_legs_active_seq ON journey_legs (journey_id, seq) 
WHERE is_active; 
CREATE TABLE leg_dependencies ( 
  upstream_leg_id uuid REFERENCES journey_legs(id) ON DELETE CASCADE, 
  downstream_leg_id uuid REFERENCES journey_legs(id) ON DELETE CASCADE, 
  kind text NOT NULL CHECK (kind IN ('connection','check_in')), 
  hub_location_id text REFERENCES locations(id), 
  min_buffer_min int NOT NULL, 
  PRIMARY KEY (upstream_leg_id, downstream_leg_id) 
); 
CREATE TABLE bookings ( 
  id uuid PRIMARY KEY, 
  leg_id uuid NOT NULL REFERENCES journey_legs(id) ON DELETE CASCADE, 
  attempt_no int NOT NULL, 
  executor_provider_id text REFERENCES providers(id),   -- null for handoff 
  idempotency_key text NOT NULL UNIQUE, 
  status text NOT NULL CHECK (status IN 
('PROCESSING','UNKNOWN','AWAITING_EXTERNAL_CONFIRMATION','CONFIRMED','FAILED'
, 
    'CANCELLING','CANCELLED','CANCEL_FAILED','SUPERSEDED')), 
  confirmation_source text CHECK (confirmation_source IN 
('SUPPLIER','SANDBOX','SIMULATED','USER_REPORTED')), 
  supplier_ref text, 
  amount_minor bigint, 
  price_basis jsonb NOT NULL DEFAULT '{}',   -- {provenance, fetched_at} of 
the price booked 
  fare_rules jsonb NOT NULL DEFAULT '{}', 
  last_error jsonb, 
  requested_at timestamptz NOT NULL DEFAULT now(), 
  confirmed_at timestamptz, cancelled_at timestamptz, 
  version int NOT NULL DEFAULT 0, 
  UNIQUE (leg_id, attempt_no), 
  CONSTRAINT confirmed_has_source CHECK (status <> 'CONFIRMED' OR 
confirmation_source IS NOT NULL) 
); 
CREATE UNIQUE INDEX bookings_supplier_ref ON bookings (leg_id, supplier_ref) 
48 / 116
WHERE supplier_ref IS NOT NULL; 
ALTER TABLE journey_legs ADD CONSTRAINT legs_active_booking_fk FOREIGN KEY 
(active_booking_id) REFERENCES bookings(id); 
CREATE TABLE saga_executions ( 
  id uuid PRIMARY KEY, 
  journey_id uuid NOT NULL REFERENCES journeys(id) ON DELETE CASCADE, 
  kind text NOT NULL CHECK (kind IN ('BOOK','RECOVERY','CANCEL')), 
  status text NOT NULL CHECK (status IN 
('RUNNING','PAUSED','RECOVERY_NEEDED','COMPLETED','COMPENSATED','FAILED','SUP
ERSEDED')), 
  trigger jsonb NOT NULL DEFAULT '{}', 
  version int NOT NULL DEFAULT 0, 
  created_at timestamptz NOT NULL DEFAULT now(), 
  updated_at timestamptz NOT NULL DEFAULT now() 
); 
CREATE UNIQUE INDEX one_active_saga_per_journey ON saga_executions 
(journey_id) 
  WHERE status IN ('RUNNING','PAUSED','RECOVERY_NEEDED'); 
CREATE TABLE approvals ( 
  id uuid PRIMARY KEY, 
  journey_id uuid NOT NULL REFERENCES journeys(id) ON DELETE CASCADE, 
  saga_id uuid REFERENCES saga_executions(id), 
  kind text NOT NULL CHECK (kind IN 
('CANCEL_CONFIRMED','PRICE_INCREASE','RECOVERY_PLAN')), 
  summary jsonb NOT NULL,                    -- exact actions, amounts, fees, 
prior leg statuses 
  payload_hash text NOT NULL, 
  status text NOT NULL CHECK (status IN 
('PENDING','APPROVED','REJECTED','EXPIRED','VOIDED')), 
  expires_at timestamptz NOT NULL,           -- evaluated lazily by 
process_due 
  decided_at timestamptz, 
  created_at timestamptz NOT NULL DEFAULT now() 
); 
CREATE INDEX approvals_pending ON approvals (journey_id) WHERE status = 
'PENDING'; 
CREATE TABLE saga_steps ( 
  id uuid PRIMARY KEY, 
  saga_id uuid NOT NULL REFERENCES saga_executions(id) ON DELETE CASCADE, 
  seq int NOT NULL, 
49 / 116
  action text NOT NULL CHECK (action IN 
('BOOK_LEG','CANCEL_BOOKING','RECONCILE_STATUS','REQUOTE_LEG')), 
  leg_id uuid REFERENCES journey_legs(id), 
  booking_id uuid REFERENCES bookings(id), 
  is_compensation boolean NOT NULL DEFAULT false, 
  compensates_step_id uuid REFERENCES saga_steps(id), 
  approval_id uuid REFERENCES approvals(id), 
  idempotency_key text NOT NULL UNIQUE, 
  status text NOT NULL CHECK (status IN 
('PENDING','WAITING_APPROVAL','RUNNING','UNKNOWN','RECONCILING','SUCCEEDED','
FAILED','SKIPPED','NEEDS_ATTENTION')), 
  attempts int NOT NULL DEFAULT 0, 
  max_attempts int NOT NULL DEFAULT 3, 
  next_attempt_at timestamptz NOT NULL DEFAULT now(), 
  lease_until timestamptz, 
  result jsonb, error jsonb, 
  created_at timestamptz NOT NULL DEFAULT now(), 
  updated_at timestamptz NOT NULL DEFAULT now(), 
  UNIQUE (saga_id, seq) 
); 
CREATE INDEX saga_steps_due ON saga_steps (next_attempt_at) WHERE status IN 
('PENDING','RECONCILING','UNKNOWN','RUNNING'); 
CREATE TABLE booking_events ( 
  id bigserial PRIMARY KEY, 
  journey_id uuid NOT NULL REFERENCES journeys(id) ON DELETE CASCADE, 
  leg_id uuid, booking_id uuid, saga_id uuid, saga_step_id uuid, 
  type text NOT NULL,                        -- BOOK_REQUESTED, 
LEG_STATUS_CHANGED, LEG_REPLACED, DISRUPTION, ... 
  from_status text, to_status text, 
  actor text NOT NULL CHECK (actor IN 
('user','system','supplier','simulator','demo_injector')), 
  payload jsonb NOT NULL DEFAULT '{}', 
  created_at timestamptz NOT NULL DEFAULT now() 
); 
CREATE INDEX booking_events_journey ON booking_events (journey_id, id); 
CREATE TABLE recovery_cases ( 
  id uuid PRIMARY KEY,                       -- also LangGraph thread_id 
  journey_id uuid NOT NULL REFERENCES journeys(id) ON DELETE CASCADE, 
  saga_id uuid REFERENCES saga_executions(id), 
  trigger_event_id bigint REFERENCES booking_events(id), 
  status text NOT NULL CHECK (status IN 
50 / 116
('OPEN','OPTIONS_READY','AWAITING_APPROVAL','EXECUTING','RESOLVED','ABANDONED
')), 
  options jsonb NOT NULL DEFAULT '[]',       -- options with full offer 
snapshots 
  options_generated_at timestamptz, 
  recommendation_text text, 
  chosen_option_id text, 
  approval_id uuid REFERENCES approvals(id), 
  created_at timestamptz NOT NULL DEFAULT now(), 
  updated_at timestamptz NOT NULL DEFAULT now() 
); 
CREATE UNIQUE INDEX one_open_case_per_journey ON recovery_cases (journey_id) 
WHERE status NOT IN ('RESOLVED','ABANDONED'); 
-- Operations ----------------------------------------------------------- 
CREATE TABLE api_idempotency ( 
  session_id uuid NOT NULL REFERENCES app_sessions(id) ON DELETE CASCADE, 
  key text NOT NULL, 
  endpoint text NOT NULL, 
  request_hash text NOT NULL, 
  status_code int,                           -- null while the first request 
is in flight 
  response_body jsonb, 
  created_at timestamptz NOT NULL DEFAULT now(), 
  PRIMARY KEY (session_id, key) 
); 
CREATE TABLE sim_ledger (                    -- supplier side of the 
simulators; Demo only 
  idempotency_key text PRIMARY KEY, 
  provider_id text NOT NULL REFERENCES providers(id), 
  operation text NOT NULL CHECK (operation IN ('book','cancel')), 
  client_reference text NOT NULL,            -- our leg id, as a customer 
reference 
  status text NOT NULL CHECK (status IN 
('CONFIRMED','REJECTED','CANCELLED','CANCEL_REJECTED')), 
  supplier_ref text,                         -- SIM-XXXX 
  payload jsonb NOT NULL DEFAULT '{}', 
  created_at timestamptz NOT NULL DEFAULT now() 
); 
CREATE INDEX sim_ledger_client ON sim_ledger (client_reference); 
CREATE TABLE provider_cache ( 
51 / 116
  cache_key text PRIMARY KEY, 
  provider_id text NOT NULL, 
  query jsonb NOT NULL, 
  response jsonb NOT NULL, 
  fetched_at timestamptz NOT NULL, 
  expires_at timestamptz NOT NULL 
); 
CREATE INDEX provider_cache_expiry ON provider_cache (expires_at); 
CREATE TABLE usage_counters ( 
  scope text NOT NULL,                       -- rl:ip:search, 
rl:session:chat, quota:ignav, llm:groq 
  key text NOT NULL, 
  window_start timestamptz NOT NULL,         -- epoch for lifetime quotas 
  count int NOT NULL DEFAULT 0, 
  PRIMARY KEY (scope, key, window_start) 
); 
CREATE TABLE notifications ( 
  id bigserial PRIMARY KEY, 
  session_id uuid NOT NULL REFERENCES app_sessions(id) ON DELETE CASCADE, 
  journey_id uuid REFERENCES journeys(id) ON DELETE CASCADE, 
  kind text NOT NULL, severity text NOT NULL CHECK (severity IN 
('info','warning','critical')), 
  title text NOT NULL, body text NOT NULL, 
  is_demo boolean NOT NULL,                  -- drives the Simulation label 
in the bell 
  read_at timestamptz, 
  created_at timestamptz NOT NULL DEFAULT now() 
); 
CREATE INDEX notifications_unread ON notifications (session_id, created_at 
DESC) WHERE read_at IS NULL; 
CREATE TABLE demo_scenarios ( 
  id text PRIMARY KEY,                       -- bus-sold-out, bus-cancelled-
after-confirmation, ... 
  title text NOT NULL, description text NOT NULL, 
  setup jsonb NOT NULL,                      -- corridor, warmed-date rule, 
legs to pre-book 
  faults jsonb NOT NULL, 
  sort_order int NOT NULL DEFAULT 0 
); 
52 / 116
CREATE TABLE demo_faults ( 
  id uuid PRIMARY KEY, 
  journey_id uuid NOT NULL REFERENCES journeys(id) ON DELETE CASCADE, 
  target jsonb NOT NULL,                     -- {leg_seq, operation: 
book|cancel|status} 
  fault_type text NOT NULL CHECK (fault_type IN 
('REJECT','TIMEOUT_THEN_CONFIRM','TIMEOUT_THEN_FAIL','DUPLICATE_CONFIRM','CAN
CEL_FAIL','PRICE_CHANGED','DISRUPT_AFTER_CONFIRM')), 
  params jsonb NOT NULL DEFAULT '{}', 
  remaining_uses int NOT NULL DEFAULT 1, 
  due_at timestamptz,                        -- scheduled faults, fired 
lazily by process_due 
  fired_at timestamptz, 
  created_at timestamptz NOT NULL DEFAULT now() 
); 
CREATE INDEX demo_faults_due ON demo_faults (journey_id, due_at) WHERE 
fired_at IS NULL; 
-- RAG ------------------------------------------------------------------ 
CREATE TABLE policy_documents ( 
  id uuid PRIMARY KEY, 
  slug text NOT NULL UNIQUE, 
  title text NOT NULL, publisher text NOT NULL, 
  doc_type text NOT NULL,                    -- rail_refund, baggage, 
hotel_policy, bus_policy, faq 
  content_kind text NOT NULL CHECK (content_kind IN 
('summary','verbatim_public')), 
  source_url text NOT NULL, 
  version_label text NOT NULL, 
  fetched_at date NOT NULL, 
  content_hash text NOT NULL, 
  is_active boolean NOT NULL DEFAULT true 
); 
CREATE TABLE policy_chunks ( 
  id uuid PRIMARY KEY, 
  document_id uuid NOT NULL REFERENCES policy_documents(id) ON DELETE 
CASCADE, 
  chunk_index int NOT NULL, 
  heading_path text NOT NULL, 
  content text NOT NULL, 
  embedding vector(768),                     -- nullable: full-text retrieval 
still works 
  tsv tsvector GENERATED ALWAYS AS (to_tsvector('english', heading_path || ' 
53 / 116
' || content)) STORED, 
  UNIQUE (document_id, chunk_index) 
); 
CREATE INDEX policy_chunks_embedding ON policy_chunks USING hnsw (embedding 
vector_cosine_ops); 
CREATE INDEX policy_chunks_tsv ON policy_chunks USING gin (tsv);
7.3 Relationship diagram
erDiagram 
  app_sessions ||--o{ search_sessions : owns 
  app_sessions ||--o{ journeys : owns 
  app_sessions ||--o{ notifications : receives 
  app_sessions ||--o{ api_idempotency : stores 
  search_sessions ||--o{ chat_messages : has 
  search_sessions ||--o{ search_runs : runs 
  search_runs ||--o{ journey_options : produces 
  journey_options ||--o| journeys : selected_as 
  journeys ||--o{ journeys : return_of 
  journeys ||--o{ search_sessions : return_planned_by 
  journeys ||--o{ journey_travellers : has 
  journeys ||--o{ journey_legs : has 
  journey_legs ||--o{ leg_dependencies : constrains 
  journey_legs ||--o{ bookings : attempts 
  journeys ||--o{ booking_events : logs 
  journeys ||--o{ saga_executions : runs 
  saga_executions ||--o{ saga_steps : has 
  journeys ||--o{ approvals : requires 
  journeys ||--o{ recovery_cases : opens 
  journeys ||--o{ demo_faults : armed_with 
  providers ||--o{ journey_legs : offers 
  providers ||--o{ bookings : executes 
  providers ||--o{ sim_ledger : records 
  locations ||--o{ locations : contains 
  locations ||--o{ train_stops : at 
  trains ||--o{ train_stops : stops 
  locations ||--o{ hotels : in_city 
  policy_documents ||--o{ policy_chunks : chunked_into
54 / 116
7.4 Source of truth, persistence, caching, retention
Source of truth: booking reality on our side = bookings  + booking_events ; leg state 
= journey_legs.status  (always changed together with an event); Saga progress = 
saga_steps ; consent = approvals ; the simulated suppliers’ side = sim_ledger . 
LangGraph checkpoints are a convenience for resuming conversations, never the 
authority for booking decisions. In-memory state (circuit breakers, task sets) is 
disposable.
Persist: sessions, requirements, chat (scrubbed), search runs and options (needed 
for selection and swap), journeys and everything below them, events, notifications, 
approvals, idempotency records, demo faults, policy corpus.
Cache only: provider responses and LLM responses in provider_cache  (§5.4).
Retention (services/retention.py , run lazily by the first request after midnight IST 
and by scripts/purge_old_data.py ): sessions inactive 14 days are deleted with 
cascade; journey_travellers  7 days after the journey ends; chat_messages  7 days; 
search_runs  and journey_options  without a journey 3 days; api_idempotency  24 
hours; sim_ledger  14 days; LangGraph checkpoint threads older than 7 days or 
whose search session or recovery case no longer exists; expired provider_cache 
rows; usage_counters  windows older than 2 days (except lifetime quota rows). 
Neon’s 1 GB free storage is ample; table sizes are measured on Day 1 and recorded in 
DECISIONS.md .
7.5 Migrations
Alembic with hand-reviewed autogenerate, async engine. Migration 0001 is the DDL 
above; reference data is loaded by scripts, not migrations. LangGraph checkpoint tables 
are created by PostgresSaver.setup()  and listed in alembic/env.py  include_object 
to be ignored. Migrations run from the developer machine or a manual GitHub Action 
against Neon’s direct connection string before deploying the backend; the backend’s 
/readyz  reports migration_mismatch  if the database revision differs from the code’s 
head. For risky migrations, create a Neon branch first and run against it.
8. Frontend architecture (Next.js on Vercel)
The frontend is a Next.js App Router app in TypeScript where every product screen is a 
client component backed by TanStack Query; the backend’s OpenAPI schema generates 
the API types, so the UI cannot drift from the contract. Visual design is deliberately left to 
55 / 116
docs/DESIGN.md , which is written from the user’s design skills and references before 
Phase 6.
8.1 Libraries and why
Library Use Reason
Next.js (App Router) + 
TypeScript
Routing, layouts, build Native Vercel target
Tailwind CSS with 
project tokens
Styling Tokens in styles/tokens.css 
keep a custom visual identity; no 
prebuilt themed kit
React Aria Components Combobox, date picker, 
dialog, tabs, menus
Accessible keyboard behaviour 
without a default look
TanStack Query v5 Server state, polling, cache Polling Saga state and search 
progress cleanly
Zustand Small client state Session token, demo flag, UI 
preferences
react-hook-form + zod Forms Search form, traveller form, 
approvals
openapi-typescript + 
openapi-fetch
Typed API client Generated from /openapi.json
Motion (framer-motion) Micro-interactions, Rahii 
transitions
Respects reduced-motion, tree-
shakeable
date-fns + date-fns-tz IST formatting Small, explicit time zones
Icon set chosen in 
DESIGN.md
Icons One consistent set; no emoji as 
icons
8.2 Routes
Route Screen Main data Rahii state
/ Landing + search: structured form 
with chat toggle, recent journeys
session, recent 
journeys
idle , listening
56 / 116
Route Screen Main data Rahii state
/plan/[searchId] Planning workspace: 
conversation/requirements panel + 
results
search session, run 
progress, options
thinking  → found  / 
confused
/plan/[searchId]/option/[optionId] Route detail: leg timeline, per-leg 
alternatives with filters, hotels, last-
mile
option, alternatives, 
hotels
explaining
/journeys My journeys journeys list none
/journeys/[journeyId]/book Booking workspace: leg cards, 
travellers, approvals, event timeline
journey, events working , 
celebrating , 
concerned
/journeys/[journeyId] Itinerary and journey dashboard: 
timeline, references, alerts, .ics
journey, itinerary, 
notifications
idle  / concerned
/journeys/[journeyId]/recovery/[caseId] Recovery board: what happened, 
options, impacts, approval
recovery case concerned  → 
relieved
/demo Demo control centre: scenarios, 
fault injection, reset
scenarios, demo 
journeys
presenting
/about How it works, data sources, 
provenance legend, attributions
static idle
Global: DemoBanner  (persistent and always visible in Demo Mode, with the mode switch; 
cannot be dismissed), ModeSwitchDialog  (explains that existing journeys keep their 
mode and that Live Mode shows only real, cached, estimated and handoff data), 
WakeGate  (backend cold-start screen), NotificationBell  (demo notifications carry the 
Simulation label), PolicyAssistant  drawer (RAG Q&A) available from any page. Journeys 
list and journey pages show a per-journey Demo/Live tag independent of the current 
session mode.
8.3 Component hierarchy
app/layout.tsx 
└─ Providers (QueryClient, session bootstrap) 
   └─ AppShell 
      ├─ TopBar (logo, NotificationBell, DemoSwitch, PolicyAssistant trigger) 
      ├─ DemoBanner 
      ├─ WakeGate → page content 
      └─ PolicyAssistantDrawer 
/  → SearchHero 
      ├─ SearchForm (LocationCombobox ×2, DateField, TravellersField, 
BudgetField, PreferenceChips, ModeToggles) 
      ├─ ChatEntry (switches to conversational mode) 
57 / 116
      └─ RecentJourneys 
/plan/[id] → PlanningWorkspace 
      ├─ ConversationPanel (ChatThread, ChatComposer, RequirementSummary, 
ClarificationPrompt) 
      └─ ResultsPanel 
         ├─ SearchProgress (per-source rows with provenance) 
         ├─ ResultsToolbar (sort profile, mode filters, show-simulated toggle 
in Demo) 
         ├─ RouteCardList → RouteCard (LegChain, Totals, RiskChip, 
ProvenanceBadge, ReasonLine) 
         └─ EmptyResults / ResultsError 
/option/[id] → RouteDetail 
      ├─ LegTimeline (TransferGap with buffer + margin) 
      ├─ LegAlternatives → FlightOptionsTable | TrainOptionsTable 
(ClassFareGrid) | BusOptionsList (BusFilters from facets) 
      ├─ HotelSection (HotelList → HotelCard, RoomOffers or HandoffButton) 
      ├─ LastMileSuggestion 
      └─ SelectJourneyBar 
/journeys/[id]/book → BookingWorkspace 
      ├─ JourneyHeader (status, provenance summary) 
      ├─ TravellerForm 
      ├─ LegBookingCard ×n (BookingStateBadge, BookButton, HandoffPanel, 
ConfirmationRef) 
      ├─ ApprovalDialog 
      └─ EventTimeline 
/journeys/[id] → ItineraryView (ItineraryTimeline, AlertList, 
ExportIcsButton) 
/recovery/[id] → RecoveryBoard (DisruptionSummary, RecoveryOptionCard ×n, 
ImpactTable, ApprovalDialog) 
/demo → DemoControlCentre (ScenarioCard ×n, FaultInjector, DisruptNowButton, 
ResetDemo) 
Shared: ProvenanceBadge, Money, Duration, DateTimeIST, StatusBadge, 
EmptyState, ErrorState, Skeletons, Toasts, Rahii
8.4 State, data fetching and API client
Server state: TanStack Query only. Query keys: ['locations', q] , ['search', 
searchId] , ['run', runId] , ['option', optionId] , ['alternatives', 
optionId, seq, filters] , ['hotels', cityId, dates] , ['journey', 
journeyId] , ['events', journeyId] , ['recovery', caseId] , 
['notifications'] .
58 / 116
Polling: search run every 1.5 s until completed / failed  (a failed  run with 
“interrupted” shows a one-click retry); journey + events every 3 s while any leg or 
Saga is non-terminal, otherwise 30 s; notifications every 15 s; polling pauses when the 
tab is hidden. Every journey read also triggers server-side process_due , so polling is 
what advances lazy events while a user watches.
Client state (Zustand, persisted to localStorage): sessionToken , demoMode  (server 
value wins), lastSearchId , UI preferences. Wrapped in try/catch for private 
browsing.
URL state: sort profile and filters as search params so results are shareable and back-
button safe.
API client ( lib/api/client.ts ): openapi-fetch  instance with base URL 
NEXT_PUBLIC_API_BASE_URL , middleware adding X-Session-Token  and an 
Idempotency-Key  per user action (generated when the action starts and reused on 
retries of that action), mapping 401 to session re-creation, 409 
SAGA_ACTIVE / LEG_NOT_BOOKABLE  to an inline “already in progress” state, 429 to a 
friendly rate-limit message with retry time, and network errors/502/503 to the 
WakeGate. Hooks live in lib/api/hooks/  (one file per resource).
Types: pnpm gen:api  reads frontend/openapi.json , which 
backend/scripts/export_openapi.py  writes from the app without running a server; 
CI fails if the generated types are stale.
Forms: zod schemas mirror backend constraints (dates not in the past, passengers 1–
9, budget > 0, return date after departure). Submit buttons disable while pending.
Errors: route-level error.tsx , component-level ErrorState  with retry, toasts only 
for transient issues. Every error message says what happened and what the user can 
do, and shows the request ID.
8.5 Rahii integration
Rahii is a single <Rahii state=… message=… />  component rendered in a fixed slot per 
screen, never more than one instance at a time. State comes from useRahiiState() , 
which maps real application state to expressions:
Rahii state Triggered by Behaviour
waking WakeGate waiting for backend Sleepy loop, “waking up the server” 
copy
59 / 116
Rahii state Triggered by Behaviour
idle Home, itinerary with no alerts Blink and subtle float every few 
seconds
listening User typing in chat or form focus Leans in
thinking Extraction or search running Looking around; shows which 
source is being checked
confused Clarification needed Tilted head + the question
found Results ready with a recommended 
option
Brief happy bounce once
explaining Route detail, reason text Points at the highlighted leg
working Saga step running Focused loop
celebrating Leg confirmed (label-aware: “demo 
booking” copy for simulated)
One-shot celebration, then idle
concerned TIGHT /RISKY  connection, 
disruption, failure
Worried face, colour shift defined in 
DESIGN.md
relieved Recovery resolved One-shot
resting LLM unavailable Calm, points to the form
Decided implementation: original SVG artwork drawn per the DESIGN.md proposal tab, 
animated with Motion transforms only (no per-frame JS loops). Four core poses ship first 
(idle , thinking , celebrating , concerned ); the other states reuse them with 
expression and colour variants until extra poses are added in Phase 9. Lazy-loaded after 
first paint, animations stop when off-screen or the tab is hidden, prefers-reduced-
motion  swaps to static poses, total Rahii assets under 60 KB gzipped. celebrating  for a 
simulated booking uses demo-specific copy (“Demo booking done, no ticket issued”).
8.6 Design workflow (mandatory before Phase 6)
1. The DESIGN.md proposal tab of this document is the starting point. The user 
approves or edits it before Phase 6.
2. At Phase 6 start, Claude Code lists installed skills, reads every UI/UX, frontend-design, 
accessibility and design-system skill, and reconciles the proposal with them; conflicts 
are listed in docs/DECISIONS.md  and resolved with the user.
60 / 116
3. The approved text is committed as docs/DESIGN.md ; tokens go to 
styles/tokens.css . Only then are styled components built.
4. Phases 1–5 ship functional screens with neutral, token-based styling (the DESIGN.md 
token names, placeholder values) so logic is testable before visual design and 
restyling is a token swap plus layout work.
8.7 Responsive, accessibility and slow devices
Breakpoints: mobile-first; planning workspace stacks conversation above results 
under 1024 px; booking cards become a vertical list; tables become stacked rows 
under 640 px.
Accessibility: all interactive elements keyboard reachable with visible focus; 
combobox follows ARIA patterns (React Aria); status changes announced through an 
aria-live  region; provenance never conveyed by colour alone.
Performance: route-level code splitting; no heavy chart libraries; skeletons sized to 
final content; images only for hotel placeholders (none from third parties without 
licence).
9. Backend architecture (FastAPI on Render)
The backend is one Python 3.12 package with five layers (API → services → domain 
engines → repositories → adapters), managed with uv , using SQLAlchemy 2.0 async on 
psycopg 3 and Pydantic v2. Dependencies point inward only: routers import services, 
services import engines and repositories, nothing imports routers.
9.1 Layers
Layer Package Holds Must not
API app/api/routes/* Routers, 
dependencies 
(get_session , 
rate_limit , 
get_db ), status 
codes
Contain SQL or 
business rules
61 / 116
Layer Package Holds Must not
Schemas app/schemas/* Pydantic 
request/response 
models (the public 
contract)
Import ORM 
models
Services app/services/* , 
app/booking/orchestrator.py
Use cases and 
transactions
Call httpx 
directly
Domain 
engines
app/route_engine/* , 
app/booking/saga.py , 
app/domain/*
Pure logic: 
dataclasses, state 
machine, scoring
Touch the 
database 
(route engine 
is pure; Saga 
uses 
repositories 
passed in)
Repositories app/repositories/* Query functions 
over ORM models
Contain 
decisions
Adapters app/providers/* , 
app/agents/llm/*
External I/O Rank, combine 
or change 
booking state
9.2 Cross-cutting concerns
Configuration: app/config.py  with pydantic-settings ; every variable listed in §12; 
startup fails fast on missing required secrets.
Database: app/db.py  creates one async engine (postgresql+psycopg , pool size 5, 
overflow 2, pool_pre_ping , pool_recycle=300 , prepare_threshold=None ) and a 
get_db  dependency yielding an AsyncSession  per request. Background tasks open 
their own short sessions per unit of work. The LangGraph checkpointer uses a 
separate psycopg_pool.AsyncConnectionPool  (max 2, autocommit).
Errors: app/errors.py  defines AppError(code, http_status, message, details) 
subclasses (NotFound , Conflict , SagaActive , LegNotBookable , QuoteStale , 
RateLimited , IllegalTransition , ApprovalRequired , ApprovalInvalid , 
ProviderUnavailable , QuotaExhausted , DemoIsolationError , 
62 / 116
IdempotencyConflict ). One exception handler returns {"error": {"code", 
"message", "details", "request_id"}} . Unhandled exceptions return 500 with the 
request ID only.
Logging: structlog  JSON to stdout; middleware adds request_id , 
session_id_hash , route, latency. A redaction processor drops keys named like 
full_name , phone , email , token , api_key . Render captures stdout.
Background work (Render-safe): two kinds of in-process tasks, both resumable from 
Postgres. (1) The Saga runner (§6.8): kick-driven, stops when nothing is due. (2) 
Search runs: the search_runs  row is committed first; the task updates progress 
and heartbeat_at  every 2 s; a run whose heartbeat is older than 60 s is shown as 
failed  (“interrupted, retry”) on the next read. At most 3 concurrent searches; a 
fourth is rejected with 429 “search queue busy, retry in a few seconds” rather than 
queued in memory. Task references are held in a module-level set. No Celery or Redis.
Lazy due-processing: services/due.py::process_due(journey_id)  is called by 
every journey, recovery and approval read (§6.8 rule 4).
Security dependencies: require_session  (hash lookup, updates last_seen_at  at 
most once a minute), rate_limit(scope, limit, window)  using usage_counters 
upserts (not applied to GET polling of a user’s own resources, which uses an in-
memory per-IP token bucket instead), idempotent()  for POST/PUT/PATCH using 
api_idempotency , demo_only()  for /demo/* .
Process model: uvicorn app.main:app --workers 1 ; the MCP server is a separate 
entrypoint and is never imported by app.main .
9.3 API endpoints (/api/v1 )
Auth column: S = X-Session-Token  required and resource must belong to the session; – = 
public (still IP rate-limited).
Method Endpoint Purpose Auth
GET /healthz Liveness, no DB –
GET /readyz DB reachable, migration head 
matches, quota and LLM 
budget states
–
POST /sessions Create anonymous session → 
token, demo_mode=true
–
63 / 116
Method Endpoint Purpose Auth
GET / 
PATCH
/sessions/me Read session; switch 
demo_mode  (affects only new 
searches/journeys), 
preferences
S
GET /locations/search?q=&kinds=&limit= Autocomplete –
GET /locations/{id} Location detail with member 
stations/airports
–
POST /planner/sessions Create search session (mode 
copied from session)
S
GET /planner/sessions/{id} Requirements, messages, 
latest run
S
POST /planner/sessions/{id}/messages Chat turn through the 
Planner graph
S
PUT /planner/sessions/{id}/requirements Structured form path (no 
LLM)
S
POST /planner/sessions/{id}/search Start a route search → 202 + 
run ID (429 if 3 searches 
already running)
S
GET /searches/{run_id} Run status (interrupted runs 
reported as failed), progress, 
ranked options
S
GET /options/{option_id} Full option with legs and 
transfers
S
GET /options/{option_id}/legs/{seq}/alternative
s?filters=
Alternatives for one leg + 
facets (§4.13)
S
POST /options/{option_id}/swap-leg Replace a leg, re-evaluate 
whole itinerary → new option 
or violations
S
POST /options/{option_id}/legs/{seq}/handoff-
link
Resolve a supplier link on 
demand (Ignav links cost 
quota)
S
GET /hotels/search?
city_id=&check_in=&check_out=&kind=
Properties + room offers 
(Demo) or handoff (Live)
S
POST /journeys Create journey from option (+ 
hotel)
S
64 / 116
Method Endpoint Purpose Auth
GET /journeys List my journeys (each with 
its own Demo/Live tag)
S
GET /journeys/{id} Journey, legs, bookings, 
dependencies, derived 
status, allowed actions (runs 
process_due )
S
PUT /journeys/{id}/travellers Save traveller details S
POST /journeys/{id}/legs/{leg_id}/book Book one leg (also retries a 
FAILED  leg as a new attempt) 
→ 202 + booking
S
POST /journeys/{id}/book-all Saga over remaining legs → 
202 + saga
S
POST /journeys/{id}/legs/{leg_id}/handoff/opene
d
Record that the user went to 
the supplier
S
POST /journeys/{id}/legs/{leg_id}/handoff/confir
m
User-reported reference 
(booking or cancellation 
outcome)
S
POST /journeys/{id}/legs/{leg_id}/cancel Request cancellation → 
approval
S
POST /journeys/{id}/plan-return Create a return search 
session linked to this journey
S
GET /approvals/{id} Approval summary, hash, 
expiry (runs process_due )
S
POST /approvals/{id}/decision Approve or reject with 
payload_hash
S
GET /journeys/{id}/events?after= Event log since cursor S
GET /journeys/{id}/itinerary  (?format=ics ) Unified itinerary (includes 
linked return journey)
S
GET /recovery/{case_id} Options, impacts, explanation 
(runs process_due )
S
POST /recovery/{case_id}/choose Choose option → re-validation 
→ approval or execution
S
GET /notifications ; POST 
/notifications/{id}/read
In-app notifications S
POST /assist/policy RAG answer with citations S
65 / 116
Method Endpoint Purpose Auth
GET /demo/scenarios Scenario list S 
(demo)
POST /demo/scenarios/{id}/start Create a pre-planned demo 
journey on the nearest 
warmed date with faults 
armed
S 
(demo)
POST /demo/journeys/{id}/faults Arm a fault on a leg/operation, 
optionally with due_at
S 
(demo)
POST /demo/journeys/{id}/legs/{leg_id}/disrupt Inject a disruption now S 
(demo)
POST /demo/reset Delete the session’s demo 
journeys
S 
(demo)
All POST/PUT/PATCH endpoints require Idempotency-Key .
S (demo)  endpoints return 403 unless the session is in Demo Mode and the journey 
is_demo .
9.4 Main contracts
// PUT /planner/sessions/{id}/requirements 
{ 
  "origin_id": "city:dehradun", "destination_id": "city:bengaluru", 
  "depart_date": "2027-01-15", "depart_window": {"from": "06:00", "to": 
"23:59"}, 
  "passengers": {"adults": 1, "children": 0}, 
  "budget_max_minor": 800000, "arrive_by": "2027-01-16T22:00:00+05:30", 
  "arrive_by_point": "city_centre",                       // city_centre | 
station_or_airport 
  "max_duration_min": null, "comfort": "balanced",          // budget | 
balanced | comfort 
  "modes": ["FLIGHT", "TRAIN", "BUS"], "allow_overnight_layover": false, 
  "hotel": {"needed": true, "nights": 2, "kind": ["hotel", "hostel"]}, 
  "return_date": "2027-01-20", "notes": "", 
  "strictness": {"budget": "hard", "arrive_by": "hard", "modes": 
"preference"}  // hard | preference 
} 
// 200 → {"requirements": {...}, "requirements_version": 3, "missing_fields": 
[], "conflicts": [], "status": "ready"} 
66 / 116
// POST /planner/sessions/{id}/messages  {"text": "Dehradun se Bangalore agle 
Friday, 8k ke andar"} 
// 200 → 
{ 
  "assistant_message": {"id": 412, "content": "Got it. How many people are 
travelling?"}, 
  "requirements": {...}, "requirements_version": 2, 
  "missing_fields": ["passengers"], "status": "collecting", 
  "search_run_id": null, "llm": {"provider": "groq", "fallback_used": false} 
} 
// GET /searches/{run_id} 
{ 
  "status": "running", 
  "progress": [{"segment": "DEL→BLR flight", "provider": "ignav", "state": 
"done", "provenance": "CACHED", "fetched_at": "…", "count": 14}], 
  "options": [{ 
    "id": "0b6…", "rank": 1, "label": "recommended", 
    "cost": {"min_minor": 612000, "max_minor": 655000, "currency": "INR"}, 
    "duration_min": 845, "transfers": 1, "risk_level": "SAFE", 
    "depart_at": "…", "arrive_at": "…", "arrive_city_centre_at": "…", 
    "legs": [{"seq": 1, "mode": "BUS", "from": "city:dehradun", "to": 
"busp:delhi-isbt", "summary": "AC Sleeper (2+1)", 
              "is_simulated": true, 
              "provenance": {"schedule": {"label": "SIMULATED"}, "price": 
{"label": "SIMULATED"}, 
                             "availability": {"label": "SIMULATED"}, 
"booking": {"label": "SIMULATED"}}}], 
    "provenance_summary": "CACHED", "contains_simulated": true, 
    "reasons": [{"code": "SAFE_BUFFER", "params": {"minutes": 95}}, {"code": 
"CONTAINS_SIMULATED_LEG", "params": {}}] 
  }], 
  "explanation": "Bus to Delhi then the evening flight is the best balance…", 
  "stats": {"candidates": 212, "feasible": 38, "pruned": {"buffer": 120, 
"budget": 31, "deadline": 23}} 
} 
// GET /options/{id}/legs/1/alternatives?filters=ac:true;seat_types:sleeper 
{ 
  "leg_seq": 1, "mode": "BUS", 
  "groups": [ 
    {"kind": "real", "options": []}, 
    {"kind": "handoff", "options": [{"title": "Search Dehradun → Delhi on a 
67 / 116
bus aggregator", "url": "…"}]}, 
    {"kind": "simulated", "label": "Demo inventory, not real buses", 
     "options": [{"option_ref": "…", "attributes": {"operator_name": 
{"value": "Himgiri Travels (demo)", "provenance": "SIMULATED"}, 
                                                     "ac": {"value": true, 
"provenance": "SIMULATED"}}}]} 
  ], 
  "facets": [{"field": "ac", "values": [{"value": true, "count": 7}, 
{"value": false, "count": 3}]}] 
} 
// POST /journeys  {"option_id": "0b6…", "hotel": {"hotel_id": 
"osm:node/123", "room_offer_ref": "sim:…"}} 
// 201 → Journey (below) 
// GET /journeys/{id} 
{ 
  "id": "…", "is_demo": true, "status": "PARTIALLY_BOOKED", "version": 7, 
"parent_journey_id": null, 
  "legs": [{ 
    "id": "…", "seq": 2, "mode": "FLIGHT", "status": "CONFIRMED", 
"booking_mode": "SIMULATED", 
    "offer_provider_id": "ignav", "provenance": {...}, "handoff_url": null, 
    "active_booking": {"id": "…", "status": "CONFIRMED", 
"confirmation_source": "SIMULATED", "supplier_ref": "SIM-8KQ2", 
                       "price_basis": {"provenance": "CACHED", "fetched_at": 
"…"}}, 
    "actions": ["cancel"] 
  }], 
  "dependencies": [{"upstream": "…", "downstream": "…", "min_buffer_min": 
240, "margin_min": 95}], 
  "active_saga": {"id": "…", "kind": "BOOK", "status": "RUNNING"}, 
  "open_recovery_case_id": null, "pending_approval": null 
} 
// POST /journeys/{id}/legs/{leg_id}/book  (Idempotency-Key: 6f1…) 
// 202 → {"booking_id": "…", "saga_id": "…", "status": "PROCESSING"} 
// GET /recovery/{case_id} 
{ 
  "status": "OPTIONS_READY", "options_generated_at": "…", 
  "trigger": {"type": "BOOKING_FAILED", "leg_seq": 1, "reason": "SOLD_OUT"}, 
  "options": [{ 
68 / 116
    "id": "opt_rebook_leg_1", "title": "Take the 09:30 sleeper bus", 
    "changes": [{"action": "BOOK_LEG", "leg_seq": 1, "offer_snapshot": 
{...}}], 
    "cost_delta_minor": 12000, "fees_minor": 0, "arrival_change_min": 0, 
    "feasibility": {"risk_level": "TIGHT", "margin_min": 45}, 
"requires_approval": false, 
    "provenance_summary": "SIMULATED", "contains_simulated": true 
  }], 
  "recommended_option_id": "opt_rebook_leg_1", "explanation": "…" 
} 
// POST /approvals/{id}/decision  {"decision": "approve", "payload_hash": 
"9c1…"} 
// 200 → {"status": "APPROVED", "saga_id": "…"}
Error codes (body {"error": {"code", "message", "details", "request_id"}} ):
HTTP Code When
400 VALIDATION_ERROR Schema or constraint failure (field 
details listed)
401 SESSION_INVALID Missing or unknown token
403 DEMO_ONLY  / DEMO_ISOLATION Demo endpoint from a Live session; 
simulated action on a live journey
404 NOT_FOUND Missing or not owned (never reveals 
which)
409 SAGA_ACTIVE , LEG_NOT_BOOKABLE , 
ILLEGAL_TRANSITION , 
APPROVAL_INVALID , OPTION_STALE
Concurrency, state, hash mismatch or 
expiry, recovery option no longer valid
412 QUOTE_STALE SUPPLIER/SANDBOX price older than 
30 min
422 IDEMPOTENCY_CONFLICT Same key, different body
429 RATE_LIMITED , SEARCH_BUSY , 
QUOTA_EXHAUSTED
With Retry-After
503 NOT_READY DB unavailable or migration mismatch
69 / 116
The full contract is FastAPI’s generated OpenAPI schema; 
backend/scripts/export_openapi.py  writes it to frontend/openapi.json  (no running 
server needed) and the frontend regenerates types with pnpm gen:api . CI fails if the 
committed schema or generated types are stale.
10. Monorepo folder and file structure
One Git repository with backend/  (Python, uv) and frontend/  (Next.js, pnpm), plus 
docs/  and CI. Roughly 130 source files in total; each file below has one job, and the 
comment says what belongs in it.
margdarshak/ 
├─ CLAUDE.md                     # From the CLAUDE.md tab; read by Claude 
Code every session 
├─ README.md                     # What it is, live links, architecture 
summary, demo script link, local setup 
├─ .gitignore                    # includes .env*, backend/data/raw/, 
backend/data/policies_raw/ 
├─ .editorconfig 
├─ .github/workflows/ 
│  ├─ ci.yml                     # backend: ruff + pytest unit + integration 
(Neon CI branch); openapi/type staleness check; 
│  │                             #   frontend: lint + typecheck + build + 
key-leak grep 
│  ├─ e2e.yml                    # manual: Playwright critical journeys 
against deployed URLs 
│  └─ migrate.yml                # manual: alembic upgrade head against Neon 
(secret DATABASE_URL_DIRECT) 
├─ render.yaml                   # Render blueprint: build, start (--workers 
1), health check, env names 
├─ docs/ 
│  ├─ ARCHITECTURE.md            # Export of this blueprint (main tab) 
│  ├─ DESIGN.md                  # From the approved DESIGN.md proposal tab, 
reconciled with installed skills 
│  ├─ DECISIONS.md               # ADR log: Day-0 findings, open-decision 
answers, deviations 
│  ├─ CHANGELOG-ARCHITECTURE.md  # From the Change log tab 
│  ├─ DATA_SOURCES.md            # Every dataset/API, licence, attribution, 
provenance label, limits 
│  └─ DEMO_SCRIPT.md             # 5-minute interview walkthrough using demo 
scenarios 
70 / 116
│ 
├─ backend/ 
│  ├─ .python-version            # 3.12 
│  ├─ pyproject.toml             # deps: fastapi, uvicorn[standard], 
sqlalchemy[asyncio], psycopg[binary,pool], alembic, 
│  │                             #   pydantic-settings, httpx, structlog, 
langgraph, langgraph-checkpoint-postgres, 
│  │                             #   langchain-text-splitters, openai, 
pgvector, mcp, python-dateutil, pyyaml, tzdata; 
│  │                             #   dev: pytest, pytest-asyncio, respx (HTTP 
mocking), ruff 
│  ├─ uv.lock 
│  ├─ alembic.ini 
│  ├─ migrations/env.py          # async env; include_object ignores 
LangGraph checkpoint tables 
│  ├─ migrations/versions/0001_initial.py   # §7.2 DDL 
│  ├─ app/ 
│  │  ├─ main.py                 # create_app(): routers, middleware, CORS, 
CSP/security headers, handlers, 
│  │  │                         #   lifespan (pools, startup recovery, 
registry sync, runner kick) 
│  │  ├─ config.py               # Settings (env vars §12), feature flags, 
caps, budgets 
│  │  ├─ db.py                   # async engine, session factory, get_db, 
session_scope() for tasks 
│  │  ├─ logging.py              # structlog config + PII redaction processor 
│  │  ├─ errors.py               # AppError hierarchy + handlers + error 
codes (§9.4) 
│  │  ├─ clock.py                # injectable now() for tests 
│  │  ├─ security/ 
│  │  │  ├─ sessions.py          # token create/hash/verify, require_session 
│  │  │  ├─ rate_limit.py        # usage_counters limiter + in-memory polling 
bucket, client IP extraction 
│  │  │  ├─ idempotency.py       # idempotent() dependency over 
api_idempotency 
│  │  │  └─ pii.py               # scrub(text): emails, phones, 
Aadhaar/PAN/passport-like ids; keeps train/flight numbers and prices 
│  │  ├─ api/ 
│  │  │  ├─ deps.py              # shared dependencies (db, session, 
demo_only, idempotent) 
│  │  │  └─ routes/              # health, sessions, locations, planner, 
searches, options, hotels, journeys, 
│  │  │                         #   bookings, approvals, recovery, 
71 / 116
notifications, assist, demo (.py each) 
│  │  ├─ schemas/                # common (errors, provenance, money), 
locations, requirements, search, options 
│  │  │                         #   (incl. facets), hotels, journeys, 
bookings, approvals, recovery, assist, demo 
│  │  ├─ domain/ 
│  │  │  ├─ enums.py             # Mode, Provenance, BookingMode, LegStatus, 
BookingStatus, SagaStatus, StepStatus, RiskLevel 
│  │  │  ├─ models.py            # LegQuery, LegOption, Attr, BusAttributes, 
TrainAttributes, FlightAttributes, 
│  │  │  │                      #   Itinerary, PriceRange, ProvenanceSet, 
TripRequirements, RequirementsPatch 
│  │  │  ├─ state_machine.py     # leg transition table, apply_transition(), 
derive_journey_status() 
│  │  │  ├─ provenance.py        # weakest-label ordering, summary, 
confidence values 
│  │  │  └─ money.py             # paise arithmetic, ranges 
│  │  ├─ db_models/              # SQLAlchemy ORM: reference.py, search.py, 
journeys.py, booking.py, ops.py, rag.py 
│  │  ├─ repositories/           # locations.py, search.py, journeys.py, 
booking.py, saga.py, ops.py, rag.py 
│  │  ├─ services/ 
│  │  │  ├─ session_service.py   # create, switch mode (new work only) 
│  │  │  ├─ location_service.py  # search(q), resolve(name) → id or 
candidates 
│  │  │  ├─ requirements_service.py  # apply_patch, validate → 
missing_fields/conflicts, strictness 
│  │  │  ├─ search_service.py    # start_search (persist + task + heartbeat), 
interrupted detection, swap_leg, plan_return 
│  │  │  ├─ hotel_service.py 
│  │  │  ├─ journey_service.py   # create_from_option, itinerary(), ics 
export 
│  │  │  ├─ journey_monitor.py   # disruptions and at-risk dependants 
│  │  │  ├─ due.py               # process_due(journey): expiries, scheduled 
faults, runner kick, status 
│  │  │  ├─ demo_service.py      # scenario start (nearest warmed date), arm 
faults, disrupt, reset 
│  │  │  ├─ notification_service.py 
│  │  │  └─ retention.py         # purge jobs incl. LangGraph checkpoints 
│  │  ├─ route_engine/ 
│  │  │  ├─ engine.py            # search(requirements, registry) 
orchestration, budgets, progress callback 
│  │  │  ├─ geo.py               # haversine, road factor, egress estimate 
72 / 116
│  │  │  ├─ hubs.py              # select hubs/access hubs 
│  │  │  ├─ templates.py         # T0/T1/T2 + mode eligibility 
│  │  │  ├─ timetable.py         # running days, day offsets, D-1/D-2 
departures 
│  │  │  ├─ buffers.py           # buffer table + required_buffer() + 
margin/risk 
│  │  │  ├─ combine.py           # beam_join, pruning, flexible-leg 
resolution 
│  │  │  ├─ feasibility.py       # check(itinerary, requirements) → 
violations (hard vs preference) 
│  │  │  ├─ fares.py             # train class estimate, road fare estimate, 
cab estimate 
│  │  │  ├─ scoring.py           # metrics, normalization, weight profiles, 
comfort table, confidence 
│  │  │  ├─ ranking.py           # dedup, pareto, labels, diversity, post-
filters, reason codes 
│  │  │  ├─ facets.py            # facet computation for leg alternatives 
│  │  │  ├─ lastmile.py          # cab suggestions 
│  │  │  └─ anchored.py          # recovery search: fixed downstream deadline 
/ upstream arrival 
│  │  ├─ providers/ 
│  │  │  ├─ base.py              # ProviderAdapter, Capability, errors, 
SearchResult, BookRequest/Result 
│  │  │  ├─ registry.py          # registration, demo isolation, 
for_search/for_booking, DB mirror sync 
│  │  │  ├─ http.py              # shared httpx client, per-provider timeouts 
│  │  │  ├─ cache.py             # provider_cache get/set, age rules 
│  │  │  ├─ quota.py             # usage_counters checks for external 
providers 
│  │  │  ├─ flights/ignav.py  flights/serpapi.py  flights/duffel_sandbox.py 
(OPTIONAL) 
│  │  │  ├─ trains/datameet.py   # SQL over trains/train_stops via 
route_engine/timetable.py, IRCTC handoff URL 
│  │  │  ├─ buses/road_estimate.py  buses/handoff.py 
│  │  │  ├─ hotels/osm.py        # local table queries 
│  │  │  └─ simulated/ 
│  │  │     ├─ ledger.py         # sim_ledger access in its own transaction 
(supplier side) 
│  │  │     ├─ bus_inventory.py  # deterministic generator, BusAttributes, 
operators per §16 
│  │  │     ├─ hotel_rooms.py    # room offers on real OSM properties 
│  │  │     ├─ supplier.py       # SimulatedSupplier: book/status/cancel via 
ledger 
73 / 116
│  │  │     └─ faults.py         # FaultInjector reading demo_faults 
│  │  ├─ booking/ 
│  │  │  ├─ orchestrator.py      # public booking API: book_leg, book_all, 
cancel, handoff, execute_recovery 
│  │  │  ├─ saga.py              # coordinator: plan, advance, pause, 
supersede, open recovery 
│  │  │  ├─ runner.py            # kick-driven loop, claiming, leases, 
startup recovery 
│  │  │  ├─ steps.py             # executors per action (BOOK_LEG, 
CANCEL_BOOKING, RECONCILE_STATUS, REQUOTE_LEG) 
│  │  │  ├─ approvals.py         # create, hash, verify, lazy expiry, void 
│  │  │  ├─ dependencies.py      # dependency graph, downstream impact, 
feasibility recheck 
│  │  │  ├─ replacement.py       # leg replacement transaction (dependencies 
re-pointed) 
│  │  │  └─ recovery.py          # deterministic options, impacts, re-
validation 
│  │  ├─ agents/ 
│  │  │  ├─ llm/router.py        # task chains, privacy flags, budgets, 
circuit breaker, JSON validation, caching 
│  │  │  ├─ llm/providers.py     # provider configs (base_url, model, flags, 
data policy) 
│  │  │  ├─ prompts/             # extract_requirements.md, clarify.md, 
explain.md, recovery.md, policy.md, intent.md 
│  │  │  ├─ state.py             # PlannerState, RecoveryState 
│  │  │  ├─ planner_graph.py     # graph build + nodes 
│  │  │  ├─ recovery_graph.py    # graph build + nodes (calls 
booking/recovery.py) 
│  │  │  ├─ fallbacks.py         # regex requirement parser (English + 
Hinglish dates), templates 
│  │  │  └─ checkpointer.py      # AsyncPostgresSaver setup 
│  │  ├─ rag/ 
│  │  │  ├─ chunking.py  embeddings.py (Cloudflare, 768)  retriever.py  
answer.py 
│  │  │  └─ guard.py             # strips instruction-like lines, validates 
citations 
│  │  └─ mcp_server/ 
│  │     └─ server.py            # FastMCP stdio server, read-only tools; 
separate entrypoint 
│  ├─ scripts/ 
│  │  ├─ load_locations.py  load_trains.py  build_transfer_times.py  
fetch_osm_hotels.py 
│  │  ├─ ingest_policies.py        # data/policies/*.md (+ local 
74 / 116
policies_raw) → policy tables 
│  │  ├─ seed_demo.py              # providers mirror, demo_scenarios 
│  │  ├─ warm_flight_cache.py      # 5 corridors × 3 dates via SerpApi, 
within caps 
│  │  ├─ verify_llm_providers.py   # Day 0: JSON mode / tool calls / limits 
per provider and model 
│  │  ├─ export_openapi.py         # writes frontend/openapi.json without a 
server 
│  │  └─ purge_old_data.py 
│  ├─ data/ 
│  │  ├─ raw/                     # downloaded datasets (gitignored) 
│  │  ├─ policies_raw/            # copyrighted source copies (gitignored, 
never published) 
│  │  ├─ policies/*.md            # own summaries / public government text 
with front-matter 
│  │  └─ seeds/hubs.csv  cities.csv  demo_corridors.yaml  sim_operators.yaml  
buffers_doc.md 
│  └─ tests/                     # full matrix in §13.3 
│     ├─ conftest.py              # TEST_DATABASE_URL (Neon test branch), 
clock fixture, fake LLM, respx 
│     ├─ fixtures/                # recorded Ignav/SerpApi responses, golden 
extraction cases 
│     ├─ unit/route_engine/       # buffers, hubs, templates, timetable, 
combine, flexible legs, feasibility, 
│     │                          #   scoring, ranking, facets, fares, egress 
│     ├─ unit/domain/             # state_machine, provenance, money 
│     ├─ unit/providers/          # demo isolation, normalization, quota, 
cache age, handoff links 
│     ├─ unit/agents/             # router fallback + privacy routing, 
fallback parser, pii 
│     ├─ integration/             # saga scenarios, reconciliation via 
ledger, restart/lease, exclusivity, 
│     │                          #   approvals, replacement, process_due, 
retention, rag retrieval 
│     └─ api/                     # contracts + validation, ownership, 
idempotency, demo guards, 
│                                #   provenance in responses, critical 
journey 
│ 
└─ frontend/ 
   ├─ package.json               # deps: next, react, typescript, 
tailwindcss, @tanstack/react-query, zustand, 
   │                             #   react-aria-components, react-hook-form, 
75 / 116
zod, @hookform/resolvers, openapi-fetch, 
   │                             #   motion, date-fns, @date-fns/tz, icon set 
per DESIGN.md; 
   │                             #   dev: openapi-typescript, eslint, 
@playwright/test 
   │                             # scripts: dev, build, lint, typecheck, 
gen:api, test:e2e 
   ├─ openapi.json               # generated by 
backend/scripts/export_openapi.py 
   ├─ next.config.ts  tsconfig.json  postcss.config.mjs  .env.local.example 
   ├─ app/ 
   │  ├─ layout.tsx  providers.tsx  globals.css  error.tsx  not-found.tsx 
   │  ├─ page.tsx                # landing + search 
   │  ├─ plan/[searchId]/page.tsx 
   │  ├─ plan/[searchId]/option/[optionId]/page.tsx 
   │  ├─ journeys/page.tsx 
   │  ├─ journeys/[journeyId]/page.tsx 
   │  ├─ journeys/[journeyId]/book/page.tsx 
   │  ├─ journeys/[journeyId]/recovery/[caseId]/page.tsx 
   │  ├─ demo/page.tsx 
   │  └─ about/page.tsx 
   ├─ components/ 
   │  ├─ shell/       AppShell, TopBar, DemoBanner, ModeSwitchDialog, 
WakeGate, NotificationBell 
   │  ├─ search/      SearchForm, LocationCombobox, DateField, 
TravellersField, PreferenceChips, ChatThread, ChatComposer, 
RequirementSummary 
   │  ├─ results/     SearchProgress, ResultsToolbar, RouteCard, LegChain, 
RiskChip, EmptyResults, InterruptedRun 
   │  ├─ detail/      LegTimeline, TransferGap, FlightOptionsTable, 
TrainOptionsTable, BusOptionsList, FacetFilters, SimulatedGroup, 
HotelSection, LastMileSuggestion 
   │  ├─ booking/     BookingWorkspace, LegBookingCard, TravellerForm, 
ApprovalDialog, HandoffPanel, EventTimeline 
   │  ├─ journey/     ItineraryTimeline, ExportIcsButton, ReturnTripCard, 
AlertList, RecoveryBoard, RecoveryOptionCard, ImpactTable 
   │  ├─ demo/        DemoControlCentre, ScenarioCard, FaultInjector 
   │  ├─ assist/      PolicyAssistantDrawer, Citation 
   │  └─ ui/          ProvenanceBadge, ModeTag, StatusBadge, Money, Duration, 
DateTimeIST, EmptyState, ErrorState, Skeleton, Toast 
   ├─ rahii/        Rahii.tsx, poses/ (Idle, Thinking, Celebrating, 
Concerned).tsx, useRahiiState.ts, copy.ts 
   ├─ lib/ 
76 / 116
   │  ├─ api/client.ts  api/schema.d.ts (generated)  api/hooks/*.ts 
   │  ├─ store.ts   provenance.ts   format.ts   idempotency.ts   constants.ts 
   ├─ styles/tokens.css           # from DESIGN.md 
   └─ tests/e2e/                  # critical-journey.spec.ts, 
recovery.spec.ts, live-mode-isolation.spec.ts
Key files: boundaries
File Responsibility Interacts with Must not 
contain
app/main.py App assembly, 
lifespan, startup 
recovery
config, db, routes, runner, 
registry
Business logic
domain/state_machine.py The only place 
transitions are 
defined
booking repo (via callers) I/O
domain/provenance.py Label ordering, 
summaries, 
confidence
route engine, schemas Provider code
route_engine/engine.py Search 
orchestration 
and budgets
registry, all route_engine 
modules
SQL, LLM calls, 
HTTP
route_engine/buffers.py Buffer rules combine, feasibility, 
recovery
Provider code
route_engine/timetable.py Running-day and 
day-offset logic
datameet adapter Ranking
providers/registry.py Adapter 
selection and 
Demo isolation
adapters, cache, quota Ranking
providers/simulated/ledger.py Supplier-side 
records in their 
own transaction
simulated adapters only Imports from 
booking/  or 
writes to 
bookings
booking/orchestrator.py Booking use 
cases, 
transactions, 
Saga exclusivity
saga, approvals, state 
machine, replacement, 
repos
Direct adapter 
calls
booking/saga.py  + steps.py Step planning 
and execution
adapters via registry, 
repos
LLM calls
77 / 116
File Responsibility Interacts with Must not 
contain
booking/runner.py Kick-driven 
execution, 
leases, startup 
recovery
saga, steps Timers that 
must fire for 
correctness
booking/recovery.py Option 
generation, 
impacts, re-
validation
route_engine.anchored, 
dependencies
Text 
generation
services/due.py Lazy time-based 
processing
approvals, faults, runner, 
monitor
Long-running 
work
security/idempotency.py API idempotency 
storage
api_idempotency repo Business rules
agents/llm/router.py Every LLM call, 
privacy routing
providers config, usage 
counters, cache
Prompts with 
traveller data
agents/planner_graph.py Conversation 
flow
services, router, rag Booking 
actions
rag/answer.py Grounded 
answers + 
citations
retriever, router, guard Fares or 
availability
lib/api/client.ts All HTTP from 
the browser
generated schema Business rules
components/ui/ProvenanceBadge.tsx The only way 
labels are 
rendered
lib/provenance.ts Ad-hoc label 
text elsewhere
rahii/useRahiiState.ts Map app state → 
expression
query hooks Data fetching 
of its own
11. Demo Mode architecture
Demo Mode is a session-level flag that is ON by default, copied immutably onto every 
search session and journey at creation, and enforced in three places: the provider 
registry, the simulated adapters themselves, and a database check constraint. Real data 
(cached flights, timetable trains, OSM hotels, road estimates, handoffs) still appears in 
Demo Mode with its real labels; Demo Mode only adds simulated inventory, simulated 
bookings and fault injection.
78 / 116
11.1 Lifecycle
1. Initialization (decided: ON by default): POST /sessions  creates 
app_sessions.demo_mode = true . The frontend stores the token and flag; 
DemoBanner  reads the flag and stays visible on every page while Demo Mode is on. It 
cannot be dismissed.
2. Persistence: the flag lives in the database and in localStorage; the server value wins 
on conflict.
3. Switching: a switch in the banner opens ModeSwitchDialog , then PATCH 
/sessions/me {demo_mode} . The switch affects only new search sessions and 
journeys. Existing search sessions, options, journeys, bookings, approvals and 
recovery cases keep their own is_demo  forever; nothing is migrated, cancelled or 
relabelled. Their pages show a per-journey Demo/Live tag, and demo journeys keep 
the Simulation labels even when the session is in Live Mode.
4. Live/Handoff mode: simulated adapters are not constructed; buses appear as road 
estimates with handoff links, trains and flights book through handoff, hotels show 
handoff links. Saga tracking still works with user-reported confirmations. Demo 
endpoints return 403. Live Mode never shows simulated inventory, prices or bookings.
11.2 Isolation guarantees
Layer Guard Test
Session/mode is_demo  copied at creation of 
search sessions and journeys; never 
updated
test_mode_switch_does_not_modify_existing_j
ourneys
Registry Simulated adapters returned only for 
is_demo=True  queries
test_registry_excludes_sim_when_live
Adapter Every simulated method raises 
DemoIsolationError  if called for a 
non-demo query or leg
test_sim_adapter_refuses_live
Ledger Simulators write only sim_ledger , 
in their own transaction
test_simulator_never_writes_bookings
Ranking Itineraries with any simulated leg 
carry contains_simulated=true 
and reason 
CONTAINS_SIMULATED_LEG
test_simulated_flag_propagates
79 / 116
Layer Guard Test
Database journey_legs  check booking_mode 
<> 'SIMULATED' OR is_demo
test_sim_leg_requires_demo
API /demo/*  endpoints require demo 
session and demo journey; 
responses carry is_simulated  and 
provenance on every leg
test_api_demo_guards , 
test_provenance_in_responses
UI ProvenanceBadge  renders 
“Simulation” with a distinct pattern 
and text on every card, leg row, 
booking, itinerary row, recovery 
option and notification; .ics  titles 
prefixed “[DEMO]”
Playwright critical-journey.spec.ts  and 
live-mode-isolation.spec.ts
In the results list, simulated bus listings appear in their own labelled group (“Demo 
inventory, not real buses”) below any real or handoff options for the same leg, and the 
results toolbar has a “Hide simulated” switch.
11.3 Simulated inventory
Buses ( sim_bus ): for corridors in data/seeds/demo_corridors.yaml , a deterministic 
generator (seed = corridor + date) creates 6–12 departures per day across operators 
from sim_operators.yaml  (naming per §16), filling every BusAttributes  field with 
plausible combinations only (e.g. Volvo and Scania multi-axle coaches are AC; non-AC 
coaches use standard makes): AC/Non-AC, sleeper/seater/semi-sleeper and mixed 
coaches, single/double berths, layouts, coach make, multi-axle, class tier, 
boarding/dropping points, amenities, seat map, fare, cancellation rules. Seats available 
= generated capacity minus confirmed sim_ledger  bookings. Same seed, same base 
output, so demos are repeatable.
Hotel rooms ( sim_rooms ): 2–4 room types per real OSM property with simulated 
prices and cancellation policies; the property facts remain STATIC  OSM data and the 
offer is SIMULATED , shown in its own labelled block under the property.
Simulated bookings ( sim_supplier ): any leg in a demo journey can be booked 
through the simulator, including real cached flights and timetable trains. The booking 
is labelled “Demo booking, no ticket issued”; the underlying offer keeps its real 
provenance and the booking records price_basis  (cached price and its fetch date).
80 / 116
Supplier-side ledger: simulators record outcomes only in sim_ledger  (keyed by the 
step’s idempotency key), committed in their own transaction before any injected 
timeout is raised. MargDarshak learns the outcome only through get_status() , so 
reconciliation logic is exercised against a genuinely separate record.
11.4 Failure injection
FaultInjector.check(journey_id, leg_seq, operation)  runs inside the simulated 
adapters before they respond:
Fault Effect What it demonstrates
REJECT Booking rejected 
(SOLD_OUT )
Failed leg → recovery case
TIMEOUT_THEN_CONFIRM Ledger records a 
confirmation, then the call 
raises a timeout
Reconciliation finds it in the 
ledger; exactly one booking
TIMEOUT_THEN_FAIL Call times out, ledger has 
nothing
Reconciliation marks failure
DUPLICATE_CONFIRM Supplier returns the same 
confirmation twice
Duplicate detection
CANCEL_FAIL First N cancel attempts 
rejected
Compensation retries, 
CANCEL_FAILED , Saga pause, 
no double booking
PRICE_CHANGED Quote returns +12% Price-increase approval
DISRUPT_AFTER_CONFIRM Confirmed leg cancelled by 
“operator”, either on “Disrupt 
now” or at due_at  (fired by 
process_due  on the first 
read after that time)
Disruption → downstream at 
risk → recovery with approval
81 / 116
11.5 Packaged scenarios (demo_scenarios )
Scenario Journey Armed faults Story in the 
demo
bus-sold-out Dehradun → 
Delhi bus → 
Bangalore flight 
+ hotel
REJECT  on leg 1 book §6.9 Scenario A
bus-cancelled-
after-
confirmation
Same DISRUPT_AFTER_CONFIRM  on 
leg 1, CANCEL_FAIL×2  on leg 2
§6.9 Scenario B
lost-
confirmation
Delhi → Mumbai 
flight + hotel
TIMEOUT_THEN_CONFIRM  on 
leg 1
Idempotency 
and 
reconciliation
price-jump Any corridor PRICE_CHANGED  on leg 1 Approval for 
price change
POST /demo/scenarios/{id}/start  picks the nearest warmed flight date for the 
corridor (§5.4), creates the search, picks the scripted option, creates the journey, pre-
books legs through the real Saga path, arms the faults and returns the journey URL, so an 
interviewer reaches the interesting moment in one click. If no warmed date exists, the 
scenario still runs with simulated bus and hotel legs and shows “flight data not cached; 
showing handoff”. /demo  also lets the presenter arm any fault on any leg of any demo 
journey and press “Disrupt now”.
12. Hosting and deployment architecture
Production is Vercel (frontend) → Render free web service (FastAPI) → Neon free 
Postgres, all at ₹0. The main operational constraint is Render’s free tier spinning down 
after 15 minutes without traffic (about a minute to wake), which the frontend handles 
with an explicit wake-up state rather than hiding it.
82 / 116
flowchart LR 
  User[Browser] -->|HTTPS| V[Vercel: Next.js static + SSR shell] 
  User -->|HTTPS JSON, X-Session-Token| R[Render: FastAPI, 1 instance, free] 
  R -->|TLS, psycopg pool 5 + 2| N[(Neon: Postgres + pgvector, scale-to-
zero)] 
  R --> P[Ignav, SerpApi] 
  R --> L[Groq, Cloudflare Workers AI, Gemini, OpenRouter] 
  GH[GitHub] -->|auto deploy main| V 
  GH -->|auto deploy main| R 
  GH -->|manual migrate workflow| N
12.1 Local development (old-laptop friendly)
No Docker. Backend: uv sync  then uv run uvicorn app.main:app --reload . 
Frontend: pnpm dev . Scripts are cross-platform Python run with uv run , so 
Windows, macOS and Linux behave the same (tzdata  is a dependency for Windows).
Database: Neon branches instead of local Postgres: dev  (your manual testing), test-
local  (integration tests from the laptop) and test-ci  (GitHub Actions), so local and 
CI test runs never truncate each other. Optional local Postgres only if the laptop 
handles it.
LLM and provider calls hit real free APIs in dev, with tiny budgets in .env 
(DEV_LLM_DAILY_CAP=100 , IGNAV_DEV_CAP=50 ); recorded fixtures and respx  mocks 
cover all automated tests so they never spend quota.
Heavy E2E (Playwright) runs in GitHub Actions, not locally.
12.2 Environment variables
Variable Where Purpose
APP_ENV Render production  / development
PYTHON_VERSION Render 3.12  (matches .python-
version )
DATABASE_URL Render, local Neon direct connection string 
(sslmode=require ) used by the 
app
DATABASE_URL_DIRECT GitHub 
secret, local
Migrations
83 / 116
Variable Where Purpose
TEST_DATABASE_URL local, GitHub 
secret
Neon test-local  / test-ci 
branch
CORS_ORIGINS Render Exact Vercel production URL(s)
CORS_ORIGIN_REGEX Render Preview deployments of this 
project only, e.g. 
^https://margdarshak-[a-z0-
9-]+\.vercel\.app$  (verify the 
real preview hostname pattern 
after the first preview deploy)
SESSION_TOKEN_PEPPER Render Mixed into token hashing
IP_HASH_SALT Render Hashing client IPs for rate limits
IGNAV_API_KEY , SERPAPI_API_KEY Render Flight providers
IGNAV_LIFETIME_CAP , 
IGNAV_DAILY_CAP , 
SERPAPI_MONTHLY_CAP , 
SERPAPI_HOURLY_CAP
Render Quota guards (900 / 30 / 200 / 
40)
GROQ_API_KEY , 
CLOUDFLARE_ACCOUNT_ID , 
CLOUDFLARE_API_TOKEN , 
GEMINI_API_KEY , OPENROUTER_API_KEY
Render LLM chain
LLM_MODELS_JSON Render Model ID per provider per task, 
filled after Day-0 verification
LLM_DAILY_BUDGETS_JSON Render 80% of each provider’s observed 
daily limit
EMBEDDING_PROVIDER=cloudflare , 
EMBEDDING_MODEL , EMBEDDING_DIM=768
Render RAG embeddings (model ID 
verified on Day 0)
DEMO_DEFAULT=true Render New sessions start in Demo 
Mode
DUFFEL_TEST_TOKEN Render 
(optional)
Only if the optional sandbox 
adapter is enabled
84 / 116
Variable Where Purpose
NEXT_PUBLIC_API_BASE_URL Vercel Render service URL; the only 
frontend variable
Secrets live only in Render and GitHub encrypted settings; .env  files are gitignored and 
.env.example  files list names without values. The frontend never receives a provider or 
LLM key.
12.3 Frontend ↔ backend communication
Direct cross-origin calls from the browser to Render with CORS: allowed origins from 
CORS_ORIGINS  and CORS_ORIGIN_REGEX , methods GET, POST, PUT, PATCH , headers 
Content-Type, X-Session-Token, Idempotency-Key , allow_credentials=false 
(no cookies).
No Vercel rewrite proxy, so Render cold starts are not cut off by proxy timeouts and 
the WakeGate can show honest progress.
Client IP for rate limiting comes from the first X-Forwarded-For  hop set by Render’s 
proxy, hashed with IP_HASH_SALT .
12.4 Database connections and migrations
App engine: pool size 5, overflow 2, pool_pre_ping=True , pool_recycle=300  (Neon 
scales compute to zero after 5 idle minutes, so stale connections are expected). 
Checkpointer pool: max 2. Total ≤ 9 connections from one instance.
Neon’s direct (non-pooled) endpoint is used because there is a single backend 
instance and it avoids PgBouncer prepared-statement issues with psycopg and the 
LangGraph checkpointer.
Migrations: migrate.yml  (manual) or uv run alembic upgrade head  locally, always 
before the backend deploy that needs them. /readyz  reports a mismatch.
12.5 Health checks, logging and cold starts
/healthz  returns {status: ok, version}  without touching the DB (Render health 
check path, and safe for any uptime ping because it never wakes Neon). /readyz 
checks DB, migration revision, checkpointer, and lists provider quota and LLM budget 
states.
85 / 116
Logs: JSON lines to stdout, visible in the Render dashboard; each response carries X-
Request-ID , which error screens display so a failure can be found in logs.
Render free-tier behaviour assumed: the service sleeps after 15 minutes without 
inbound traffic, wakes in about a minute, can restart at any time, and redeploys on 
every push. The design survives all four because of §6.8 (persist before execute, kick-
driven runner, startup recovery, lazy process_due ) and search-run heartbeats (§9.2).
Neon compute budget: the free plan has 100 CU-hours per month and scales to zero 
after 5 idle minutes. Nothing in the backend polls the database while idle (kick-driven 
runner, no timers), so Neon sleeps whenever no user is active, even if Render is awake.
Cold-start handling in the frontend ( WakeGate ): on app load, call /healthz  with a 4-
second timeout; if it fails, show Rahii’s waking  state with an elapsed-time counter and 
retry every 3 seconds for up to 90 seconds, then show an error with a retry button. 
Queries are paused until the gate opens. Every later request that returns a network 
error or 502/503 re-opens the gate.
Optional keep-awake ping (§16 #4): an external monitor hitting /healthz  every 14 
minutes keeps Render awake without waking Neon. Running it 24/7 uses about 744 of 
Render’s 750 free instance hours per month, leaving no hours for any other free 
service, so it is enabled only during interview weeks.
12.6 Deployment sequence
1. Create the Neon project (region closest to Render’s region), enable vector  and 
pg_trgm , create dev , test-local  and test-ci  branches.
2. Run migrations on the main branch; run load_locations , load_trains , 
build_transfer_times , fetch_osm_hotels , ingest_policies , seed_demo , 
warm_flight_cache  from the laptop.
3. Create the Render web service from render.yaml : build pip install uv && uv 
sync --frozen --no-dev , start uv run uvicorn app.main:app --host 0.0.0.0 --
port $PORT --workers 1 , health check /healthz , env vars from §12.2.
4. Create the Vercel project with root frontend/ , set NEXT_PUBLIC_API_BASE_URL , 
deploy.
5. Put the Vercel production URL into CORS_ORIGINS  (and the preview pattern into 
CORS_ORIGIN_REGEX ), redeploy Render.
6. Smoke test: create session, autocomplete, search a demo corridor, start bus-sold-
out , complete recovery, switch to Live Mode and confirm no simulated inventory 
appears. Then run e2e.yml .
86 / 116
7. Redeploy safety check: push a trivial change while a demo Saga is mid-retry and 
confirm it resumes after the deploy.
Do steps 1–5 with a skeleton app on Day 1 so deployment problems appear early.
12.7 Production troubleshooting
Symptom Likely cause Check / fix
Frontend stuck on “waking 
up” > 90 s
Render build failed or 
service crashed on start
Render logs; /healthz  directly
CORS errors in browser Origin not in 
CORS_ORIGINS  / regex
Compare exact origin incl. 
scheme
/readyz  shows 
migration_mismatch
Deploy before migration Run migrate.yml
Intermittent DB errors 
after idle
Neon compute resumed, 
stale pooled connection
pool_pre_ping  and 
pool_recycle  should recover; 
check pool settings
Neon compute hours 
running out
Something polls the DB 
while idle
Check for loops or timers; 
runner must stop when nothing 
is due
All chat replies are 
templates
LLM budgets exhausted 
or keys invalid
/readyz  provider states; 
usage_counters  rows llm:*
Flight results only cached 
or old
Ignav cap reached or 
cache not warmed
usage_counters  quota:ignav ; 
run warm_flight_cache.py 
within SerpApi caps
Search shows 
“interrupted”
Instance slept, restarted 
or redeployed mid-search
Expected; user retries; check 
frequency in logs
Saga shows “resuming” for 
long
Instance slept mid-step Next request runs startup 
recovery; check expired leases 
are reconciled
429 for normal use Limits too low behind 
shared IP (campus Wi-Fi)
Raise per-IP limits, keep per-
session limits
87 / 116
13. Security, reliability and testing
The security model is built for an anonymous public demo: protect secrets and free 
quotas, keep personal data out of LLMs and logs, and make every booking action 
idempotent and approval-gated. The test matrix covers every layer that can break the 
product: route feasibility and ranking, Saga execution and reconciliation, API contracts 
and validation, Demo isolation, provenance, PII, provider failures and quotas, and end-to-
end journeys.
13.1 Security controls
Concern Control
API keys Server-side only (Render env); never in responses, 
logs or the frontend bundle; CI greps the frontend 
build for key prefixes
Sessions 256-bit random tokens, stored as SHA-256 with 
pepper; ownership checked on every resource 
(404 when not owned); tokens never logged
Browser hardening Security headers from both apps: Content-
Security-Policy  (scripts from self, API origin in 
connect-src ), X-Content-Type-Options , 
Referrer-Policy , frame-ancestors 'none' ; no 
third-party scripts; this limits XSS exposure of the 
localStorage token
Input validation Pydantic constraints on every field: q  1–64 chars, 
chat text ≤ 1,000 chars, passengers 1–9, dates 
within 1 year, return after departure, IDs as UUIDs 
or known prefixes; unknown fields rejected; error 
code VALIDATION_ERROR
Idempotency Idempotency-Key  required on POST/PUT/PATCH; 
stored in api_idempotency ; step keys unique in 
saga_steps
Rate limiting Per IP and per session in usage_counters  (table 
below); 429 with Retry-After
88 / 116
Concern Control
PII Traveller details only in journey_travellers ; 
scrubbed chat; logs redacted; LLM prompts built 
from typed contexts that have no traveller fields; 
retention purge
LLM data minimization Gemini free tier never receives user-written text 
(enforced by router flag + test); Groq Zero Data 
Retention enabled; Cloudflare used for 
embeddings; prompts carry only cities, dates, 
budgets, option facts
Prompt injection (chat) LLM output is parsed into a RequirementsPatch ; 
unknown keys and out-of-range values are 
dropped; the LLM has no tools that change state
Prompt injection (RAG) Curated corpus only (no user uploads, no web 
fetch at query time); rag/guard.py  strips 
instruction-like lines at ingest; retrieved text is 
wrapped as quoted data; citations must match 
retrieved chunk IDs
Copyright Copyrighted policy pages kept only in the 
gitignored policies_raw/ ; the repo holds own 
summaries or public government text; UI shows 
short snippets plus links
Booking safety Idempotency keys, optimistic locking, one active 
Saga per journey, approval hash verification, Demo 
isolation constraint
Transport HTTPS everywhere; Neon sslmode=require ; strict 
CORS
Dependencies Lockfiles committed (uv.lock , pnpm-lock.yaml ); 
Dependabot alerts on
Rate limits (initial values, tunable in config):
Scope Limit Store
Any request per IP 120 / minute In-memory token bucket (resets 
on restart; harmless)
89 / 116
Scope Limit Store
GET polling of own 
resources
Covered by the per-IP bucket 
only
In-memory, so polling never writes 
to Neon
Location search per 
IP
60 / minute In-memory
Chat messages per 
session
20 / 10 minutes, 80 / day usage_counters
Searches per 
session / per IP
10 / 10 minutes; 40 / day per IP; 
max 3 concurrent globally
usage_counters  + in-process 
count
Booking actions 
per session
60 / hour usage_counters
Policy questions 
per session
20 / hour usage_counters
Global LLM calls 80% of each provider’s daily 
limit (Day-0 values)
usage_counters
Live flight calls Ignav 30 / day and 900 lifetime; 
SerpApi 40 / hour, 200 / month
usage_counters
13.2 Reliability rules
Render rule: no in-process task is trusted to survive sleep, restart or deploy. Every 
operation that outlives a request is persisted first and resumable (§6.8, §9.2); time-
based behaviour is evaluated lazily from stored timestamps.
Timeouts: provider search 8 s (flights), 2 s (local DB-backed adapters); LLM 10–15 s; 
embeddings 5 s; simulated supplier book 3 s (fault-induced timeouts use this); whole 
search 20 s.
Retries: only for idempotent operations or with idempotency keys (§6.5); exponential 
backoff with jitter, next attempt time persisted; book calls that time out or return 5xx 
are reconciled before any retry.
Consistency: every state change and its event in one transaction; optimistic locking 
on journeys , journey_legs , bookings , saga_executions ; Saga steps claimed with 
FOR UPDATE SKIP LOCKED  and leases; one active Saga per journey; simulator ledger in 
its own transaction.
90 / 116
Degradation: provider failure or quota exhaustion → UNAVAILABLE  facet and continue; 
LLM failure → templates; embeddings failure → full-text retrieval; DB unavailable → 
503 + WakeGate.
Error reporting: structured logs with request IDs; failed Saga steps and 
NEEDS_ATTENTION  states also create notifications so failures are visible in-product.
13.3 Test strategy
Area Level Tests that must exist Phase
Route feasibility Unit buffer table for every mode pair incl. 
timetable +60 rule; overnight crossing 
midnight; beam join drops sub-buffer 
connections; hard vs preference budget 
and deadline; egress time for 
city_centre ; flexible leg scheduled 
backwards, forwards and merged; 150 km 
flight threshold
P2
Timetable Unit running days at origin vs mid-route 
boarding (day_offset ); D-1/D-2 
departures reaching boarding station; 
unknown running days lowers confidence
P2
Ranking Unit Pareto front; dedup by signature and 60-
min variants; labels; diversity; post-filters; 
SIMULATED confidence 0.6 never 
outranks equal real option; reason codes; 
T2 finds 
Dehradun→Haridwar→Delhi→Bengaluru
P2
Bus facets Unit facets only from present values; mixed 
coach matches sleeper and seater; berth 
facet only with sleepers; OR within / AND 
across; Live Mode road estimate has no 
facets
P2
Location search Unit + API “De” → Delhi, Dehradun, Deoghar; 
“Banglore” → Bengaluru; same-name cities 
disambiguated by state
P1
91 / 116
Area Level Tests that must exist Phase
Provenance Unit + API weakest-label summary; labels preserved 
from option → journey leg → booking → 
itinerary → recovery option → notification 
→ .ics ; price_basis  recorded for 
simulated bookings of cached offers; 
every leg in every response carries 
provenance and is_simulated
P2–P4
Demo isolation Unit + API + E2E registry excludes sim in Live; sim adapters 
refuse live; DB check constraint; /demo/* 
403 in Live; mode switch leaves existing 
journeys unchanged; Live Mode search 
shows no simulated inventory (Playwright 
live-mode-isolation )
P2–P3, 
P8
State machine Unit every allowed transition incl. 
NOT_STARTED→PROCESSING , REPLACED , 
rejected-cancel returns to prior status; 
illegal transitions raise; journey status 
derivation
P3
Saga execution Integration 
(Neon test 
branch)
REJECT  → recovery case; 
TIMEOUT_THEN_CONFIRM  → reconciliation 
via sim_ledger  → exactly one booking; 
TIMEOUT_THEN_FAIL ; 5xx → reconcile 
before retry; 429 → same-key retry; 
DUPLICATE_CONFIRM  ignored; 
CANCEL_FAIL  → retries then 
CANCEL_FAILED , new booking not made; 
PRICE_CHANGED  → approval
P3–P4
Concurrency Integration two tabs booking one leg with different 
keys → one booking; second Saga on a 
journey → 409; recovery supersedes 
running Saga; same idempotency key 
replays response; same key different body 
→ 422
P3–P4
92 / 116
Area Level Tests that must exist Phase
Restart and 
Render
Integration expired RUNNING  lease reconciled, not re-
booked; startup recovery kicks runner; 
interrupted search reported via stale 
heartbeat; runner issues no queries when 
idle; scheduled fault fires on first read 
after due_at ; approval expires lazily after 
“sleep” (clock advanced)
P3–P4
Recovery Integration scenarios A and B; options store full 
snapshots; stale option at execution → 
regenerated (409 OPTION_STALE ); second 
disruption attaches to open case; leg 
replacement re-points dependencies; 
handoff compensation → 
NEEDS_ATTENTION
P4
Approvals Integration hash mismatch rejected; expired rejected; 
voided on option regeneration
P3–P4
API contracts API every endpoint’s success shape matches 
schema; validation errors (dates in past, 
passengers 0/10, return before departure, 
oversize text); ownership 404; error codes 
per §9.4; OpenAPI/types staleness check 
in CI
P1–P5
PII Unit + API scrubber removes emails, phones, ID-like 
numbers; keeps train numbers, flight 
numbers, prices; traveller names never in 
logs (log capture test) or in any LLM 
payload (fake provider records payloads)
P5
LLM routing Unit 429/5xx/timeout moves to next provider; 
Gemini never receives 
contains_user_text  tasks; invalid JSON 
retried then fallback parser; all providers 
down → templates and form path work
P5
Extraction Unit (golden) 15 English and Hinglish cases incl. “kal”, 
“parso”, “agle shukravar”, “8k ke andar”, 
two travellers, return date
P5
93 / 116
Area Level Tests that must exist Phase
Provider failures 
and quotas
Unit + 
Integration
Ignav timeout → UNAVAILABLE  facet, 
search continues; Ignav cap reached → 
cache-only + SerpApi; both exhausted → 
flights UNAVAILABLE , other modes still 
combine; quota exhausted mid-search; 
Ignav link fetch counts quota; cache older 
than 24 h shows amber, older than 7 days 
not served
P2
RAG Integration 10 seeded questions find the expected 
document in top 5; citations valid; 
embeddings down → full-text only; fare 
questions routed to search
P5
Retention Integration purge removes expired rows and old 
checkpoints, keeps lifetime quota rows
P7
Critical journeys E2E (Playwright, 
CI)
(1) landing → search → results → detail with 
filters → select → book → itinerary; (2) 
bus-sold-out  recovery; (3) bus-
cancelled-after-confirmation  with 
approval; (4) Live Mode isolation; (5) LLM-
down form path; simulation badges visible 
throughout
P8
The API critical-journey test and the five E2E journeys are the definition of “the product 
works”; a phase is not done if its listed tests fail. Every critical feature in §14.1 maps to at 
least one row above.
14. Phase-wise implementation roadmap
Nine phases in vertical slices, about 58 hours of planned work plus 8 hours of contingency 
(66 hours). At ~11 focused hours per day this is 6 days: the core journey (search → 
compare → book → fail → recover, plus chat and RAG) works end-to-end by the middle of 
Day 4; the designed UI, Rahii, remaining features and production hardening finish on Day 
5–6. At 8 hours per day the same plan takes about 8 days, so the cut list in §14.1 is part of 
the plan, not an afterthought. Day 0 is folded into the first 3 hours of Day 1.
94 / 116
Day Work (≈ 11 h) End-of-day checkpoint
1 P0 setup and verification (3 h), P1 
foundation (5.5 h), P2 start: domain 
models, buffers, hubs (2.5 h)
Skeleton deployed on Vercel + Render + 
Neon; autocomplete live; Day-0 findings 
in DECISIONS.md
2 P2 rest: adapters, combine, ranking, 
search API, results and detail UI (7.5 h); 
P3 start: state machine, journeys (3.5 h)
Ranked multimodal results with 
provenance and bus facets on 
production
3 P3 rest: ledger, Saga runner, orchestrator, 
faults, workspace UI (5.5 h); P4 recovery 
(5.5 h)
Both demo scenarios work end-to-end 
with functional styling
4 P5 intelligence (6.5 h); P6 start: 
DESIGN.md reconciliation, tokens, 
shared components (4.5 h)
Core complete; LLM-down path verified; 
design tokens in place
5 P6 rest: screens, Rahii, responsive and 
accessibility passes (4.5 h); P7 
completeness (5 h); P8 start (1.5 h)
Designed product with all MUST and 
SHOULD features
6 P8 rest: CI, E2E, docs, cache warm, 
redeploy test (3 h); P9 contingency (8 h)
Public demo ready; overruns absorbed
14.1 Feature priorities
Feature Priority Phase
Location autocomplete + entity 
resolution
MUST P1
Structured requirements + validation 
(hard vs preference, arrive_by_point )
MUST P2
Route engine (templates, timetable 
rules, buffers, flexible legs, beam join, 
ranking, reason codes)
MUST P2
Flights (Ignav + cache + quota, SerpApi 
warm/gap-filler), trains (Datameet static 
with year badge), buses (road estimate 
+ handoff + sim), provenance badges
MUST P2
95 / 116
Feature Priority Phase
Route cards, route detail, per-leg 
alternatives with typed bus facets
MUST P2
Journeys, booking workspace, state 
machine, orchestrator, Saga runner 
(kick-driven), simulated supplier + 
sim_ledger , faults, approvals, API 
idempotency, Saga exclusivity
MUST P3
Hotel discovery (OSM) + simulated 
rooms (Demo) + handoff
MUST (basic in P3), polish 
SHOULD (P7)
P3, P7
Recovery cases, anchored alternatives, 
re-validation, leg replacement, 
compensation with approval, scenarios 
A and B
MUST P4
Demo Mode ON by default, persistent 
banner, mode switch without modifying 
existing journeys, control centre
MUST P3–P4
Render-safe persistence: startup 
recovery, process_due , search 
heartbeats
MUST P3–P4
Conversational extraction (English + 
Hinglish) + clarification + explanations 
with fallbacks
MUST P5
RAG policy assistant with citations 
(Cloudflare embeddings, copyright-safe 
corpus)
MUST P5
Recovery Advisor wording (LangGraph, 
interrupts)
MUST P5
Designed UI per approved DESIGN.md , 
responsive, accessible states
MUST P6
Rahii: four core poses with state 
mapping
MUST P6
Deployment on Vercel + Render + Neon, 
README, DEMO_SCRIPT
MUST P1 skeleton, P8 
final
96 / 116
Feature Priority Phase
Return trip planning (linked journeys) SHOULD P7
Leg swap with re-evaluation SHOULD P7
Unified itinerary + .ics  export SHOULD P7
In-app notifications UI SHOULD (records created 
from P3)
P7
MCP server (read-only, stdio) SHOULD P7
Last-mile cab suggestions SHOULD P7
Retention purge incl. checkpoints SHOULD P7
Flexible dates (±2 days, cached flights 
only)
SHOULD P9
Extra Rahii poses beyond the core four OPTIONAL P9
Duffel sandbox adapter OPTIONAL P9
Keep-awake pinger OPTIONAL P8 if approved
Cut order if behind (never cut Saga, recovery, provenance or Demo isolation): book-all 
(keep per-leg booking) → leg swap → MCP → .ics  → return-trip UI (keep API) → last-mile 
→ extra Rahii states. The three-leg template T2 is built last inside P2 but stays MUST 
because the Haridwar example is in the brief. Anything cut is recorded in DECISIONS.md 
and §15.7 with the reason.
14.2 Phase 0 — Setup and verification (Day 1, first 3 h)
Objective: remove unknowns before code depends on them.
Steps: (1) Accounts and keys: Neon, Render, Vercel, Groq (enable Zero Data 
Retention), Cloudflare, Google AI Studio, OpenRouter, Ignav, SerpApi. (2) Ignav 
playground: DEL→BLR, DED→DEL, BOM→GOI; note IndiGo/Air India/Akasa presence, 
whether a card is required, and that booking-link calls are billable. (3) 
scripts/verify_llm_providers.py : JSON mode, tool calling and observed limits per 
provider and model; OpenRouter free endpoints under data-collection deny; 
Cloudflare 768-dim embedding model ID. (4) Download OurAirports CSVs and 
Datameet railways JSON; record licences, dataset date/year, and whether running 
97 / 116
days exist. (5) Confirm demo corridors and hub list. (6) Collect 10–15 policy sources: 
raw copies to gitignored policies_raw/ , own summaries to policies/ . (7) Approve 
or edit the DESIGN.md proposal tab (can continue until Day 4).
Files: CLAUDE.md , docs/DECISIONS.md , backend/data/seeds/* , 
backend/data/policies/*.md , .gitignore .
DoD: every “verify on Day 0” item in this blueprint and every open decision in §16 that 
is needed by P1–P3 has a recorded answer in DECISIONS.md .
Blockers: Ignav lacks Indian domestic coverage or needs a card → SerpApi becomes 
the primary flight source for warmed corridors, Ignav stays optional.
14.3 Phase 1 — Foundation slice (Day 1, ~5.5 h)
Objective: a deployed skeleton where a visitor gets a Demo session and working 
autocomplete.
Files: backend/.python-version , pyproject.toml , app/main.py , config.py , 
db.py , logging.py , errors.py , clock.py , security/sessions.py , 
security/rate_limit.py , security/idempotency.py , api/deps.py , 
api/routes/health.py , sessions.py , locations.py , schemas/common.py , 
schemas/locations.py , db_models/*  (all tables, so later phases only add logic), 
repositories/locations.py , repositories/ops.py , 
services/session_service.py , services/location_service.py , 
migrations/versions/0001_initial.py  (§7.2), scripts/load_locations.py , 
load_trains.py , build_transfer_times.py , fetch_osm_hotels.py  (demo cities 
only), export_openapi.py , render.yaml ; frontend: Next.js init, app/layout.tsx , 
providers.tsx , page.tsx  (functional), lib/api/client.ts , lib/store.ts , 
lib/idempotency.ts , components/shell/WakeGate.tsx , DemoBanner.tsx , 
ModeSwitchDialog.tsx , components/search/LocationCombobox.tsx , 
components/ui/ModeTag.tsx .
Sequence: migration → loaders → location service + trigram search → session, rate 
limit, idempotency dependency → routes → OpenAPI export + typed client → 
WakeGate, banner, combobox → deploy skeleton (§12.6 steps 1–5).
APIs: /healthz , /readyz , POST /sessions , GET/PATCH /sessions/me , GET 
/locations/search , GET /locations/{id} .
Tests: location search cases (§13.3); rate limit; idempotency replay and conflict; 
session ownership skeleton; contract test for session and locations; OpenAPI 
staleness in CI.
98 / 116
Expected output: typing “De” on the deployed site shows Delhi, Dehradun, Deoghar 
with kind, code and state, keyboard navigable, under 150 ms server time; the Demo 
banner is visible and the mode switch works.
DoD: deployed on Vercel + Render + Neon; reference tables loaded and sizes 
recorded; tests green.
Blockers: Datameet station names differ from city names → cities.csv  seed maps 
codes to cities; trigram tuning.
14.4 Phase 2 — Discovery slice (Day 1 evening → Day 2, ~10 h)
Objective: structured requirements produce ranked, labelled multimodal itineraries 
with per-leg alternatives and typed bus facets.
Files: domain/enums.py , models.py , provenance.py , money.py ; route_engine/ 
except anchored.py  and lastmile.py  (incl. timetable.py , facets.py ); 
providers/base.py , registry.py , http.py , cache.py , quota.py , 
flights/ignav.py , flights/serpapi.py , trains/datameet.py , 
buses/road_estimate.py , buses/handoff.py , simulated/bus_inventory.py , 
simulated/ledger.py  (read side for seat counts); 
services/requirements_service.py , search_service.py ; 
schemas/requirements.py , search.py , options.py ; routes planner.py  (create 
session, PUT requirements, start search), searches.py , options.py  (incl. handoff-
link); scripts/warm_flight_cache.py , seed_demo.py  (providers mirror); 
tests/fixtures/  recorded flight responses; frontend: SearchForm , 
SearchProgress , InterruptedRun , ResultsToolbar , RouteCard , LegChain , 
RiskChip , ui/ProvenanceBadge , lib/provenance.ts , plan and option pages, 
LegTimeline , TransferGap , FlightOptionsTable , TrainOptionsTable , 
BusOptionsList , FacetFilters , SimulatedGroup .
Sequence: domain models + provenance → buffers + tests → hubs/templates + 
timetable + tests → adapters with recorded fixtures, quota and cache → combine (incl. 
flexible legs) + feasibility + tests → scoring/ranking/facets + tests → engine with 
budgets and progress → search service with persisted run + heartbeat → APIs → warm 
demo corridors → results UI → detail UI with alternatives, facets and simulated group.
DB: writes search_sessions , search_runs , journey_options , provider_cache , 
usage_counters .
Tests: route feasibility, timetable, ranking, bus facets, provenance (search part), 
Demo isolation (registry/adapters), provider failures and quotas (§13.3); API: PUT 
requirements → search → poll → ≥3 options for Dehradun→Bengaluru in Demo Mode 
99 / 116
including bus + flight via Delhi, and zero simulated options in Live Mode.
Expected output: Dehradun → Bengaluru shows cards like “Bus to Delhi + evening 
flight” (Recommended), “Train via Haridwar + flight”, “Direct train” (Cheapest), each 
with totals, risk, provenance badges and arrival at city centre; opening a card shows 
legs, buffers and filterable alternatives grouped real / handoff / simulated.
DoD: search completes < 20 s cold, < 5 s cached; no simulated option appears in Live 
Mode; tests green; deployed.
Blockers: timetable gaps on a corridor (add access hubs); provider latency (cache-
first); quota drain during development (dev caps + fixtures).
14.5 Phase 3 — Booking and Saga slice (Day 2 evening → Day 3, ~9 h)
Objective: a selected itinerary becomes a journey whose legs can be booked 
individually or together with durable, idempotent, Render-safe Saga execution and 
injectable failures against a separate supplier ledger.
Files: domain/state_machine.py ; repositories/journeys.py , booking.py , 
saga.py ; booking/orchestrator.py , saga.py , runner.py , steps.py , 
approvals.py , dependencies.py ; providers/simulated/supplier.py , ledger.py 
(write side), faults.py , hotel_rooms.py , hotels/osm.py ; 
services/journey_service.py , hotel_service.py , due.py , demo_service.py , 
notification_service.py  (record creation); routes journeys.py , bookings.py , 
approvals.py , hotels.py , demo.py ; scripts/seed_demo.py  (scenarios); frontend: 
BookingWorkspace , LegBookingCard , TravellerForm , ApprovalDialog , 
HandoffPanel , EventTimeline , HotelSection  (basic), book page, demo/page.tsx 
(functional).
Sequence: state machine + tests → journey creation with dependencies and 
immutable is_demo  → ledger + simulated supplier (own transaction) → Saga model 
with exclusivity index → runner (claim, lease, kick-driven, startup recovery) → 
orchestrator APIs with idempotency → approvals (lazy expiry) → process_due  → 
faults (immediate and scheduled) → handoff flow → demo scenarios on warmed dates 
→ UI.
Tests: state machine; Saga execution (REJECT , both timeouts, 5xx, 429, 
DUPLICATE_CONFIRM , PRICE_CHANGED ); concurrency (two tabs, second Saga, 
idempotent replay); restart and Render (expired lease, idle runner issues no queries, 
scheduled fault, lazy expiry); Demo isolation (DB constraint, ledger-only writes, mode 
switch); provenance through booking (price_basis ).
100 / 116
Expected output: booking the flight and hotel shows “Demo booking, no ticket 
issued” with references and the cached-price note; bus-sold-out  makes leg 1 fail 
and the journey turn AT_RISK ; the event timeline shows every step; a redeploy mid-
retry resumes cleanly.
DoD: no transition outside the table; one booking per leg under concurrency; runner 
idle when nothing is due; tests green; deployed.
Blockers: async session handling inside the runner (fresh session per step via 
session_scope() ); clock handling in tests (clock.py ).
14.6 Phase 4 — Recovery slice (Day 3, ~5.5 h)
Objective: failures and disruptions produce deterministic, re-validated recovery 
options; choosing one supersedes the running Saga and executes compensation and 
rebooking with approval where needed.
Files: route_engine/anchored.py , booking/recovery.py , 
booking/replacement.py , services/journey_monitor.py , routes recovery.py , 
notifications.py , demo disrupt  endpoint; frontend: RecoveryBoard , 
RecoveryOptionCard , ImpactTable , AlertList , recovery page, NotificationBell 
(basic).
Sequence: dependency impact analysis → anchored search (arrive-by / depart-after 
constraints) → option generation with snapshots and fees from fare_rules  → 
recovery case lifecycle (one open case, second disruption attaches) → Saga 
supersede → re-validation at execution → leg replacement transaction → 
compensation steps + approval enforcement → handoff compensation path → UI → 
scenario B.
Tests: recovery and approvals rows of §13.3; scenarios A and B end-to-end; 
CANCEL_FAIL  path leaves the new flight unbooked.
Expected output: both demo scenarios complete from the UI; confirmed bookings 
are cancelled only after the approval dialog; failures show retries and final states; 
replaced legs show their replacements.
DoD: §6.9 sequences reproducible in the deployed app; tests green.
Blockers: anchored search returning nothing on a corridor (ensure demo corridors 
have simulated alternatives and a timetable train).
101 / 116
14.7 Phase 5 — Intelligence slice (Day 4, ~6.5 h)
Objective: conversation, explanations, policy Q&A and recovery wording, all privacy-
routed and degrading to deterministic fallbacks.
Files: security/pii.py ; agents/llm/router.py , providers.py , prompts/*.md , 
state.py , planner_graph.py , recovery_graph.py , fallbacks.py , 
checkpointer.py ; rag/chunking.py , embeddings.py , retriever.py , answer.py , 
guard.py ; scripts/ingest_policies.py ; routes planner.py  (messages), 
assist.py ; frontend: ChatThread , ChatComposer , RequirementSummary , 
PolicyAssistantDrawer , Citation .
Sequence: PII scrubber + tests → router with fake providers, privacy flags and 
budgets + tests → configure real providers from Day-0 results → extraction prompt 
within token budget + golden tests → planner graph + checkpointer → chat UI → 
explanation node → RAG ingest (Cloudflare embeddings) + hybrid retriever + answer 
→ policy drawer → recovery graph wiring booking/recovery.py .
Tests: PII, LLM routing, extraction golden set, RAG rows of §13.3; API test for chat turn 
contract; LLM-down test (all providers fail → templates, form path works).
Expected output: typing a trip in Hinglish or English fills requirements, asks one 
clarification if needed, runs the search and explains the top picks; “3AC ticket 10 
ghante pehle cancel karu to kitna refund?” answers with citations and a verify-with-
operator note.
DoD: core application complete: API critical-journey test and manual run of both 
scenarios pass on the deployed app with LLMs on and with LLMs disabled.
Blockers: provider JSON-mode quirks (validation + fallback chain); embedding limits 
(ingest once, full-text fallback).
14.8 Phase 6 — Design system, UI and Rahii (Day 4 evening → Day 5, ~9 h)
Objective: replace functional styling with the designed product.
Steps: inspect installed skills → reconcile with the approved DESIGN.md proposal tab, 
record conflicts → commit docs/DESIGN.md  → styles/tokens.css  → restyle shared 
ui/  components (ProvenanceBadge first) → screens in order of demo importance: 
landing, results, route detail, booking workspace, recovery, itinerary, demo centre → 
Rahii: four core poses as SVG components, useRahiiState , reduced-motion fallbacks 
→ loading/empty/error states → responsive passes at 375, 768, 1280 px → accessibility 
pass (keyboard, focus, contrast, live regions).
102 / 116
Tests: typecheck, lint, Lighthouse accessibility ≥ 90 on landing and results, manual 
reduced-motion check, Simulation badge visible at every breakpoint.
DoD: the user signs off on the look against DESIGN.md ; no screen uses default library 
styling.
Blockers: DESIGN.md proposal not approved by Day 4 → Phase 7 swaps in before 
Phase 6.
14.9 Phase 7 — Completeness (Day 5, ~5 h)
Objective: close SHOULD features.
Files: route_engine/lastmile.py ; swap-leg in options.py  + 
search_service.swap_leg ; plan-return  route + search_service.plan_return  + 
ReturnTripCard ; journey_service.itinerary  + .ics ; ItineraryTimeline , 
ExportIcsButton ; hotel UI polish; notifications UI; services/retention.py  + 
scripts/purge_old_data.py ; mcp_server/server.py  + README section on 
connecting it to Claude Desktop/Code.
Tests: swap-leg infeasible case returns violations; return trip creates linked journey 
with swapped endpoints; .ics  validates and carries “[DEMO]” prefixes; retention; 
MCP tool smoke test via the SDK client.
DoD: each SHOULD feature works in the deployed app or is moved to §15.7 with the 
reason.
14.10 Phase 8 — Production hardening and documentation (Day 5 evening → 
Day 6, ~4.5 h)
Objective: a public demo that survives strangers, sleeps and redeploys.
Steps: tune rate limits; check CORS, CSP and secrets; run warm_flight_cache.py ; CI 
workflows with Neon test-ci  branch; five Playwright journeys green via e2e.yml ; 
redeploy-mid-Saga check (§12.6 step 7); README.md , DATA_SOURCES.md 
(attributions), DEMO_SCRIPT.md , DECISIONS.md , CHANGELOG-ARCHITECTURE.md 
updated; record a 2-minute demo video as a fallback for cold starts during interviews.
DoD: fresh-browser run of all critical journeys on production passes; README 
explains the architecture in under 5 minutes of reading.
103 / 116
14.11 Phase 9 — Contingency (Day 6, ~8 h)
First absorb overruns from P2–P6 (P2 and P3 are the most likely). Then, in order: flexible 
dates, extra demo corridors, extra Rahii poses, Duffel sandbox adapter. Anything still 
undone is listed in §15.7 with its reason.
15. Final architecture review
The architecture holds together because four boundaries are never crossed: LLMs never 
touch booking state, simulated data never leaves Demo Mode, providers never decide 
routes, and nothing critical lives only in memory. The remaining risk is concentrated in 
external data coverage (Ignav, timetable age) and in the schedule (66 hours over 6 days), 
both of which have explicit fallbacks below.
15.1 Technology stack
Layer Choice Reason
Frontend Next.js + TypeScript on Vercel Agreed hosting; App Router layouts; 
zero-config deploys
UI primitives React Aria Components + 
Tailwind tokens
Accessible behaviour without a 
recognisable default look
Server state TanStack Query Polling and caching for long-running 
backend work
Mascot Original SVG + Motion Light, scriptable states, no runtime 
dependency
Backend FastAPI + Pydantic v2 on Render 
(1 worker)
Async I/O for providers and LLMs; 
OpenAPI for typed frontend
ORM / driver SQLAlchemy 2.0 async + 
psycopg 3
One driver shared with the 
LangGraph checkpointer
Database Neon Postgres + pgvector + 
pg_trgm
Free tier, branching for dev/test/CI, 
vectors and fuzzy search in one DB
Migrations Alembic Standard, reviewable
Agents LangGraph (+ checkpoint-
postgres)
Explicit graphs, interrupts for human 
approval, durable threads
104 / 116
Layer Choice Reason
LLM access Own router over OpenAI-
compatible APIs (openai  SDK)
Provider-agnostic fallbacks, budgets 
and privacy routing in one place
Embeddings Cloudflare Workers AI, 768-dim Free daily allocation; no training on 
customer content
RAG pgvector + Postgres FTS, 
langchain-text-splitters
No extra vector service; hybrid 
retrieval with full-text fallback
MCP Official Python mcp  SDK, stdio Real MCP integration without 
exposing a public attack surface
Background 
work
Kick-driven asyncio tasks + DB-
backed Saga steps and search 
runs
Survives Render 
sleep/restart/deploy without Redis 
or Celery; lets Neon sleep
Package 
managers
uv (Python), pnpm (JS) Fast and light on an old laptop
Logging structlog JSON Request IDs and PII redaction
Testing pytest + pytest-asyncio + respx, 
Playwright in CI
Logic locally, browser tests off the 
laptop
15.2 Key decisions and trade-offs
Decision Trade-off accepted
Modular monolith, single Render instance, 
one worker
No horizontal scaling; simpler and enough 
for a demo
Persist-before-execute + kick-driven runner 
+ lazy process_due
Time-based demo events fire on the next 
read, not at the exact second; in exchange 
nothing is lost on sleep and Neon can scale 
to zero
Polling instead of WebSockets/SSE Up to 3 s UI lag; robust across cold starts
Hub-and-template search (≤ 3 legs) May miss exotic 4-leg routes; bounded cost 
and explainable results
Leg snapshots as JSON in journey_options Less queryable; avoids normalizing 
thousands of short-lived options
105 / 116
Decision Trade-off accepted
Status as text + CHECK, not enums Weaker typing in DB; easy migrations
Separate sim_ledger  for simulators One extra table; reconciliation is tested 
against a genuinely separate record
Simulated booking of real cached offers in 
Demo Mode, no re-quote
Booked price may differ from today’s real 
price; labelled with fetch date; protects 
quotas
Re-quote only for SUPPLIER/SANDBOX legs Handoff legs rely on the supplier site for 
the final price
Cached flights served up to 7 days Older prices shown with warnings; demos 
work without live calls
Datameet timetable kept with year badge 
and penalties
Some trains may be outdated; honest 
labelling instead of removing trains
Simulated bus operator naming Open decision (§16 #1); default fictional
No login Sessions tied to a browser; frictionless for 
recruiters
MCP read-only over stdio Not usable by remote clients yet; no auth 
surface to secure
Templates when LLMs fail Less fluent text; app always works
15.3 Module dependency map
flowchart TD 
  routes[api.routes] --> services 
  routes --> orchestrator[booking.orchestrator] 
  routes --> agents 
  routes --> security[security: sessions, rate_limit, idempotency] 
  services --> repos[repositories] 
  services --> engine[route_engine] 
  services --> due[services.due] 
  due --> approvals 
  due --> faults[providers.simulated.faults] 
  due --> runner 
  agents --> llm[agents.llm.router] 
  agents --> rag 
106 / 116
  agents --> services 
  agents --> recovery[booking.recovery] 
  orchestrator --> saga[booking.saga + steps] 
  orchestrator --> approvals[booking.approvals] 
  orchestrator --> sm[domain.state_machine] 
  orchestrator --> replacement[booking.replacement] 
  saga --> registry[providers.registry] 
  saga --> repos 
  runner[booking.runner] --> saga 
  recovery --> anchored[route_engine.anchored] 
  recovery --> deps[booking.dependencies] 
  engine --> registry 
  registry --> adapters[providers.*] 
  adapters --> cache[providers.cache + quota] 
  adapters --> ledger[providers.simulated.ledger] 
  rag --> llm 
  rag --> repos 
  mcp[mcp_server] --> services 
  repos --> dbm[db_models] 
  engine --> domain[domain.models + provenance] 
  sm --> domain
Rule: arrows only point downward. domain  imports nothing from the app; route_engine 
imports only domain  and the registry interface; nothing imports api .
15.4 API map (grouped)
Platform: /healthz , /readyz , /sessions , /sessions/me
Discovery: /locations/search , /locations/{id} , /planner/sessions[/{id}
[/messages|/requirements|/search]] , /searches/{run_id} , /options/{id}
[/legs/{seq}/alternatives|/legs/{seq}/handoff-link|/swap-leg] , 
/hotels/search
Booking: /journeys[/{id}[/travellers|/book-all|/events|/itinerary|/plan-
return]] , 
/journeys/{id}/legs/{leg_id}/(book|cancel|handoff/opened|handoff/confirm)
, /approvals/{id}[/decision]
Recovery and alerts: /recovery/{case_id}[/choose] , 
/notifications[/{id}/read]
Assistance: /assist/policy
107 / 116
Demo: /demo/scenarios[/{id}/start] , /demo/journeys/{id}/faults , 
/demo/journeys/{id}/legs/{leg_id}/disrupt , /demo/reset
Full table: §9.3. Database relationships: §7.3. Workflow diagrams: §3.2, §3.3, §6.2, §6.9. 
Folder tree: §10.
15.5 Phase checklist
P0 (Day 1) Day-0 verifications and P1–P3 decisions recorded in DECISIONS.md
P1 (Day 1) Skeleton deployed; Demo banner and mode switch; autocomplete works on 
production
P2 (Day 1–2) Multimodal ranked results with provenance, timetable rules, flexible legs 
and bus facets
P3 (Day 2–3) Journeys, workspace, kick-driven Saga runner, ledger-backed simulator, 
faults, approvals, idempotency, exclusivity
P4 (Day 3) Recovery scenarios A and B end-to-end with re-validation and leg 
replacement
P5 (Day 4) Chat, explanations, RAG, recovery wording, LLM-down fallback verified 
(core complete)
P6 (Day 4–5) DESIGN.md  approved and committed; designed UI; Rahii core poses
P7 (Day 5) Return trips, leg swap, itinerary + .ics , notifications, retention, MCP 
server, last-mile
P8 (Day 5–6) CI + five E2E journeys green; redeploy check; docs and demo script; 
cache warmed
P9 (Day 6) Contingency items as time allows
15.6 Critical risks and mitigations
Risk Impact Mitigation Fallback
Ignav lacks Indian 
domestic coverage or 
needs a card
Flight legs 
weak
Day-0 test; SerpApi 
warms demo 
corridors
Cached corridors 
only; flights 
UNAVAILABLE 
elsewhere, other 
modes still combine
108 / 116
Risk Impact Mitigation Fallback
Datameet timetable 
outdated or missing 
running days
Wrong train 
suggestions
Year badge, 
confidence 0.5, +60 
min buffer into 
flights, never 
Recommended into a 
flight, IRCTC verify 
note
Restrict trains to 
corridors checked 
manually on Day 0
Free LLM quotas 
exhausted by visitors
Chat degraded Budgets, per-session 
limits, caching, small 
prompts
Templates + form 
path
Render 
sleep/restart/deploy mid-
operation
Lost work, 
stuck states
Persist-before-
execute, startup 
recovery, heartbeats, 
process_due
User retries 
interrupted 
searches in one 
click
Neon free compute hours DB unavailable 
late in month
No idle polling; scale-
to-zero; small pool; 
/healthz  without 
DB
Reduce keep-awake 
use; check readyz
Render cold start during 
an interview
Bad first 
impression
WakeGate with Rahii; 
open the site 2 
minutes early
Recorded demo 
video; optional 
keep-awake ping
Saga complexity 
overruns Day 3
Core 
differentiator 
late
State machine + 
runner first with 
tests
Cut book-all, keep 
per-leg booking 
with full recovery
Schedule overrun (66 h 
over 6 days)
Features 
squeezed
Day checkpoints; cut 
order in §14.1
Cut SHOULD items 
in the stated order, 
never core
DESIGN.md not approved 
by Day 4
Generic-
looking UI
Proposal tab ready 
now
Swap P7 before P6
Overpass usage policy Hotel data load 
blocked
Offline, sequential, 
demo cities only
Hotels limited to 
demo cities, 
handoff elsewhere
109 / 116
Risk Impact Mitigation Fallback
Copyrighted policy text Takedown or 
licence issue
Raw copies 
gitignored; own 
summaries 
committed
Link-only policy 
answers
Prompt injection via 
policy text
Misleading 
answers
Curated corpus, 
guard, citation 
validation
Retrieval-only 
answers
15.7 Features deliberately deferred
Feature Why deferred What exists instead
Real-money booking for any 
mode
No supplier agreements Handoff, simulated and 
optional sandbox bookings
Live pan-India bus inventory No authorized public API for 
individual developers
Road estimates + handoff; 
simulated inventory in 
Demo
Live train availability, 
RAC/WL, PNR status
No legitimate free access IRCTC handoff; static 
timetable
Live hotel prices No free authorized source OSM properties + handoff; 
simulated rooms in Demo
Live delay/platform/gate 
feeds
No reliable free provider Supplier and demo 
disruption events; clear “no 
live feed” labels
Email/Telegram notifications Credential and deliverability 
work without demo value
In-app notifications
User accounts and login Friction for recruiters Anonymous sessions; 
user_id  reserved
Cab booking APIs Partnerships required, low 
value
Estimated suggestions + 
maps link
Public HTTP MCP endpoint Needs real authentication Local stdio MCP server
Google Places hotels Requires billing account OSM
110 / 116
Feature Why deferred What exists instead
International locations Scope Location model supports 
country  already
Price prediction Would be unsupported 
claims
Not planned
15.8 Architecture validation checklist
Conversational (English + Hinglish) and form-based requirement entry both work; 
clarifications only for missing essentials
Strict vs preference constraints honoured (strictness  for budget, deadline, modes)
Autocomplete handles partial names, misspellings and same-name cities with typed, 
coded entities
Bus, train and flight combinations generated with transfer hubs, buffers, flexible legs, 
overnight handling, timetable running days and city-centre egress
Return trips planned as linked journeys
Every value shows its provenance through the whole journey; simulated data only in 
Demo Mode, always labelled
Live Mode never shows simulated inventory, prices or bookings; switching modes 
never modifies existing journeys
Bus filters (AC/Non-AC, Sleeper/Seater/Semi-sleeper, mixed, berth, coach make, 
operator) driven only by present attribute values
Hotels: real property discovery separate from simulated or handoff room availability
Changing a leg re-evaluates the whole itinerary
Booking workspace books legs independently with a unified view
Saga: persisted steps, idempotency (API and step), retries, ledger-based 
reconciliation, compensation, one active Saga per journey, restart recovery
No confirmed booking cancelled without a valid, unexpired approval; recovery options 
re-validated before execution
Recovery options are deterministic; LLM only explains
Nothing critical relies on in-process timers or memory; Neon sleeps when idle
App fully usable with all LLM providers down
Gemini free tier never receives user-written text
111 / 116
RAG answers cite sources and never answer fares or availability; corpus is copyright-
safe
MCP exposes read-only tools over the same services
No PII to LLMs or logs; keys server-side only; rate limits and CSP active
Rahii reflects real application states and respects reduced motion
UI built from the approved DESIGN.md  after inspecting installed skills
Every critical feature has a phase in §14 and a test in §13.3
Runs on Vercel + Render + Neon free tiers with documented cold-start handling
16. Decisions that need your input
Five decisions remain open; each has a default that Claude Code uses if no answer is 
recorded in docs/DECISIONS.md  by the phase that needs it. Row 3 is now resolved and 
kept here for traceability; further resolved decisions and the external dependencies 
follow the table.
# Decision Options Recommended default Needed 
by
1 Names of simulated 
bus operators
(a) Fictional 
operators; (b) real 
brands such as VRL or 
IntrCity with 
simulated fares
(a) Fictional, so no fake 
inventory is attributed 
to real companies; real 
brands appear only in 
handoff links
P2
2 Demo corridors (pre-
cached flights + 
simulated buses)
Proposed: Dehradun–
Bengaluru via Delhi, 
Delhi–Mumbai, 
Bengaluru–Goa, 
Delhi–Jaipur, 
Mumbai–Pune
Those five, adjustable P0
3 Rahii animation 
technology
(a) SVG + Motion; (b) 
Rive file with the 
same state API
Resolved: (a) original 
SVG, four core poses 
first (see DESIGN.md 
proposal tab)
P6
112 / 116
# Decision Options Recommended default Needed 
by
4 Keep-awake ping for 
Render
(a) None, rely on 
WakeGate; (b) 
external uptime ping 
every 14 min during 
interview weeks
(b) only during 
interview weeks, after 
checking Render’s 
terms
P8
5 Your development OS Windows, macOS, 
Linux
Scripts written for 
cross-platform Python 
(uv run ), no shell-
specific tooling
P0
6 Separate PRD file (a) This blueprint is 
the single reference; 
(b) also generate 
docs/PRD.md  from it
(b), short, for README 
and interviews
P8
113 / 116
Resolved decisions
Decision Resolution Date
Demo Mode default ON for first-time visitors; persistent non-
dismissable banner; switchable; switching never 
modifies existing journeys or bookings; Live Mode 
never shows simulated data
13 Dec 2026
Rahii artwork source Original SVG designed from the DESIGN.md 
proposal; Claude Code draws the four core poses 
in Phase 6 after the user approves the character 
spec
13 Dec 2026
Design direction Premium commercial travel-tech look per the 
DESIGN.md proposal tab, pending user approval
13 Dec 2026
Embeddings provider Cloudflare Workers AI, 768 dimensions (model ID 
verified on Day 0)
13 Dec 2026
Render worker count One uvicorn worker 13 Dec 2026
Testing scope Full matrix in §13.3, not limited to route engine and 
Saga
13 Dec 2026
External dependencies to verify
Dependency What must be true Checked 
in
If not true
Ignav Indian domestic airlines 
covered; whether a card is 
required after 1,000 free 
requests; booking-link call 
cost
P0 SerpApi warmed corridors 
become primary
SerpApi Free plan still 250 
searches/month, 50/hour; 
Google Flights engine returns 
Indian domestic routes
P0 Cached demo corridors 
only
114 / 116
Dependency What must be true Checked 
in
If not true
Groq Free tier available without a 
card; JSON mode on chosen 
models; Zero Data Retention 
setting
P0 Cloudflare first in chains
Cloudflare 
Workers AI
10,000 Neurons/day free; 
OpenAI-compatible chat 
endpoint; a 768-dim 
embedding model
P0 Full-text-only RAG; 
OpenRouter for chat
Gemini Free tier for system-built-text 
tasks; no billing attached
P0 Groq/Cloudflare for those 
tasks
OpenRouter Free endpoints remain under 
data-collection deny
P0 Drop from chains
Datameet 
railways
Licence (CC0 on the repo), 
dataset year, running days 
present
P0 Train legs restricted to 
checked corridors
OurAirports Licence and Indian airport 
coverage
P0 Seed airports manually for 
demo corridors
Overpass / OSM Fair-use limits for a one-off 
offline pull; ODbL attribution
P1 Fewer demo cities
Neon Free plan limits (1 GB, 100 CU-
hours), vector  and pg_trgm 
extensions, branching
P0 Supabase free tier as 
alternative
Render Free web service behaviour 
(15-min sleep, 750 hours), 
Blueprint support on free plan
P1 Manual service setup
Vercel Hobby plan terms fit a 
personal portfolio project; 
preview hostname pattern for 
CORS
P1 Static export on another 
host
Bus aggregator 
links
Official, stable search URL 
patterns for handoff
P2 Link to aggregator home 
pages
115 / 116
Dependency What must be true Checked 
in
If not true
Map directions 
link
Public URL scheme for 
directions
P7 Plain address text
116 / 116