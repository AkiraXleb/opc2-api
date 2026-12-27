# Changelog

## 2026-12-27 — User-supplied cover addresses in the Explorer

- Let each visitor enter a cover address with `${serial}`, stored only in their browser, with a link to the xlenore/ps2-covers instructions and a notice. The catalog still contains no covers.

## 2026-12-27 — Public beta with real metadata

- Add a public beta builder limited to the sources in `config/public-beta.json`, with data licences, public wording and a check that stops the build if private content remains.
- Leave out covers and image links until their permissions are confirmed. The production gate is unchanged.

## 2026-12-27 — Source opt-out and Tom-Bruise player counts

- Let creators of a source opt out: a bilingual issue form, links on the sources and removal pages, and a review procedure in `docs/RIGHTS.md`.
- Add credited Tom-Bruise player counts to the private beta where they proved reliable.

## 2026-12-27 — Wikipedia lists and stored exact-serial records in the private beta

- Add dates and developers from Wikipedia's PS2 lists (CC BY-SA 4.0) with a link to the exact page revision and an attribution notice.
- Use stored PlayStation Datacenter pages of Korean and Asian serials and Media Arts Database packages with the same product code.

## 2026-12-27 — Wikidata title facts in the private beta

- Match PS2 items to editions by unique title and add CC0 developers, dates and single-player maxima that no other record of the edition contradicts.

## 2026-12-27 — Same-serial facts in the private beta

- Add developers, release dates and player maxima read directly from the PSX Datacenter, GameDB-PS2 and GDX-X records of the same serial, using a hash-checked selection.
- Treat a publisher recorded as developer as a source error, prefer exact-serial Japanese dates, and drop GDX-only Japanese dates and "1 player" values that proved unreliable.

## 2026-12-26 — Uncorroborated facts in the private beta and portable tests

- Optionally add GDX-X and GameDB-PS2 facts without a second source to the private beta, labelled per field; known conflicts stay empty (`config/beta-options.json`). Production and the confirmed-source review are unchanged.
- Run the general tests without the private catalogue, and keep the hash-checked notices in `licenses/` under version control with unchanged bytes.
- Export correction proposals with typed values and validate them in the Explorer form.

## 2026-12-22 — Serial and market conflict review

- Verify selected edition facts against exact serial/market records, including package barcodes where available and explicit regional Wikidata statements.
- Resolve legal-name variations and corroborate release dates and recorded player maxima with source evidence.

## 2026-12-22 — Follow-up review of conflicts and ambiguous editions

- Add RCGS facts from verified unique physical package models and explicit market evidence.
- Corroborate selected conflicts using publisher statements, structured CC0 facts, bibliographic records and original player-count documentation.

## 2026-12-21 — Worldwide edition conflict review

- Resolve 317 missing metadata fields using exact PS2 edition records, structured Wikidata statements and official publisher corroboration.
- Check explicitly recorded player maxima, including network and multitap compatibility values; retain unresolved conflicts, attribution and the production gate.

## 2026-12-21 — RCGS CC0 and historical conflict review

- Add directly reviewed RCGS physical-package facts with package identifiers, local title/edition and region evidence, provenance and CC0 attribution.
- Review all retained GDX/GameDB historical conflicts, including explicit publisher/developer role mismatches; preserve unresolved alternatives and previously authorized records.

## 2026-12-21 — Corroborated GDX-X and GameDB-PS2 facts

- Add locally reviewed edition facts corroborated against exact PlayStation Datacenter records, including developers, regional release dates and recorded player maxima.
- Preserve upstream credits, GPL-3.0 terms for GameDB-derived data, selection hashes, historical conflicts and the production publication gate.

## 2026-12-21 — MADB direct package metadata

- Add locally approved Japanese PS2 package publication dates, registered player maxima and explicitly labelled development credits from MADB with RCGS provenance.
- Verify evidence hashes, package identity and source scope, preserve conflicting candidates, and include the MADB attribution notice in the private previews.
- Keep the production source policy pending and preserve the original review catalogue.

## Wikidata edition enrichment

- Apply reviewed CC0 facts to missing fields in local previews, checking exact PlayStation identifiers, platform, region and source policy.
- Support reviewed alternative console/database identifiers and retain disputed facts with a withheld status until the conflict is resolved. Verify the underlying identifier and statement snapshots before applying the overlay.
- Cross-check P7886 against Japanese physical PS2 packages, including verified nonstandard product codes and package-specific day-precision release statements.
- Preserve the original review, provenance and conflicts in private evidence snapshots.

## Media reference checks

- Add repeatable HEAD samples and resumable deduplicated batches with private caches, explicit redirects and provider rate-limit handling.
- Compare paths against public Git tree metadata, preserve incomplete-tree uncertainty and verify pending subtrees without downloading artwork.

## 2026-12-20 — Windows and local catalog verification

- Write JSON as UTF-8 bytes and validate the exact SHA-256 of v1 and v2 objects on Windows.
- Preserve denied source decisions in private previews and verify beta navigation references by manifest hash.
- Require a current manifest for beta clients and invalidate obsolete managed cache objects during synchronization.
- Add human-readable portal, API, source permissions and removal pages for generated sites.
- Emit explicit null for unknown maximum player counts in newly generated records.

## Source rights validation

- Field-level source policy, audit and private candidate generation.
- Production gate checks policy hash and third-party license notices.

## Licensing update

- This revision adopts PolyForm Noncommercial 1.0.0 for original software/documentation; required creator notice retained. Earlier grants are not revoked.

## 2.0 — repository preview

- Normalized title/edition architecture, immutable JSON objects and SHA-256 verification.
- Browser Explorer and Python client, incremental synchronization and offline metadata cache.
- Provenance, fallback media and prefilled GitHub correction proposals.
- Public demo build, read-only CI and explicit publication gate.
- Real catalog remains private pending rights review and deployment approval.

- MIT license for original code/documentation, creator attribution and optional donations section.
