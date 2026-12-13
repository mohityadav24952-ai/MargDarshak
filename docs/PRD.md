# PRD (short): MargDarshak

**Problem.** Indian multimodal trips (bus to a hub, then a flight or train, then a hotel) are planned across 4–5 apps. Nothing checks whether the connections are feasible, or helps when one leg fails after another is already paid for.

**Users.**
- Travellers from tier-2/3 cities to metros.
- Reviewers or interviewers evaluating an agentic system.

**Goals.**
- Find feasible multimodal routes with honest data labels.
- Book or hand off leg by leg in a safe order.
- When a leg fails, propose recovery options and execute the chosen one with explicit consent for anything that costs money.

**Non-goals (v1).**
- Real payments.
- Scraping.
- Booking trains directly (IRCTC handoff only).
- Cab booking.
- Native apps.

**Success criteria.**
- Dehradun → Bengaluru in Demo Mode gives at least 3 ranked options.
- Live Mode never shows simulated data.
- The demo scenarios recover end to end.
- No unlabelled value appears anywhere.
- The app survives a sleep or redeploy mid-booking without a double booking.

**Constraints.** Free tiers only, legitimate data access only, privacy: no traveller PII ever reaches an LLM. See `CLAUDE.md`.
