# Task Plan: Download licensed German learning assets and integrate database

## Goal
Download license-compatible German audio and human-rated German writing samples, persist them with provenance in a queryable product database, and expose them in listening/writing flows without altering Huawei Cloud ASR.

## Next Step
All phases complete. Backend tests pass (11); Playwright E2E flows (tests/flow*.py) not run.

## Current Phase
Phase 5 (complete)

## Phases

### Phase 1: Requirements & Discovery
- [x] Understand user intent and rights constraints
- [x] Identify MERLIN, DISKO, German audio sources
- [x] Document research in findings.md
- **Status:** complete

### Phase 2: Planning & Structure
- [x] Choose ingest method and database schema
- [x] Define online API and offline fallback behavior
- [x] Define manageable asset size / attribution UX
- **Status:** complete

### Phase 3: Implementation
- [x] Download allowed datasets and source files
- [x] Create idempotent data importer and content database
- [x] Add API routes and frontend integration for listening and writing examples
- [x] Preserve per-record attribution and CC BY-SA notices
- **Status:** complete

### Phase 4: Build Review
- [x] Build and inspect content DB records and licenses
- [x] Confirm attribution/source display is wired in UI
- [x] Confirm Huawei Cloud ASR path remains unchanged
- [x] Regenerate standalone frontend bundle
- **Status:** complete (backend pytest run 2026-10-31: 11 passed)

### Phase 5: Delivery
- [x] Summarize included data, restrictions, files, and build review
- **Status:** complete

## Decisions Made
| Decision | Rationale |
|----------|-----------|
| Use MERLIN mirror (1,033 input rows with per-text human CEFR level; 1,032 after privacy cleanup) | CC BY-SA 4.0 and directly useful for real rated learner writing; do not claim TestDaF ratings or all seven rating dimensions in this mirror. |
| Use a separate corpus SQLite database | Keeps the public reference library independent of user progress DB and supports backend PostgreSQL deployments. |
| Include selected Tatoeba per-item CC BY audio in the database | Verified individual source license and direct German source recordings. |
| Link to DLF/Nachrichtenleicht without copying | Public-radio terms prohibit downloading/rehosting without written permission. |
| Do not add Common Voice spontaneous clips | The dataset page forbids rehosting/re-sharing despite its CC0 license. |
| Do not change Huawei Cloud speech adapter | User explicitly requires preserving it. |

## Errors Encountered
| Error | Resolution |
|-------|------------|
| `clarin.eurac.edu` DNS unavailable and web reader encountered Anubis | Used a CC BY-SA Hugging Face mirror. |
| `git diff --stat` failed because workspace has no `.git` repository | Direct file inspection only. |
| `/api/content/writing|listening` used `ORDER BY RANDOM() ... OFFSET`, so paging was unstable | Removed `offset` (frontend never used it); endpoints are documented random samples. Added tests/test_content_api.py. |
| Tatoeba URL tried with `de` or audio_id | Verified correct source pattern is ISO-639-3 language plus sentence ID, `deu/{sentence_id}.mp3`; valid MP3s now downloaded. |
