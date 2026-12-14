# LLM provider strategy

How MargDarshak uses AI providers, what happens when one fails, and which providers are worth an account.
Facts about providers come from their official pages, read on **2026-12-14** (links below). Free tiers
change often, so re-check the linked page before relying on a number. Anything not stated on an official page
is marked *unverified*.

## 1. What the AI does (and doesn't do)

AI is an **optional layer**. Route generation, feasibility, prices, ranking, booking state, Saga and recovery are
deterministic code (CLAUDE.md rule 4). Every AI task has a tested non-AI fallback, so **the whole app works with
no keys at all** (`LLM_DISABLED=true`, or simply no keys).

| Task (`backend/app/agents/llm/router.py`) | Input has user-written text? | Provider order |
|---|---|---|
| `classify_intent`, `extract_requirements` (chat) | yes | Groq → Cloudflare → OpenRouter |
| `rag_answer` (policy assistant) | yes | Groq → Cloudflare → OpenRouter |
| `answer_about_results` (questions about shown options; read-only tool loop) | yes | Groq (tools) → deterministic answer; Cloudflare and OpenRouter skipped for tools (D-022) |
| `ask_clarification`, `explain_results` | no (system-built text) | Groq → Cloudflare → Gemini |
| `draft_recommendation` | no | Gemini → Groq → Cloudflare |
| Embeddings (policy search) | scrubbed question | Cloudflare Workers AI only; else full-text search |

**Privacy rules in code:**
- Text a user typed never goes to Gemini. Google's pricing page says free-tier content is "used to improve our products". This rule is enforced by `chain_for()` and tested.
- No traveller names, phones, emails or ID numbers go to any LLM.
- OpenRouter requests carry `provider.data_collection = "deny"`: "use only providers which do not collect user data".
- Logs hold metadata only (provider, model, latency, token counts), never prompts, responses or keys.

## 2. Reliability behaviour (implemented and tested)

| Requirement | How |
|---|---|
| Fallback on outage / rate limit / quota | Each task walks its provider chain; a failure moves to the next provider. If all fail, the caller uses its deterministic fallback (`AllProvidersFailed`). |
| Exponential backoff | A failing provider's circuit opens for 60 s, then 120, 240… up to 15 min per consecutive failure. It respects `Retry-After` on 429 and resets on the first success. |
| Invalid or revoked key | 401/403 → `LLMAuthError`: the provider is parked for 1 hour (not retried every minute), one `llm_auth_failed` warning is logged (no key), and `/healthz` shows `auth_failed`. |
| Timeouts and no endless retries | Per-task timeout (10–15 s) and a 25 s total budget per task. Each provider is tried at most once per request. |
| Quota tracking | Per-provider daily call caps are counted in the `usage_counters` table before sending (`LLM_DAILY_BUDGETS_JSON`, default `DEV_LLM_DAILY_CAP`=100 each). |
| Disable one provider | Set its daily budget to 0, e.g. `LLM_DAILY_BUDGETS_JSON={"groq":100,"cloudflare":100,"gemini":0,"openrouter":100}`. That skips it with no DB query. Or leave its key empty. `LLM_DISABLED=true` turns off all of them. |
| Configurable models | `LLM_MODELS_JSON` overrides per provider: only the providers listed change (D-021). |
| Daily token caps | `LLM_DAILY_TOKEN_BUDGETS_JSON` (defaults groq 150k, cloudflare 100k, gemini 100k, openrouter 50k tokens/day, below the free limits), checked before every call next to the call caps (D-022). |
| Strict schemas | Groq gpt-oss gets `json_schema` + `strict: true` for JSON tasks; a 400 retries once in JSON mode; Pydantic validates every reply (D-022). |
| Tool loop | ≤3 rounds, ≤3 calls per round, results ≤4,000 chars, final round `tool_choice: none`; answers must quote only numbers the tools returned, else a deterministic answer (D-022). |
| Reasoning models | Groq/Cloudflare gpt-oss and Gemini 3+ get 1,024 extra output tokens for thinking; Groq is sent `reasoning_effort: low` + `include_reasoning: false`, Gemini `reasoning_effort: low`. Cloudflare documents no effort field, so none is sent. An empty answer counts as a failure and moves to the next provider (D-021). |
| Health | `GET /api/v1/healthz` → `llm`: `ready`, `no_key`, `disabled`, `backing_off (Ns)` or `auth_failed (retry in Ns)` per provider. |
| Caching | Identical requests are cached for 24 h (`provider_cache`). |

Tests: `backend/tests/unit/agents/test_router.py` (privacy routing, fallback, circuit, backoff, auth errors, budgets, cache, JSON validation, OpenRouter privacy flag).

## 3. Provider by provider

### Groq: primary (recommended)
- **Why:** OpenAI-compatible, fast, no card needed for the free plan (*unverified on the official page; based on the console signup flow*).
- **Limits** (<https://console.groq.com/docs/rate-limits>): "Rate limits apply at the organization level". The table on the page (it is ambiguous whether it shows the Free or the Developer plan) lists e.g. `openai/gpt-oss-120b` and `qwen/qwen3.8-27b` at 10 RPM / 100 requests per day / 8K tokens per minute / 200K tokens per day. Check **your** limits in the console under **Settings → Limits**.
- **Models** (<https://console.groq.com/docs/models>): production models include `openai/gpt-oss-120b`, `openai/gpt-oss-20b`, `llama-3.3-70b-versatile`, `llama-3.1-8b-instant`. **Qwen is available on Groq** as a *preview* model (`qwen/qwen3.8-27b`); Groq says preview models "should not be used in production environments".
- **Default in code (changed 2026-12-14, D-018):** `openai/gpt-oss-120b` (default) and `openai/gpt-oss-20b` (small). These are production models that appear in the published limits table; the Llama models do not appear there.

### Cloudflare Workers AI: second, and the only embeddings provider
- **Free allowance** (<https://developers.cloudflare.com/workers-ai/platform/pricing/>): "10,000 Neurons per day at no charge", resetting "daily at 00:00 UTC". On the free plan, going over makes "further operations … fail with an error". No surprise bill without upgrading to Workers Paid.
- **Models:** chat `@cf/openai/gpt-oss-120b` (default since D-021: function calling, 128K context; about 66 Neurons for a 1,000-in/500-out request, so roughly 150 such requests a day); embeddings `@cf/baai/bge-base-en-v1.5` (768-dim, matches the schema).

### Google Gemini (AI Studio API): third, system-built text only
- **Consumer subscriptions vs API:** your Gemini **Pro** and **Plus** subscriptions are for the Gemini app. The **Gemini API** is billed per Google Cloud project by API usage tier ("Rate limits are tied to your billing account's usage tier"). Nothing on Google's API pages ties API quota to an app subscription, so a subscription does not increase API limits.
- **Quota is per project:** "Rate limits are applied per project, not per API key." Extra keys in the same project add nothing.
- **Three accounts:** each account *can* create its own project and key. Using several accounts or projects just to multiply free quota is quota evasion; **don't rotate accounts.** Recommendation: **one** key from **one** account (any of the three; the free one is enough). Paid tiers come with a billing account; MargDarshak does not need them.
- **Free models** (<https://aistudio.google.com/docs/pricing>, Standard tab): "Free of charge" for Gemini 3.8 Flash, 3.6 Flash and 4 Hydrogen. Gemini 4 Carbon, Neon and Argon are not free. Free-tier content "used to improve our products", hence the no-user-text rule. Exact free RPM/RPD are shown in AI Studio, not on the docs page.
- **Default in code (changed 2026-12-14, D-018):** `gemini-3.6-flash`. The previous default `gemini-2.0-flash` is listed as "(Shut down)" on <https://aistudio.google.com/docs/models>.
- India availability of the free tier: not stated on the pages read. AI Studio tells you on key creation if your region is unsupported.

### OpenRouter: last-resort fallback
- **Free models** (<https://openrouter.ai/docs/api-reference/limits>): models whose ID ends in `:free` get 20 requests/minute and **50/day** with less than 10 credits ever purchased, or **1,000/day** after buying ≥10 credits once. "Making additional accounts or API keys will not affect your rate limits."
- **Only genuinely free models:** use IDs ending in `:free`, or filter **Models → Pricing: Free** on openrouter.ai. Availability of free models changes without notice. **No default model (D-021):** the old default `meta-llama/llama-3.3-70b-instruct:free` was no longer on the free list on 2026-12-14, so OpenRouter stays off (`no_model` in `/readyz`) until you set a model you have checked in `LLM_MODELS_JSON`.
- **Privacy:** because the code sends `data_collection: deny`, a free model whose only endpoints collect data has nothing to route to. That shows up as a failed call, and the router falls through. Also set **Settings → Privacy** to not allow training.

### Alibaba Cloud Model Studio (Qwen): not integrated, not recommended now
- Free quota (<https://www.alibabacloud.com/help/en/model-studio/new-free-quota>): "Only models in the Singapore region are entitled to free quotas", typically 1M tokens per model, "valid for 90 days". This is a **trial, not a recurring free tier**. Many popular models (`qwen-plus`, `qwen-max`, `qwen-turbo`, `qwen3-max`…) are listed as having their new-user free quota removed. Calls are billed after the quota unless "Free Quota Only" is on.
- Endpoint (Singapore, OpenAI-compatible): `https://{WorkspaceId}.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1`; "API keys are bound to regions".
- **Verdict:** a 90-day trial with billing after it doesn't fit "free tiers only" (CLAUDE.md rule 10). Qwen is already reachable through Groq (preview). Adding it would be a provider change; ask before doing so.

### SambaNova Cloud: not recommended
- <https://docs.sambanova.ai/docs/en/models/rate-limits>: Free tier applies "when there is no payment method linked", at **20 requests per day** per model (e.g. `gpt-oss-120b`), and "All SambaCloud models are Preview models ... should not be used in production." Too small to be useful as a fallback.

### xAI Grok: not recommended
- <https://docs.grok.com/docs/key-information/billing>: billing is prepaid credits or invoiced billing; no free API allowance is stated, and with the default $0 invoiced limit "API requests will be automatically rejected once your prepaid credits are depleted". Free Grok chat access is not free API access. It would be a **paid** service (ask first; rule 10).

### Other providers
None added. The four integrated providers plus Qwen-via-Groq already give three independent free fallbacks, and the brief asked not to add providers just to increase the count.

## 4. Recommended setup (priority order)

1. **Groq**: create first. It covers every task.
2. **Cloudflare Workers AI**: second chat fallback, and it switches on semantic policy search.
3. **Gemini**: one key, used only for system-built explanations.
4. **OpenRouter**: optional last resort.

With just Groq + Cloudflare, every AI feature works and has a fallback. After adding keys, run the **manual,
quota-spending** check once: `cd backend && uv run python scripts/verify_llm_providers.py` (one tiny synthetic
prompt per provider plus one embedding; no user data).
