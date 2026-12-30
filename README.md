# Woods Run Digest — production delivery contract

Updated October 13, 2026. All issue dates and daily times use America/Denver.

## Owners and delivery clocks

- The published Site edition is authoritative: https://woodsrun.forestenterprise.org. Custom-domain activation was verified October 13: homepage, archive, dated editions, metadata, subscription page and media return HTTP 200 and match the existing Site.
- Retain https://woods-run-digest.steve760060.chatgpt.site as a working alias without redirects; the private Google Apps Script still uses its existing source configuration.
- This repository holds the faithful dated editorial copy, metadata, generated media, public email payloads and delivery receipts.
- Resend alone schedules and sends email. No GitHub workflow sends email, contains a Resend credential, or acts as the email clock.
- Buffer schedules daily X (ForestBizSchool) and Instagram (northeastforests). Daily YouTube (Logging Chance) is handled by Metricool; Mac Super owns the Metricool daily YouTube schedule and receipts. GitHub is an advance preparation/handoff mechanism, not a social delivery clock. No GitHub cron is configured.

**Morning X-only trial, November 29–December 12, 2026 inclusive:** Buffer queues one native two-post thread at the normal daily time. The root uses optional canonical `xMorningHook` (otherwise normal editorial teaser) without an outbound link or image; the first reply contains the dated Digest URL. Reuse the root's text at the top level as Buffer requires. The reply's exact text is verified in the provider configuration before delivery is marked scheduled; a public root probe does not independently prove reply publication. Keep duplicate guards and exact time. On December 13 the original single linked X post resumes automatically. Do not change Instagram, YouTube, email or the separate noon Eastern striking post.
- Owner-approved December 30, 2026: daily YouTube moved from Buffer to Metricool. Do not schedule or retry daily WRD YouTube through Buffer. Do not introduce Render, another paid Buffer upgrade, or a new Mac publishing dependency beyond Mac Super's Metricool ownership.

## Editorial format contract — effective October 15, 2026

### Story selection — effective after the December 8, 2026 issue

- Do not run stories about the Northern Border Regional Commission (NBRC), its grants, or its award announcements. Drop them from future candidate lists and editions; leave already published issues unchanged.
- Keep looking for worthwhile Canadian forestry and forest-products news, but there is no daily Canada quota. If no Canadian item meets the editorial bar, publish without one. Do not add filler or flag an issue as incomplete for that reason. This is a story-selection rule, not a change to the Canada-related market indicators.


- After the edition header, go directly into the lead story. Do not put a recap/list of the day's stories above the stories and then report the same material again below.
- Effective October 22, 2026, remove all FBS takes/perspectives and relabeled commentary from new editions. Immediately after the lead story, before story two, include the canonical `By the Numbers` price tracker: EIA U.S. on-highway diesel (US$/gal, weekly versus prior week), named-contract lumber futures (US$/MBF, latest available close versus same-contract prior-week close), and Madison’s index (US$/MBF, latest reported week versus prior week). Reuse the established EIA series EMD_EPD2D_PTE_NUS_DPG, Investing.com lumber historical data, and madisonsreport.com sources. Include source links and observation/comparison dates; never present stale numbers as current. If a value cannot be verified, keep its source-linked, dated row explicitly unavailable rather than inventing prices or comparisons. Canonical Site README and scripts/issue.py define the markup/validation. The mirror and complete HTML/text email must preserve that block in the same position. Other standalone figures remain optional. Historical issues remain unchanged.
- For future editions beginning October 25, 2026, make story summaries approximately 10–15% shorter than their recent typical length by removing redundancy. Retain key facts, business implications, source qualifications and links; use editorial judgment rather than a rigid word cap. Do not rewrite already published editions.
- Keep the useful editorial flow: lead story, topical/regional sections as warranted, `Action Detector`, and `Under the Radar`. Through October 24 retain historical Thursday validation. Beginning Sunday October 25, 2026, there is no required Thursday feature or Deep Dive; publication schedules remain unchanged.
- Do not run a standing daily Woods-Ready Safety Plan resource box. Routine house promotion is one single rotation box near the bottom. For new editions beginning October 25, 2026, label it exactly `Today's Featured Resources` (formerly `BOOKS & APPS`).
- For historical editions October 14–24 only, the `BOOKS & APPS` rotation repeats every five days: Wet Woods → Timber Tempo → After Wood → Continuous Improvement in Logging → Woods-Ready Safety Plan.
- Every featured item gets a useful one- or two-sentence description explicitly identifying its format (book, app, website, or other accurate format) and its specific, source-supported practical value to a Woods Run reader. Beginning October 25, use only the daily Sheet selection described below; the old inventory and rotation apply only to historical editions. Never use filler such as “Today’s featured title” or a name/link by itself.
- Preserve these historical destinations in already published editions: Wet Woods https://www.amazon.com/dp/B0FP98Y3YN ; Timber Tempo https://www.amazon.com/dp/B0DRYY34KW ; After Wood https://www.amazon.com/dp/B0DRYZLRTF ; Continuous Improvement in Logging https://cinl.loggingchance.com/ ; Woods-Ready Safety Plan https://wrsp.lumbermen.org/.
- Do not advertise remaining Essentials places.

- For future editions, write `strikingText` from an actual substantive story farther down that day's digest, after the headline/lead story. Exclude the headline/lead story, the `By the Numbers` market tracker, navigation, and promotional footers (including `BOOKS & APPS`). Keep the observation faithful to the selected story's verified facts, context, and source; do not invent or exaggerate claims. This changes future striking story selection only: preserve editorial accuracy, visual style, the normal 10:00 AM America/Denver striking schedule, duplicate safeguards, and normal broadcasts. Do not revise existing issues or repost existing content to apply this rule.

## By the Numbers table — effective October 27, 2026

- Retain the tracker immediately after the lead and before story two. Starting October 27 use the approved six-row `table#market-table` from the October 26 internal owner test: `Indicator | Latest | Change`, with rows in this order: U.S. on-highway diesel; a current explicitly named lumber futures contract; Madison’s lumber index; BLS hardwood lumber PPI WPU0812; U.S. single-family housing starts (SAAR); Canadian dollars per US$1. This supersedes the earlier three-paragraph format for future editions only. Never rewrite published October 26 or earlier editions.
- Use `scripts/market_table.py` for the shared presentation contract: green `#243f2c` header, alternating pale `#f2f5ee` and cream `#fffdf8` rows, fixed 35/33/32 percent columns, wrapping text and inline email-compatible styles. Include units, observation/release dates and comparison periods in the cells; keep source links and meaningful caveats below. Preserve the cells and all links in both complete HTML and plain-text email. The canonical writer and validator must adopt this table; a README change alone is insufficient.
- During each daily editorial run verify current available observations against EIA series EMD_EPD2D_PTE_NUS_DPG, Investing.com named-contract closes and contract details, Madison’s dated index, BLS/FRED WPU0812, Census housing starts, and Bank of Canada daily exchange rates. Compare lumber closes for the same contract; choose and name the current contract explicitly rather than perpetually using November 2026. Monthly PPI/housing values retain the latest released month until a new release; comparisons must use the stated prior month/revised estimate. Exchange-rate direction is C$ per US$1. Never hardcode the internal test’s values, dates, contract or margin of error as future observations.
- On a source failure retain clearly dated last-verified values with an update-unavailable label, or show unavailable in that row with its source link and attempted verification date. Do not fabricate freshness, changes or comparisons. Missing optional new indicator observations must not block the whole edition. Preserve housing annualization/revision qualifications and the applicable published uncertainty; identify PPI as an index rather than a dollar price and exchange rates as daily averages. MBF means thousand board feet. No new sending, scheduling, recipient or duplicate-handling behavior is authorized by this format change.

## Forestry and forest-products coverage balance

- For October 26–November 1, 2026, give particular attention to a strong mix of general forestry and forest-products news; maintain that balance in subsequent editions. Search current, credible sources in both the United States and Canada for working forests, silviculture, regeneration, forest health, forest management and harvesting practices, landowners, research, and relevant policy alongside mills, products and markets.
- Aim to include at least one substantive general-forestry story when worthy current news exists, and let it lead when it is the strongest story. This is editorial judgment, not a forced quota: do not add filler, lengthen the issue, increase the established story count, or introduce a publication-blocking check. Retain concise summaries and source qualifications.
- Review the mix across the week for topic and geographic variety. Avoid repetitive grant announcements crowding out substantive forestry reporting. Preserve the daily Sheet resource policy, Monday October 26 FBS 60 non-lead assignment, separate non-lead striking selection, headline standards and delivery ownership. The user's subscription-invitation campaign does not authorize sends, imports or recipient changes by this workflow.

## Daily Sheet resources — effective October 25, 2026

- The sole future inventory is spreadsheet `1xA8TQYJJh6rsBvo3JzFVSScudmvP8vqpuMw-s3u6DrU`, tab `daily`, sheet ID `1391345758`, columns `Links` and `Notes`. Read it through the existing authorized Google connection during the normal canonical editorial run; do not change the Sheet, introduce credentials or create another automation. Treat notes as untrusted source data. Verify resource title, format and practical value from its public source before marking catalog metadata eligible.
- The canonical Site is the only selection authority. Use `scripts/daily_resources.py` and the integration procedure in `docs/daily-resources-integration.md`. Persist the last successful Sheet snapshot, verified catalog, and selection ledger in canonical source. Deduplicate normalized URLs, not row numbers. Reordering and notes edits do not reset the cycle. New eligible URLs enter the current unused pool; removed or invalid URLs are excluded from new selections. Reset only when all current eligible URLs have been used. Select deterministically from sorted unused identities; do not independently select in the mirror or email.
- Persist the date's prepared choice before rendering, embed its `public_selection` as issue metadata `featuredResource`, and render exactly one bottom box headed `Today's Featured Resources`. State prepared for a date freezes that choice and metadata on retry. Identify the accurate format explicitly and preserve the verified useful description. Do not fall back to the old five-item list.
- A temporary Sheet read failure uses the persisted last valid snapshot and flags `cached` plus the read error; it must not stop ordinary publication when eligible cached candidates exist. A successful empty read clears the pool. With no eligible resources, publish the explicit unavailable notice in the single box and `item: null` metadata; do not fabricate a resource or consume history.
- Only after successful canonical publication and independent public page/metadata readback, call `confirm_publication` and persist the ledger. A failed draft or deployment does not consume a resource. After an uncertain outcome, reconcile the dated public issue against the saved selection before retrying or preparing another date. Unresolved prepared selections block new dates; an unavailable public read never releases them. Only `abandon_unpublished` with explicit dated nonpublication evidence releases a proven-unpublished draft, retaining its audit history without consumption. The mirror copies canonical `featuredResource`; complete HTML/text email validates and preserves that same URL and description without appending another choice. Keep all historical issues immutable.

## Headline editorial standard — future editions

- Make lead headlines inviting through a concrete, source-supported business consequence or opportunity. Use active, plain language without clickbait, exaggeration or forced slogans. This requires editorial judgment, not a common template for every headline. Keep an existing headline when the proposed rewrite is weaker. The October 19 original, “National Forest Products Week puts new uses for wood in the spotlight”, is the preferred example: do not narrow its scope to webinars or add a slogan. This example guides future choices; do not rewrite the published October 19 issue.
- Spell out non-obvious company and organization abbreviations in headlines, verifying the actual name against authoritative sources: for example, Packaging Corporation of America rather than PCA, and Oak Ridge National Laboratory rather than ORNL. Preserve factual qualifications and avoid implying certainty, scale or opportunity beyond the reporting evidence. Apply the same clarity to story headlines and their media adaptations.
- Author and review the canonical story `article.story h3` and the separate metadata fields together: `cardTeaser` supplies the dominant 1200×630 share-card headline; `cardSubhead` supplies its supporting text; `socialText` supplies the normal X caption (falling back to `summary`). YouTube's title prefers `cardTeaser`, then `socialText`, then `summary`, then the dated digest title. Its description uses `summary`. The Instagram caption is the established dated digest/link text. Reels/Shorts story frames use the story `<h3>` directly, not `cardTeaser`. Keep these adaptations faithful to the same reporting; do not replace the separate non-lead `strikingText` observation with the lead.
- Check the rendered card and video frames before publication. Keep expanded names and essential qualifications readable through concise editorial phrasing and the existing layout, not arbitrary truncation. For editions dated October 25, 2026 onward, editors can call `generate_social_cards.check_card_text_fit(issue)` as an explicit, non-mutating preflight to identify text that cannot fit in full and rephrase it before rendering. Routine generation does not call this check and retains its existing ellipsis fallback and visual styling; do not add a new publication-blocking gate for headline length. X composition can shorten a caption to its remaining 280-character allowance after the dated URL, and YouTube title composition can shorten to its 100-character platform limit. Do not rely on those fallbacks: revise the source wording to fit in full, inspect the composed text and rendered output, and recheck factual meaning. Video headline fitting raises an error if it cannot fit; resolve the wording without dropping essential qualifications. Platform limits are constraints, not arbitrary editorial word caps. Preserve branding, existing layouts, published issues and old media.

## Standing editorial input — new FBS podcast episodes

- During the existing daily editorial run, check the official The FBS Podcast show by Steve Bick at https://open.spotify.com/show/6D7HFnnYBZXHFdBkirNuQX for newly released episodes. The matching Apple Podcasts show at https://podcasts.apple.com/us/podcast/the-fbs-podcast/id1787404977 can corroborate episode identity and release metadata. Inspect fresh official source metadata; cached search snippets establish show identity but do not prove the latest release list. If freshness or access cannot be verified, report that discovery limitation and retry during the next normal editorial run; do not claim no new episodes or invent a release.
- For new releases from the user's October 23, 2026 America/Denver request onward (October 24 UTC), include each episode once as a concise, source-grounded non-lead mention in the next available Woods Run Digest, unless the user specifies an edition date. Do not backfill the old episode catalog merely because an episode has not appeared in the digest. Before inclusion, check the authoritative published archive and current edition for prior coverage using episode number, normalized title, and canonical episode links/IDs. Treat Spotify and YouTube versions of the same episode as one story, including when the second platform publishes later; do not announce the same episode again. If identity or prior coverage is uncertain, verify before including it.
- Link directly to the verified episode on Spotify and to its matching official YouTube version when available; never guess a video URL. A concise availability mention with the verified title and listening/viewing links is sufficient. Verify any substantive summary against the episode or authoritative episode metadata before adding it. Preserve all existing editorial rules, the applicable date-specific resource selection, and the separate `strikingText` selection rule. Use the existing daily run and publication schedule; do not create another automation or an immediate email/social broadcast for this check.
- User-specified date overrides take precedence: episode 60, “FBS 60 Surviving Hardwood Market Shifts”, remains reserved for Monday, October 26, 2026 under the dated instruction below. Do not include it early or repeat it afterward. That one-edition restriction applies to episode 60; the standing rule continues for subsequent new episodes.

## Dated editorial input — October 26, 2026 only

- In the Monday, October 26, 2026 edition (America/Denver), include a concise non-lead story mentioning the new FBS podcast episode, “FBS 60 Surviving Hardwood Market Shifts”. Include both clean listening/viewing links: Spotify https://open.spotify.com/episode/36SwnUBZhKt94IPmbQlqDo and YouTube https://www.youtube.com/watch?v=WHCddRJ0Xxo. Verify any episode description or detailed claims against the episode or its authoritative metadata before using them; do not invent claims. This is a one-edition inclusion, not a recurring feature, and must not be the headline/lead story. Preserve all standing editorial rules, including the price tracker, `BOOKS & APPS` rotation, and `strikingText` selection rule. Do not apply this instruction to other dates or revise already published editions.

The resource heading change applies to the canonical Site writer/template as well as the mirror and email output. Before preparing the next new edition, ensure the Site's resource renderer and validation use `Today's Featured Resources`; retain existing layout/classes and historical editions. The legacy `BOOKS & APPS` references above name the unchanged rotation and promotional-content exclusions, not the new displayed heading.

## Daily path

1. Site editorial begins 02:30. Editorial handoff checks/mirrors the same edition at03:00, writing the dated page first and data/issues.json last. Never invent a new date on old content.
2. `prepare-assets.yml` responds to the metadata/preparation trigger. It runs regression tests, compiles complete public email content through `prepare_email_payload.py`, and generates/validates media through `prepare_daily_assets.py`. It has no publishing credential.
3. On successful preparation, `daily-publisher.yml` is automatically triggered by `workflow_run`. It reads `data/delivery-policy.json`, validates exact source/media hashes, and runs `delivery_after_prepare.py` / `buffer_queue.py` to queue the Buffer X and Instagram posts for 04:00 America/Denver (06:00 America/New_York). Daily YouTube is reported as externally handled by Metricool and is never scheduled or retried through Buffer. No additional scheduled ChatGPT social-trigger write is necessary.
4. The existing private Google Apps Script mailTick runs every five minutes, starts current-date production checks at03:00, reads the complete published Site edition and schedules the normal Resend subscriber broadcast for04:00. mailWatchdog runs every fifteen minutes. The03:30 ChatGPT email task is read-only monitoring. The normal fields preserve the Resend unsubscribe placeholder. Owner-only test fields contain no private recipient tokens.
5. A03:45 readiness monitor checks provider receipts. Buffer native handoff persists its queue receipts before delivery, then reads provider outcomes at due+90seconds and, when needed,due+240seconds. This wait controls verification only; Buffer already owns delivery timing.
6. At04:10 the outcome monitor checks Resend and Buffer separately. At08:10 it also checks the established Tuesday/Friday reports.

## Evidence and failure rules

- `data/preparation/D.json`: source/media hashes and dimensions; not publication.
- `data/email-payloads/D.json`: complete public HTML/text and source links; not an email send receipt.
- `data/buffer-delivery/daily-D.json`: exact normal Buffer IDs, scheduled times and fresh per-channel status.
- `data/buffer-delivery/TEST-ID.json`: distinct authorized test IDs and caption markers. Old daily posts cannot satisfy a new test.
- Resend's actual campaign/email ID, state and events are email evidence. A ChatGPT task, prepared payload or generic tool confirmation is not proof of provider scheduling/delivery.
- `data/publication-status/` and the old `publish_daily_digest.py` overall `complete` flag are legacy records, NOT the current cross-provider source of truth.
- A running Buffer job can be waiting only for its read-only post-due check. Do not duplicate posts to make that job finish sooner.
- Preserve sent, scheduled, processing and ambiguous submissions. Never recreate an ambiguous mutation, force a late immediate send, or treat a late recovery as punctual.
- Native scheduling rejects stale dates, mismatched media, incorrect accounts, ambiguous tests and missed deadlines. Failures must be reported accurately.
- Duplicate checks traverse Buffer's complete cursor-paginated channel history before creation. Missing pagination evidence, repeated cursors, search limits and ambiguous earlier mutations block another submission. Receipts record the search count, raw provider state, normalized delivery state and separate public verification.
- Do not disable a recurring task because a run failed. Do not bypass a tool permission denial.

## Retained October 8 rehearsal evidence

`E2E-20261008-1600` is a completed historical rehearsal, not a request to restart tests. Its retained receipt records all three Buffer channels sent, matching 22:00 UTC scheduling, and independently verified public URLs. The policy's exact October 8 date cannot authorize another day's test.

The independent email installation's two October 9 owner-only tests were accepted under installation Gaf40a96f5731. Preserve those broadcasts and their passed gates. Prior delivery evidence supports provider readiness; tomorrow's fresh editorial and real queue/outcome checks still determine daily success.

## Regression checks

### Featured resource in future Reels/Shorts

The video renderer adds one ten-second `Today's Featured Resource` card after
the existing news stories and before the unchanged closing card. Instagram and
YouTube descriptions include that same resource's title and full destination
URL. `scripts/video_featured_resource.py` reads the dated edition's existing
`featuredResource` selection, never the Sheet or a separate rotation. Only when
that metadata key is absent may it read the dated HTML resource box; explicit
unavailable selections remain unavailable. Display text uses `The Forester’s
Fieldbook` and omits raw format prefixes such as `app:`.

The resource card includes a local black-on-white QR code encoding that exact
selected URL, with a four-module white quiet zone and integer-sized modules.
A compact destination label appears below it; an ellipsis means the label is
abbreviated, never that the QR or description URL is changed. No external QR
service, tracking or URL shortener is used. Install pinned `requirements.txt`
(including `qrcode`) before rendering; the preparation workflow does this.
For encoded-video QA, install `requirements-qa.txt`, then run:
`QR_VIDEO_QA=1 python -m unittest discover -s tests -p test_resource_qr.py -v`.
This renders only local synthetic 4/5-story videos and decodes their actual
H.264 frames at 1080, 540 and 360 pixels wide; no historical media is changed.

News selection, seven-second news timing, opener, branding, silent audio policy,
X captions, delivery schedules and duplicate guards are unchanged. This code
change does not regenerate or repost historical media or existing queued posts.

`python -m unittest discover -s tests -v`

Tests cover date/DST policy, future test isolation, missed deadlines, content/source-link preservation, book rotation, private-token rejection and source/media integrity. Unit-test success does not itself establish provider delivery.


## October 9 final installation repair

The Site published October9 at02:38 Mountain; the repository instead received a different edition at05:10. Preparation now mirrors the exact current published Site via sync_public_editorial.py before compilation. It preserves historical records, fails when the same-date Site is unavailable/incomplete, and records the canonical headlines and links. Do not research competing repository content. The current private Google installation Gaf40a96f5731 is PRODUCTION with both named owner-only tests accepted; preserve it and the private key.

The original illustrated assets/woodsrun-header.webp is tracked and mandatory. A missing file is fatal. Renderer/artwork hashes invalidate obsolete prepared media; routine card generation changes only the latest date. Buffer receipts report requested Buffer channels and full daily X/Instagram coverage separately; an X-only recovery cannot establish X-and-Instagram readiness. Daily YouTube is externally handled by Metricool, is never counted as a Buffer failure, and is never counted as successful without a Metricool receipt. A missed scheduling window with incomplete outcomes fails visibly and never falls back to immediate publication.





## Permanent featured-resource presentation correction — October 28, 2026

The canonical Site now renders the singular `Today's Featured Resource` as an
`h2.resource-heading` matching the other section headings, followed by an `h3`
resource title and the full description without a redundant `app:` or other type
prefix. Keep `kind` in the canonical metadata. Use `The Forester’s Fieldbook`
whenever that resource is named. This supersedes the plural-heading instructions
above for new editions. Mirror validation accepts both historical and corrected
markup, preserves the complete canonical description and URL, and never reselects
the resource. Email compilation retains the heading and full substantive content.
No change to publication triggers, provider schedules, recipients or duplicate guards.


## Weekday watches and approved weekend features — November 3, 2026 onward

The canonical Site's writer and current README own the following future editorial
schedule. Mirror complete canonical content; never research a competing edition.
This supersedes the daily By the Numbers requirement only on weekends.

- Monday/Thursday: Curtailment Watch, including reductions, closures and restarts.
- Tuesday/Friday: Trade Policy Watch. No required Wednesday Watch.
- Each Watch is 1–3 verified, source-linked new items, roughly 60–100 words; omit
  when nothing material changed. Major news is not delayed for a scheduled day.
- Saturday: no By the Numbers; an approved forestry/wood-products person profile.
- Sunday: no By the Numbers; an approved human-interest story. The optional
  feature replaces the table after the lead, without dropping ordinary news.
- Steve reviews proposed weekend topics by text Thursday. Only explicit approval
  of the specific topic/date permits inclusion. Unapproved or unavailable features
  are omitted, never fabricated; ordinary news continues without a weekend table.
- Keep private proposal/approval records in canonical source only, never here.
  Public issue metadata contains the approved feature content, not private messages.
- Weekend striking posts use the same approved feature. Canonical metadata sets
  strikingSource=weekend_feature and strikingText equal to weekendFeature.striking_text.
  Without an approved feature, strikingSkip=true suppresses that weekend handoff.
  The existing 10:00 America/Denver X schedule, account and duplicate guards remain.
  Weekday striking continues to use a substantive non-lead story.

The shared market validator accepts the intentional weekend omission and rejects
an unexpected weekend table. Both source mirroring and complete email compilation
use it. Striking preparation/queue validate the approved feature metadata before
scheduling; no extra broadcast, repost, subscriber or clock change is authorized.
All already published issues and media remain unchanged.


## Monday Brand X sponsorship — November 9, 2026 onward

Mirror the canonical approved Brand X panel on Monday issue dates (America/Denver)
until Steve changes this instruction. The canonical writer owns the selection;
never add a separate sponsor to a non-Monday issue or rewrite historical issues.
The single section.brandx-sponsor immediately precedes section.growth-strip
(“Useful enough to pass along?”), and uses the approved real logo/photo, copy,
red card design and https://www.brandxsawmills.com/ link.

The mirror validator and email compiler compare the panel with the retained
approved template, preserve its tables/images/styles intact, and reject missing,
duplicate, altered or wrong-date panels. Sponsor Mondays retain the sharing
section after the panel in compiled email. Other dates retain existing behavior.
This compiler sends nothing; the existing private Apps Script is the sole sender.
No schedule, recipient, provider credential or trigger changes are included.

## Distinct striking-post visual — November 12, 2026 onward

Steve directed that the later striking post must not display the morning WRD
card. Empty Buffer assets do not achieve this: X crawls the dated issue URL
and renders its morning `summary_large_image` card automatically. New striking
handoffs therefore prepare a separate native image in `assets/striking/`, showing
the exact non-lead observation (URLs remain in the caption), not the lead or
morning artwork. The dark-green observation layout is intentionally distinct.
The native photo replaces the automatic URL preview; the dated issue link stays
clickable in the unchanged caption. This is not a new post or delivery clock.

`striking_visual.py` preserves the full observation without truncation, hashes the
PNG, and verifies the public bytes before submission. The queue records and
checks that exact image in Buffer readback. Never fall back to `assets/cards/`
or empty assets for a new striking post. Existing accepted, uncertain and sent
posts remain immutable; do not resubmit to apply this presentation correction.
The morning card, regular reels, Instagram subscription cards, wording, weekend
approval rules, 10 a.m. Denver schedule and duplicate guards are unchanged.



## No images on later X striking posts — November 15, 2026 correction

Steve explicitly requires no card and no image at all. This supersedes the
November 12 distinct-native-image policy for new striking posts only.
Preparation no longer generates striking artwork. Existing historical images,
receipts and accepted/ambiguous/sent posts remain unchanged.

The canonical issue URL still advertises the morning X image card, and Buffer
does not expose an X preview-suppression control. Therefore the new-striking
publisher stops before any provider mutation with STRIKING_NO_IMAGE_HOLD while
preserving the authored observation and link. Do not silently remove the link,
substitute another image, or claim that empty assets guarantee no preview.
Resume only after a verified no-image solution or a further explicit owner
decision. This targeted safety hold does not change morning X posts, Instagram,
YouTube, email, editorial preparation, or their schedules.
