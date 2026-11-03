# Findings & Decisions

## Requirements
- Add third-party learning data to LinguaDE in a queryable database, with source/license/attribution provenance.
- Keep the Huawei Cloud ASR integration unchanged.
- Include legal download audio and human-scored learner German writing; do not redistribute copyrighted news audio without permission.

## Research Findings
- MERLIN (official platform): 2,286 learner texts total; German subset has 1,033 texts. Trained raters re-rated exam writing using a CEFR-aligned analytic grid; criteria include linguistic range, vocabulary, grammar accuracy, coherence/cohesion, sociolinguistic appropriateness and orthography, with statistical correction of rating tendencies. Whole data under CC BY-SA 4.0. Download page links to CLARIN Eurac repository, but repository direct download is bot-protected in web access.
- `UniversalCEFR/merlin_de` on Hugging Face is an open mirror, JSON ~1.1 MB, dataset card states CC BY-SA 4.0 and contains ~1,023 German items with CEFR labels. Need inspect schema/text quality and carry original MERLIN attribution + share-alike notice before import.
- DISKO includes TestDaF core samples scored by professional TestDaF raters but access is restricted/AAI; DISKO_WebTestDaF has 479 texts but no text-level ratings. Do not fetch without access permission.
- Deutschlandfunk audio terms explicitly prohibit copying, editing, compilation, redistribution, storage, or translation without prior written permission. Product may link to official listening pages.
- VoxPopuli German ASR set is marked CC0, ~282 hours, but raw audio remains subject to European Parliament legal notice; not news broadcasts and not good for turnkey repackaging without per-item rights review.
- Mozilla Common Voice 27 German is listed CC0 but scripted speech is ~34.82 GB; Spontaneous Speech German 5.0 is listed CC0 and ~38.71 MB. A small official spontaneous set is the best candidate if its download path and attribution/data format are confirmed. Not news.
- Existing product Tatoeba speech pack has 300 sentences, 2 entries with audio, both CC BY 4.0; current speech modules hardcode Tatoeba URL derivation and Store importer rewrites audioUrl to Tatoeba, so generic audio URL/provenance support is needed.
- Backend uses SQLAlchemy async SQLite/Postgres. Existing ORM tables cover user data, no corpus table yet. Could create `learning_assets` table and API endpoints, seed from downloaded CC-BY-SA MERLIN plus open audio manifests. Also create an offline JSON content pack for single-file mode if licensing attribution can be preserved.

## Technical Decisions
| Decision | Rationale |
|---|---|
| Keep protected news audio as official links only | Rights forbid storing/re-distribution absent written license. |
| Use MERLIN for CEFR-referenced case library; do not map labels directly to TestDaF scores | MERLIN is telc/CEFR aligned, not TestDaF scoring. |
| Add generic asset schema with per-record source, dataset license, original item id, attribution, metadata, and audio URL/storage path | Distinct item licenses and corpus provenance must survive import. |
| Preserve Huawei Cloud ASR code and configuration untouched | User explicitly said they will continue using it. |

## Issues Encountered
- Local PowerShell DNS/network request to `clarin.eurac.edu` failed with host resolution error; browser retrieval hit Anubis access denial. Need approved network-capable download path to actually fetch data.
- Project folder has no Git metadata; `git diff --stat` could not run (`not a git repository`).

## Resources
- https://www.merlin-platform.eu/C_mcorpus.php
- https://www.merlin-platform.eu/C_data.php
- https://huggingface.co/datasets/UniversalCEFR/merlin_de
- https://home.uni-leipzig.de/sprastu/en/corpora/DISKO_en/
- https://github.com/facebookresearch/voxpopuli
- https://commonvoice.mozilla.org/cnh/datasets
- https://www.deutschlandfunk.de/nutzungsbedingungen-102.html
## Latest Research Update
- HuggingFace mirror `UniversalCEFR/merlin_de` lists a 1.1 MB JSON file (license CC BY-SA 4.0); platform preview shows text, CEFR level, and license fields. Use of this repack still requires a `MERLIN`/original corpus citation and source IDs.
- Mozilla Data Collective lists Common Voice Spontaneous Speech 5.0 German as CC0-1.0 but forbids rehosting/re-sharing; excluded from product.
- VoxPopuli raw data is avoidable for now; Tatoeba recordings are filtered by the per-audio license archive.
- MERLIN rows may include letter headers/contact details. Product copies now strip address/contact lines and trailing signatures; corpus IDs and attribution are retained.
## Download Progress Update
- Downloaded the CC BY-SA 4.0 MERLIN German JSON mirror (1,096,280 bytes) from Hugging Face. Mozilla dataset card was checked: Common Voice audio license is CC0 but card separately forbids re-hosting/re-sharing, so exclude it from product package.
- Tatoeba official audio path requires the ISO-639-3 code (`deu`) and sentence ID. Downloaded two valid MP3 files after confirming ID3 headers: 8243161 and 8320468, both CC BY 4.0, contributor MisterTrouser.
- A Tatoeba URL using `de` returned 404, and `audio_id` was mistakenly tried once; correct existing app pattern should be `/sentences/deu/{sentence_id}.mp3`.
- Tatoeba API supports `has_audio=yes`, returns 32,938 German audio-backed sentence candidates and pagination; local archive contains per-audio licenses/user/audio IDs. We can expand beyond two after a filtered sample join.
- Download escalation succeeded for Hugging Face and Tatoeba; local network is now working for approved downloads.
## Dataset Scope / Decision Update
- The downloaded MERLIN German mirror contains 1,033 rows; its schema has one human CEFR level (`cefr_level`) per learner text, not the full seven-criterion rating profile. Product display and database labels describe it as human CEFR-rated, not multi-dimensional human scoring.
- Keep the raw 1.1 MB BY-SA source in ignored `.content-cache`; ship only the derived SQLite database with direct personal/contact details removed. Preserve corpus IDs and attribution under CC BY-SA 4.0.
- Tatoeba API query with `has_audio=yes` returns 500 sampled rows and joined official audio metadata yields 51 non-NC, unapproved=false, 4–18-word candidate recordings. Filter to 50 and fetch MP3 by sentence ID using ISO-639-3 `deu`.
- Product plan: separate read-only `backend/data/learning_content.sqlite` library database (writing items + audio BLOBs), independent from user progress database and compatible with SQLite or Postgres user DB deployment. Expose read APIs and audio streaming routes. Add front-end case browser and listening integration; add an official news listening link only.

## Implementation Complete (2026-10-29)
- Built `backend/data/learning_content.sqlite`: 1,032 sanitized MERLIN CEFR-rated examples and 50 CC BY 4.0 Tatoeba audio assets.
- Public FastAPI GET routes serve writing/listening metadata and individual audio blobs from a read-only, separate DB.
- The writing module exposes human-rated samples; listening adds licensed recordings, contributor attribution and item-source links. Nachrichtenleicht links externally.
- UI bundle regenerated; Huawei Cloud ASR implementation remains unchanged.
