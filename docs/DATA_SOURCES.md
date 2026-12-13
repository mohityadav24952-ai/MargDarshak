# Data sources

| Source | Used for | Licence / attribution | Provenance label | Limits |
|---|---|---|---|---|
| Datameet Indian Railways (github.com/datameet/railways), snapshot 2016-08-08 | stations, trains, stops | CC0 | schedule STATIC "Timetable snapshot (2016)", price ESTIMATED, availability UNAVAILABLE, booking HANDOFF (IRCTC) | No running days; timings may be outdated |
| OurAirports (ourairports.com/data) | Indian airports with scheduled service | Public domain | STATIC | — |
| OpenStreetMap via Overpass (demo cities only) | hotel properties | © OpenStreetMap contributors, ODbL | property STATIC; price/availability UNAVAILABLE (Live) | Offline one-off pull |
| Ignav | flight search | Commercial API, free 1,000 lifetime requests | LIVE / CACHED | caps 900 lifetime, 30/day |
| SerpApi Google Flights | flight cache warming, gap-filler | Commercial API, free 250/month | LIVE / CACHED | caps 200/month, 40/hour |
| Simulated adapters (sim_bus, sim_rooms, sim_supplier) | Demo Mode only | own code; fictional operators | SIMULATED | never in Live Mode |
| Road estimates | flexible bus legs | computed (haversine × 1.4, 45 km/h, ₹1.2–2.4/km) | ESTIMATED | — |
