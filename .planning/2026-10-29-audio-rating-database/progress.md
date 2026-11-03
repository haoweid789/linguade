# Progress Log

## Session: 2026-10-29

### Current Status
- **Phase:** 2 - Planning & Structure
- **Started:** 2026-10-29

### Actions Taken
- Confirmed dataset rights: DLF redistribution requires written permission; MERLIN CC BY-SA 4.0 with trained CEFR re-ratings; Common Voice German CC0; VoxPopuli subject to European Parliament notice.
- Examined current local speech pack: 300 records, only 2 with audio (CC BY 4.0).
- Inspected product architecture: SQLAlchemy backend database, frontend hardcoded Tatoeba audio URL handling.
- Created `docs/open-audio-and-human-rated-samples.md` research memo.
- Created project-specific planning files.

### Test Results
| Test | Expected | Actual | Status |
|------|----------|--------|--------|
| Current content pack metadata | Count and licensed audio count | 300 items / 2 audio items / CC BY 4.0 | pass |
| Workspace Git status | Find existing diff state | No Git repository at project root | unavailable |

### Errors
| Error | Resolution |
|-------|------------|
| Direct local DNS to MERLIN CLARIN repository failed | Use an accessible CC BY-SA mirror if verifiable; ask for escalated network access. |
### Download & Research Updates
- Downloaded MERLIN German JSON mirror to ignored `.content-cache/merlin/merlin-de.json` (1,096,280 bytes, 1,033 records).
- Common Voice spontaneous German is CC0, but its dataset card forbids rehosting/re-sharing; excluded.
- Downloaded 50 Tatoeba CC BY 4.0 MP3s and stored them as BLOBs in the content SQLite database.
- Tatoeba audio URL uses 3-letter `deu` and sentence ID; the importer preserves per-item source, speaker and license.
- Confirmed Tatoeba API `has_audio=yes`; local license archive was joined before selecting 50 non-NC/non-ND recordings.

### Implementation Update
- Built `backend/data/learning_content.sqlite` with 1,032 human CEFR-rated MERLIN writing examples and 50 licensed audio items; direct address/contact details and letter signatures are removed from app copies.
- Added public GET API routes for writing/listening assets and per-item audio streaming. It uses a separate read-only SQLite file; user progress database is unchanged.
- Added the writing page sample browser and listening additions/attribution; added official Nachrichtenleicht listening link, with newsroom audio kept on the source site.
- Regenerated `dist/index.html`. Huawei Cloud ASR adapter files were not changed.
- Database review reports SQLite integrity `ok`; Huawei Cloud ASR source paths remain present and unchanged.
