# DEMO_SCRIPT.md: a 5-minute walkthrough

Preconditions:
- The backend is deployed and awake. Open `/api/v1/healthz` a minute before you start.
- The Supabase project is not paused.
- `warm_flight_cache.py` has run in the last 7 days, so demo corridors have CACHED flight prices.

1. **Landing (Demo Mode).** Point out the persistent hatched Demo banner and Rahii. Type into the chat box: “kal Dehradun se Bengaluru, 2 log, 8k ke andar”. Requirements fill in (the Hinglish parser works even with every LLM down) and the search starts.
2. **Results.** The source list fills with provenance chips. Route cards show the time-scaled journey strip and labels: Recommended, Cheapest, Fastest. Then show:
   - a Train card labelled “Timetable snapshot (2016)” with estimated fare ranges;
   - the separate, hatched group “Demo inventory, not real buses”.
3. **Option detail.** Show the leg timeline with buffer margins, bus alternatives with facet filters (AC, sleeper), the last-mile cab suggestion (Estimate) and hotels near arrival.
4. **Live Mode contrast.** Switch modes (confirmation dialog) and repeat the search. There are no Simulation badges; bus, hotel and train legs show “Book on site” (trains hand off to IRCTC).
5. **Demo centre → “Bus sells out after the flight is booked”.** The flight books with the label “Demo booking, no ticket issued” and the bus fails. The journey goes to Recovery needed and Rahii turns concerned.
6. **Recovery board.** Options appear with cost delta, arrival change, risk and the recommended option. Choose one: rebooking runs as a Saga, the old leg is shown as Replaced, and Rahii is relieved.
7. **Cancellation with approval.** Cancel a confirmed leg. The approval dialog lists the exact action, the fee per leg (“depends on the supplier” when the fare rules are unknown, never guessed) and an expiry countdown. Approve it, then show the event timeline.
8. **Policy assistant.** Ask “Tatkal ticket cancel karne par refund milega?”. The answer comes with citations; if every LLM is unavailable, the cited passages are shown instead.
9. **Itinerary.** Download the .ics: event titles start with “[Demo]” and descriptions carry provenance.
10. **Engineering close (optional).**
    - Show `DECISIONS.md`.
    - Show the CLAUDE.md rules.
    - Mention the MCP server in Claude Desktop with its read-only tools.

Fallback: if the backend is cold-starting, the WakeGate shows Rahii “waking up” for up to 90 s. Keep the recorded video ready.
