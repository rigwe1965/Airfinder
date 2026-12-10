# Changelog

All notable changes to Airfinder. Follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/). Versions use `MAJOR.MINOR.PATCH`.

## [Unreleased]

### Fixed
- The "✈ Direct" badge marked flights by African airlines, also flights with stops; it now marks nonstop flights only (#14).
- CLAUDE.md said prices are converted from USD to EUR; `locale.js` only formats them (#14).

### Changed
- **AI search understands cities worldwide** (#14). It knew 22 cities, mostly African, and read any capitalised three-letter word as an airport ("New York" became `NEW`). It now knows every city in the airport list plus local names (München, Köln, Wien, NYC, Heathrow...), accents folded; the route in any word order; airport codes only in capitals and only real ones; dates ("14 March", "24.12.", next Tuesday, in 3 weeks, "for a week" sets the return); passengers in digits or words; a budget compared as typed. Still rule-based, no model call. 55 new tests.
- A failed AI search says on the page what it understood and what is missing, instead of an alert suggesting Lagos (#14).
- **Global, not Africa-only** (#14): popular routes one per region, Europe first; the home page's "Top picks for African travelers" and "Africa Route Intelligence" and the Nigerian form examples replaced; Dortmund (DTM) added to the airports.
- **Demo sample data** (#14, #15): bookings on routes around the world, and the ten sample customers are made-up people from ten countries at made-up companies under `.example` addresses (they were Nigerian, at real companies' domains). Each booking carries its traveller's nationality. The demo customer login is `alex.morgan@meridian-group.example`.

### Added
- Tab icon (`frontend/favicon.ico`, a white plane on the Airfinder green): every first visit asked for `/favicon.ico` and got a 404 (#16).
- README, LICENSE, SECURITY.md, PR template, CI workflow and Dependabot config (project standard).
- `.env.example` now lists all 21 settings: the 12 that were missing (revenue `DEFAULT_*`, `QUOTE_ENFORCE`, mail server, `PORT`, `ALLOWED_ORIGINS`, `TRUSTED_PROXY_COUNT`, `RATELIMIT_STORAGE_URI`) are added commented out with their defaults. `backend/tests/test_env_example.py` fails when the code reads a setting that is not listed, or one is listed that the code no longer reads.

Earlier history is in the git log. The first tagged release will be `v0.1.0`.
