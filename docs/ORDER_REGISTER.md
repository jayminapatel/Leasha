# Work order register

**Doc version:** 1.101 · **Updated:** 2026-12-06 · **Applies to:** app v1.1.0

Every work order in one table, with its status and where it sits in the queue.

Before this document existed the queue lived in `HANDOFF.md` §"What is Next" and each
order's own `**Status:**` line pointed back at it — a circular register, and by
2026-08-30 the HANDOFF half had gone stale while shipped work was still listed as
next. **This table is now the register.** `HANDOFF.md` links here and does not
restate it.

**Progress numbers are counted from the checkboxes in each order**, not asserted.
Regenerate them with:

```powershell
venv\Scripts\python.exe -m app.cli orders     # if built; otherwise the shell one-liner in §4
```

---

## 1. Status vocabulary

| Status | Means |
|---|---|
| `DRAFT` | Written, not authorised. Decisions inside it are still open. Nobody may start it |
| `RELEASED` | Authorised by the owner. It will be built, in queue order |
| `ACTIVE` | Being built now. At most one order should hold this |
| `BUILT` | Merged to `main` with one or more items still open |
| `SHIPPED` | Every item ticked and committed. Kept for the record |
| `HELD` | Authorised in principle, parked behind a named condition |
| `PARKED` | Written, not authorised, no condition set. Revisit deliberately |
| `SUPERSEDED` | Replaced by a later order, named in the row |
| `DROPPED` | Decided against by the owner. The order is kept for the record and must not be started or promoted *(added 2026-09-27)* |

**Two conventions this table introduces, because their absence is what let the queue
drift.** First, every order carries a `**Status:**` line in its header — 25 of the 42
did not on 2026-08-30 and are marked *(inferred)* below until backfilled. Second,
`RELEASED` must be able to become `SHIPPED`; before this document there was no
completion state at all, so a finished order looked exactly like a waiting one.

---

## 2. The queue — released and active work, in order

The sequence is the owner's, carried from `HANDOFF.md` §"What is Next" as it stood on
2026-08-28 and corrected against the checkbox counts.

| # | Ref | Order | Status | Done/Open | Blocked by |
|---|---|---|---|---|---|
| 0 | `202626082352` | Remediate the 2026-08-26 review | **SHIPPED** | **58 / 0** | The three structural splits (cli, presenter, shell controllers) closed 2026-09-19 - see the order's own dated note |
| 0a | `202626270046` | Context-aware `/` menu, GUI and CLI | SHIPPED | 25 / 0 | Was queued behind review §2 (H5, H6, H11) |
| 0b | `202626270114` | Index Tuning — one screen, three modes | **SHIPPED** | **40 / 0** | Closed 2026-09-20: §6i (the converter session) was built unconditionally on the owner's instruction to make conversion as fast as possible. It became a warm, crash-limited LibreOffice session behind in-process `.doc`/`.ppt` readers (3 ms and 11 ms a file against 5-10 s for a cold LibreOffice) - see the order's dated notes |
| 0c | `202626270157` | The search experience — one box for an 8-year-old | **SHIPPED** | **26 / 0** | Closed 2026-09-07 |
| 0d | `202626270257` | Privacy defaults | **SHIPPED** | **9 / 0** | Was already complete; status corrected 2026-09-07 |
| 0e | `202626270326` | Workspace features — pop-outs, viewers, tools | **SHIPPED** | **30 / 0** | Closed 2026-09-07 by §5c |
| 0f | `202626270508` | Media by default, and the OCR ladder | **SHIPPED** | **17 / 0** | Closed 2026-09-07 by §3a's display/sort wiring and §2e's tunable |
| 0g | `202626270509` | mbox, Takeout, chats | **SHIPPED** | **7 / 0** | Was already complete; status corrected 2026-09-07 |
| 0h | `202626270510` | Pictures I — the CLIP lane | **SHIPPED** | **13 / 0** | Closed 2026-09-15 — see the order's 2026-09-15 note |
| 0i | `202626270511` | Pictures II — tags, enrichment, places | **SHIPPED** | **14 / 0** | The register's old 7/7 was stale — the order's own doc had already reached 14/14 by 2026-09-15, recounted 2026-09-16 |
| 0j | `202626270512` | The Photo Tagger — naming people | **SHIPPED** | **13 / 0** | Closed 2026-09-16 — 2c's suggestion-chip UI was the one real gap; see the order's own dated note |
| 0k | `202626270513` | Offline Media I — drives in drawers | **SHIPPED** | **17 / 0** | Closed 2026-09-15 — §3 (search/browse decoration) finished the same day; see the order's own dated note |
| 0l | `202626270514` | Offline Media II — network, cloud, placeholders | RELEASED | **13 / 4** | 0k (SHIPPED). 1a/1d/3d/3b-3 and now 2b closed (2b: per-folder cloud-content opt-in with a shared session-wide download cap, built 2026-09-16 by the crash-recovery session — see the order's own dated note). Open: 2a (a new cataloguable cloud volume kind — out of scope by owner decision 2026-09-16, not attempted), 2c (DEFERRED INDEFINITELY, do not build), 3b-2's on-tape ordering and one §4 test (both need hardware not present on this machine) |
| 0n | `202626270602` | Reports, and the Life Timeline | **SHIPPED** | **15 / 0** | Closed 2026-09-20: the owner's hold on §4 was lifted and the Life Timeline built (Reports, "Browse your timeline", and `leasha timeline`); §5's read-only, fixture and scenario tests written. **Measured on 200,000 synthetic rows only** - the owner's real index and 20 million rows are not |
| 0p | `202626271317` | Every table sorts, every header sits over its column | **SHIPPED** | **17 / 0** | Was already complete; status corrected 2026-09-07 |
| 0q | `202626271510` | The results, world class | **SHIPPED** | **25 / 0** | Closed 2026-09-16 - the last §8 item (the pytest-qt scenario sweep) was waiting on 0m's harness, which now exists; `test_gui_scenarios_results.py` closes it and found a real bug along the way (see the order's own dated note: an interim-to-full tier swap never actually kept the selected row, only the isolated widget test did - fixed in `search_view.py`) |
| 0r | `202626271601` | The splash, and a fast lifecycle | **SHIPPED** *(2026-09-29)* | **18 / 0** | Row corrected 2026-09-29: §2b closed on the owner's laptop, real display - window visible 839 / 742 / 777 ms warm through `leasha.cmd`. The last 5 s was `git describe` run by the debug recorder inside `MainWindow.__init__`; with it, the stray third window between splash and window, the late splash hand-off and splash text off its edge were fixed - see the order's 2b note. As written before: §2b: window-visible, measured 2026-09-20 offscreen from a scratch install, is down from about 8 s to about 2.3 s warm (the vector store no longer connects before the window shows: `import lancedb` alone cost 4.8 s) against <1.5 s - **not met**. About 1.5 s of what is left is module imports (0.4 s of it the extractor registry), 0.45 s the window's construction, 0.25 s `show()`. A store that fails to open now says so in a box over the open window instead of "Cannot start". Not measured on a real display. The two known costs (theme twice, dropped F5/drop) are fixed |
| 0s | `202626271137` | The seven adoptions — five-AI review | **SHIPPED** | **17 / 0** | Closed 2026-09-07 |
| 0t | `202626130120` | One onnxruntime, and it says which one it is | **SHIPPED** | **24 / 0** | Closed 2026-09-15 — see the order's own 2026-09-15 notes and the register's note below |
| 0u | `202626191300` | Indexing that works - the measured causes of "55 days" | RELEASED | **22 / 3** | 5b, 6e closed 2026-09-20; a **Pause button** added the same day at the owner's request (it holds the run through the governor as a fourth reason to wait, so the page says whether the pause is yours or the machine's; `app.cli index --pause-file PATH`). **Open:** 6d (the 2026-09-17 nine-hour incident is still unreproduced - one mechanism was closed, and note that `test_close_ends_the_app.py` goes red on a *busy* machine for starvation reasons, which is not the same thing) and the real-corpus ETA (the owner's run) |
| 0v | `pst-resilience` | PST resilience - an archive that is held open or slightly damaged | RELEASED | **17 / 1** | 4a decided 2026-09-20 (retry a partial read next pass only when the cause was transient); 3d, 3e, 5a built; 6c measured on damaged scratch copies of a real archive (no fix needed); 6b ticked with the whole suite run and its failures fixed. **Open:** 1e only (owner-run: how Outlook holds a `.pst` needs an Outlook left running with one attached). **Known, unfixed:** the last block of test files died twice with a native crash in one Qt test when four test processes share a memory-starved machine - see the order's 6b note |
| 0w | `dates-live-log-and-interrupted-runs` | Date ranges in every box, a live index log, and runs that say they were interrupted | **SHIPPED** | **14 / 0** | Released and built 2026-09-27 from the owner's structured feedback, in the same session. The three verified bugs in that feedback (page-switch freeze, mail dates, silent progress phases) were fixed directly, not ordered. PST folder resume is libpff only (Outlook reason in the order's 3b note). **Not run on the owner's machine** - see `HANDOFF.md` §3, 2026-09-27 (later)
| 0x | `overhaul-and-mac-ready` | A window that never waits, an indexer that shows its work, and code ready for a Mac | **ACTIVE** *(owner, 2026-09-27)* | **50 / 2** | 2026-09-30: 5c built and ticked (shortest-first embedding batches on the processor, 22% faster, identical vectors). **Open:** 2d (the Windows and real-index comparison - the owner's) and 6d (blocked on the owner's evidence). As written before: Builds on 0w (`dates-live-log-and-interrupted-runs`), which shipped and was merged into this branch on 2026-09-27. Overrides "working version first" and the macOS parking for its own scope only (owner decision D4); hardware-specific Mac work stays parked (§P). Run as a master thread with helper threads in worktrees |
| 0y | `code-and-mail-world-class` | The Code tab and the mail preview, world class | **SHIPPED** *(2026-09-30; was RELEASED, owner, 2026-09-27)* | **15 / 0** | 2026-09-30: §2c, §3a-3c and §4a-4d built by helper threads and merged; A1, A5 and A9 are owner checks in the real window (HANDOFF §3). As written before: Designed and released in one instruction ("design it ... and build straight away"), for a developer and for everyday people. Starts from what 081149 and 081801 already built. Fixes first (§1), then search inside the code as you type (§2), the mail preview (§4), streaming history (§3) - one PR each |
| 0z | `robust-indexing-and-status` | Robust indexing, one status everywhere, and PST that keeps going | **RELEASED** *(owner, 2026-09-29)* | **22 / 2** | 2026-09-30: lanes A-E had been built and merged on 29 September and never ticked - each item audited against code and tests and ticked; F1 (off by default), F2 (off by default) and F3 built. **Open:** A4 (Search has no "Showing N of total" - needs the owner's answer on what a ranked list's total counts) and C1 (messages a second on libpff on Windows - needs the owner's archive). As written before: "build it all", with helper threads. Lanes: A status vocabulary in results and the Indexing funnel (and "500 of 12,431"), B time limit per file and Force skip, C PST on libpff fast and reliable, D junk-image filter, E scan-then-sort newest first, F later (watching, mail threads, retry longer) |
| 1a | `local-verify-2026-09-29` | Bring the laptop up to date and prove the 29 September merge | **DROPPED** *(owner, 2026-09-30; was RELEASED, owner, 2026-09-29)* | 0 / 30 | 2026-09-30, owner: "forget it as after this changes we are going to start fresh". The working copy it names no longer exists (HANDOFF §2). As written before: For a Claude session running on the owner's laptop: apply `a2fa6f5` to `D:\Local\GDrive\SearchProject` (the pull was cut short by a Google Drive lock), see each merged change in the window, one real index run with its logs, the PST field test, then correct HANDOFF and this register |
| 1b | `onnx-everywhere-2026-09-29` | Every model inside Leasha on ONNX Runtime, Chat switchable to Ollama | **ACTIVE** *(owner, 2026-09-29)* | 9 / 1 | "all should be onnx by default ... for chat it should be configurable to use ollama or onnx ... any decisions make them". Smart App Control blocked torch on the owner's laptop. Photo tags (Florence-2) and speech (Whisper) run on ONNX Runtime and are measured on the real models; the chat model is built and unit-tested, and waits for its 1.5 GB download (slow link) to be measured. Branch `feat/onnx-everywhere` |
| 1c | `model-manager-2026-09-30` | Manage the ONNX models - a catalogue, a Models box, removal, updates | **SHIPPED** *(2026-09-30)* | 10 / 0 | "a mechanism to manage onnx models ... tested models as defaults ... a button to update local list from hugging face". Catalogue as data (pinned revisions, sha256, verified records, descriptions), the Hugging Face list (220 models, shipped copy plus a refresh button), Delete / Use this / Use recommended / Remove unused, four chat formats. This laptop 7.2 GB -> 3.7 GB (unused copies to the Recycle Bin). Branch `feat/onnx-everywhere` |
| 1d | `offline-drives-on-a-mac` | Offline drives on a Mac - a scanned drive is found again when it is plugged in | **RELEASED** *(owner, 2026-10-05)* | **12 / 3** | Drafted, released and built 2026-10-05. A Mac remembers a scanned drive by its volume UUID and offers Rescan when it is plugged in (`osbridge/volumes.py`). Proven on GitHub's Mac against real APFS, Mac OS Extended, exFAT and FAT32 images, mounted and remounted; whole suite there 13,051 passed. **Open, all needing a real Mac and a real stick:** 1b, 4a (`MAC_VERIFICATION.md` 5.3a-5.3g) and the user-guide half of 4b |
| 1e | `reader-process-isolation` | The index process never dies on a file - PDF and archive members read in a reader process | **SHIPPED** *(2026-10-09, the session that wrote it; owner: "write the work order for the reader process isolation and do it")* | 6 / 0 | Follows the 2026-10-09 overnight crash (APPCRASH in `mupdfcpp64.dll`); the in-hand notes of 1.0.3 are the floor, this is the ceiling |
| 1f | `suite-speed` | The suite runs in the time its slowest third needs, and a change runs only the tests that can see it | **SHIPPED** *(2026-10-09, the session that wrote it; owner: "can the full suite test be optimised ... Do it, make it efficient and comprehensive")* | 9 / 0 | Measured first (17/23/22-minute thirds on 2026-10-08): per-file durations recorded, parts balanced by cost, a part killed after an hour, `--affected` by import graph and test text, `--quick`. Nothing marked `slow` by hand; `--audit-markers` lists the candidates for the owner |
| 1g | `pictures-process-isolation` | Pictures never kill the index process - scanned pages rendered in the reader child, OCR in a process of its own | **SHIPPED** *(2026-10-09, the session that wrote it; owner: "do recomended but dont loose performance do all and commit")* | **7 / 0** | Phase 2 of 1e. Follows the 2026-10-09 12:25 crash (APPCRASH in `onnxruntime_pybind11_state.pyd`: OCR on DirectML in a reader thread). D1 one helper, D2 the existing switch, both the owner's. Measured on 131 photographs on the graphics card: 259.5 s through the helper against 261.2 s in-process, zero faults either way; `DEVICE_OCR` back to auto on the owner's laptop |
| 1h | `model-sequencing` | The models run where they pay, in the order that pays, and the graphics card is one lock across processes | **ACTIVE** *(RELEASED by the owner 2026-10-10, "do the recomended"; written that day: "critically look at our ai model choices strategy ... quality, performance and stability is key", then "do all together")* | **13 / 18** *(2026-10-10, later: 1d, 3b, 3c, 3d, 4c, 4d, 5a, 5b, 5c built; the full suite passed on the merged tree; 1d, 3b, 4c, 5a and 5b still owe their measurements before their boxes are ticked, 4d ticked)* | 1a, 1b, 1c, 2a built 2026-10-10: one graphics-card lock and one fault latch across processes; the video tail no longer clears the OCR helper; `reembed --check` / `--bad`. 1d open for an idle-laptop measurement. D4 decided: int8 kept on purpose. No model changes. Stability first (§1 a cross-process graphics-card lock and shared fault latch, §2 an empty-vector check), then Chat prompt size (§3), the photo cascade (§4), one retrieval per search (§5), embedding less (§6). The run-end embedding bug the review found was fixed in the same session, not ordered |
| 1i | `offline-into-indexing-timeline-on-the-rail` | Offline moves into Indexing, and the timeline takes its place on the rail | BUILT 2026-10-11 *(released by the owner, 2026-10-11: "yes write the order for both and give it to the running thread to execute")* | 11 / 13 | Handed to the running thread (*Overnight index error and status*) on release. Defaults D1-D4 in the order (D2 corrected the same day: the rail label is "Browse"); no store or layer change, Offline stays fully manual |
| 1j | `space-report-files-only-inheritance-pst-duplicates` | The Space Report counts files only, Digital Inheritance shows the sources, and duplicate PST messages leave the index | BUILT 2026-10-11 *(released by the owner, 2026-10-11: "for all this create a work order and give it to running thread")* | 15 / 15 | Handed to the running thread on release. Causes measured read-only on the owner's index: the space queries do not filter by `source_kind`; `ui:roots` holds forward slashes and the root queries match 0 of 135,841 files; 21,245 extra `pst_message` rows. §3 deletes index rows and waits for the owner's yes after a dry run |
| 1k | `accounts-mail-and-contact-sync` | Accounts - live mail in, and a contact book that syncs | MERGED TO `main` 2026-10-11 (#35, then the follow-ups #36-#39) *(owner, 2026-10-11: "implement all"; merged at his word)* - Windows-only items below still unticked | 91 / 108 | **Built and tested on Linux with fakes (2026-10-11); unticked on purpose: 1a, 1c, 1e, 6a, 8d, 9d and A1-A12, all needing the real Windows window or real sign-ins - UNVERIFIED on Windows. Next: `git pull`, `run_suite.py --affected`, then the full suite, then the A-checks, then merge.** *(Earlier text, kept:)* ~~Waiting for the owner's go-ahead to start.~~ One order, three phases (A accounts, contacts, the Contacts pill, read-only MCP tools, Settings > Accounts; B live mail; C free enrichment). Google, Microsoft, Apple and any IMAP or CardDAV accounts, any number of each; contacts two-way with Leasha as the hub; an icon-rich Contacts page (6m) with a Duplicates screen, merge preview, clean-up tools, label and address-book printing, tags and quick actions (6n-6t); no birthday reminders and no mail-merge export (owner). Every decision D1-D17 taken by the owner; 0c checked against the providers' own pages. 0a (the two rule exceptions in `docs/PROJECT_INSTRUCTIONS.md`) is the first step after the go-ahead |
| 1l | `outlook-duplicate-cleanup` | Copies of a message in a mailbox are moved to its Deleted Items, from a button on its line | BUILT 2026-10-11 *(released by the owner, 2026-10-11: "yes write the order for the outlook clean-up and execute")* | 10 / 10 | Follows 1j: the index holds one copy, the `.pst` still two. Read and moved through Outlook; never deleted outright; moving is the owner's press of the button |
| 1m | `rail-order-by-drag` | The rail's pages can be put in any order, by dragging or from a menu | BUILT 2026-10-11 *(released by the owner, 2026-10-11: "b do them all")* | 6 / 6 | Default order the owner's; Indexing and Settings fixed |
| 1n | `mail-folder-list` | Mail shows the mailboxes and their folders on the left, and a click narrows the list | BUILT 2026-10-11 *(released by the owner, 2026-10-11: "b do them all")* | 5 / 5 | Data already stored (`messages.store_path`, `folder_path`) |
| 1o | `chat-like-claude` | Chat looks and works like a modern assistant: one calm column, actions on hover and right-click | BUILT 2026-10-11 *(released by the owner, 2026-10-11: "b do them all"; Search and "consistent across tabs" added the same day)* | 5 / 6 | Layout only; every existing action kept |
| 1p | `side-lists-everywhere` | One left-hand list for every page, drawn the Contacts way | BUILT 2026-10-11 *(released by the owner, 2026-10-11: "yes write the order and build it for all and build it")* | 8 / 8 | Files, Code and Browse gain lists; Mail and Photos move onto the shared widget; Contacts moves after the 1k merge |
| 1q | `tidy-page` | Tidy - find what is indexed, and clear copies, similar photos and leftovers | BUILT 2026-10-11 *(released by the owner, 2026-10-11: "option a, rename to Tidy, write the order and build it")* | 14 / 14 | Reports becomes Tidy; Digital Inheritance removed; local files only, to the Recycle Bin, never the last copy; a third exception to rule 10 |
| 1r | `smarter-answers` | Smarter answers - a stronger answerer by measurement, a card for every document, answers in Search, your own words, questions across documents | BUILT 2026-10-12 *(released by the owner, 2026-10-12: "do all of them as the questions is the last once the full index is done, note this index is still test")* | 23 / 24 | Section 6b HELD until the final index; merged to main 2026-10-12 as 8e1a938 (PR 51) after the full suite passed (16,122 passed, 0 failed, at 7ba498b); cards documents-only by default (owner); floors not lowered; the retrieval path still never calls a model |
| 1s | `contact-enrichment-that-finds` | Contact enrichment that finds things - fresh details only (age window, 6 months by default), a signature reader that does not need "Kind regards", the signature kept at indexing, vCard/Outlook/LinkedIn/calendar sources, every rule a setting | MERGED TO `main` 2026-10-13 (#75, `e634639`) *(released by the owner, 2026-10-12: "fix it and make the whole system smart and configurable write a work order for all and give the design system thread to execute when it deems it is ready to execute")* | 45 / 48 | Measured read-only: a signature proposal for 113 of the 526 contacts with mail at Any age (53 before), 13 with the six-month default; vCards 301 more at Any age (0 at six months); every source on, 0.138 s a contact from cold (1.08 s before the fixes found while measuring); precision 98/100 on the third sample. **9a NOT MET** (113 against 200): 23% of messages have a sender with no address; re-reading the originals (4b, 16 ms a message) reaches 310 but scored 90/100, so 4b stays off. 9a accepted by the owner as it stands, 4b left off (2026-10-13). Open: 5e waits on §9; 9f the owner's Windows checks. 5b: no PST reader exposes contact items, switch removed, a reader parked (`PARKED-IDEAS.md` §7) |
| 1t | `contact-sync-fast-and-trusted` | Contact sync that is fast and can be trusted - batched writes, kept connections, one count everywhere, a check after every sync, a brake that holds only deletes, an Apple sync that settles | MERGED TO `main` 2026-10-12 (#70, `32fc2d5`; the owner: "merge now", before the Windows suite had finished) *(written as a DRAFT and released the same evening, owner: "recommended ... do recommended except one order for all and then execute this order"; built as one branch)* | 25 / 38 | Open on purpose: 0a (full suite, in the close-out), 0d (two Graph facts not confirmed; code does not depend on them), 1d, 3e, 7a-7d (need the owner's accounts - UNVERIFIED), 4a (Google/Microsoft JSON round trips), 5e (four in flight), 5h (Graph page size), 6a (Keep them), 8b. Found and fixed: iCloud's X-FC-CLUSTER-ID and the preferred flag (run 485: 4,072 clashes), six binned contacts left at Google by a push race, Microsoft child folders never read |
| 1u | `test-suite-faster` | The test suite runs faster - the slowest 20 files made lighter, every check kept | SHIPPED 2026-10-14 - #92 (`08aadaa`) and #93 *(released by the owner, 2026-10-13: "yes do it, use parallel agents")* | 31 / 31 *(32 was a miscount)* | Measured: 564 files, 5,043 s of test time; the slowest 20 are 2,520 s (half). Five parallel threads, four files each; nothing an assertion checks is lost, before/after times per file, target half the 20 files' time. §4 (owner, "also make sure it is optimal testing"): tiers, truthful `slow` markers (605 unmarked over 1 s), the 93 `slow` tests onto CI, a coverage map, the critical gaps filled to 80% branch, no order-dependent tests |
| 1v | `indexing-cockpit-and-conductor` | The indexing cockpit, nothing silent, and one conductor for every thread | **SHIPPED** *(2026-10-15)* | **23 / 23** | Row corrected 2026-10-15: 7a met - `scripts/run_suite.py -j 4` on `main` at `1c9bfc7`, Leasha closed: 18,278 passed, 0 failed, 0 errored, 0 crashed, 1,523 s; the `timing` pass 34 of 34. As written before: status **BUILT** - merged to `main` 2026-10-14 in two steps (lanes, cockpit, faults; then the conductor) *(released by the owner, 2026-10-14: "go with a, build the cockpit, and write the order ... c do it")*; 22 / 23. Found: `INDEX_OCR_PASS=after-run` left 36,505 of the owner's photos `ERR_OCR_HELD`, none face-scanned - switched to `with-run` on the owner's word. Faces on the processor measured 0.16 → 0.66 photos/s from 1 → 4 threads. Conductor: off 339.5/469.0 s, on 235.9/259.4 s on a 30-file sample (noisy). Open: 7a (CI on `main`) |
| 1w | `contact-sync-that-settles` | Contact sync that settles - no loops, no storms, faster: catch-up once, version first, a breaker for what will not settle, CardDAV writes in parallel, a faster duplicate scan, a journal that does not grow for ever | **ACTIVE** *(released by the owner 2026-12-06, relayed by the review session "Contacts sync and management review"; in this thread: "build all and test all together")* | 25 / 27 | Row updated again 2026-12-06: 8-10 built and tested on `feat/contact-sync-fingerprint-probe-alerts` (an account fingerprint, schema 47; Diagnose; drift alerts). Open: 2d and 5a, both the owner's. As written before: 1-4, 6 and 7 built and tested - `scripts/run_suite.py` full suite on the branch, 2 failed (a slow marker missing on 4 tests, now marked; a Qt test that passes alone), 0 crashed. Open: 2d (the owner's second sync), 5a (merge-safe, asked first), 8-10 (added 2026-12-06, not built). Branch `fix/contact-sync-photos`. Evidence measured read-only on the 2026-12-05 contacts backup |

**2026-09-07 — recounted, and six orders are now finished.** The previous set of
numbers was written on 2026-08-30 and had gone stale within days: 0f, 0g, 0h, 0p and
0q had all moved, and three orders standing at zero open were still listed as
waiting. That is precisely the drift this register was created to end, so these
counts come from §4's command rather than from editing the table by hand.

Finished in that session: **0c** (§6c — a cross-reference, closed by verifying its
four referenced items line by line in the remediation order rather than duplicating
them), **0e** (§5c, the DWG simplified view) and **0s** (the pytest-qt sweep across
all seven adoptions). **0d, 0g and 0p** were already at zero open and needed only
their status corrected — exactly the "finished or lying" case §4 warns about.

**0h is deliberately left at 12 / 1.** Its last item asks that a photo be found by
typing a description of it. The test is written against the real wiring and runs, but
the real CLIP model cannot be fetched in the build sandbox — `huggingface.co` answers
403 through the proxy, and disk was *not* the constraint. Ticking it would assert
something nobody has run, so the order carries the exact command that closes it on a
machine which can reach the model.

**2026-09-07, second pass — 0f closed, 0r nearly.** Four more parallel lanes, run the
same way as the first pass. **0f** (media by default, and the OCR ladder) went from
15/2 to 17/0 and is now `SHIPPED`: lane-a closed §3a's remaining "and any date display
use it" clause — the shot date now reaches both the SELECT projections
(`keyword.py`, `vector.py`'s image-search hydrate site too, which the item's own
wording had missed, `sqlite_store.py`) and the `/newest`/`/oldest` sort order
(`recency.py`, `folding.py`), with the SQL shaped by measurement rather than the
obvious `COALESCE` form, which a 200k-row `EXPLAIN QUERY PLAN` showed cost 39.5ms
against 0.10ms for the form actually shipped. Lane-b closed §2e's remaining tunables
half: `OCR_WHITE_PAGE_PERCENT` is now a real setting with a plain-words label, wired
into `ocr_ladder.py` and surfaced on the Index Tuning screen's Coverage group,
default-identical to the old hardcoded `0.7` cutoff.

**0r** (the splash, and a fast lifecycle) went from 15/3 to 17/1. Lane-c found the
pytest-qt splash checklist item had gone stale the same way 0c/0e/0d/0g/0p did on the
first pass — 1b's fade and minimum-hold fix landed 2026-09-05 but the §4 test item's
own note was never revisited after — and, checking honestly rather than assuming
either way, found three of six clauses genuinely still unproven; wrote one composed
scenario covering all six and ticked it. Lane-c also wrote the missing "stub-slowed
stage" test and found a real bug doing it: `app/main.py` was importing the search and
storage stack — `app.search.vector`, `app.ui.shell`, `app.extract.ocr` among them —
before `splash.show()`, contradicting both `main.py`'s own comment and `splash.py`'s
module docstring. Fixed. Lane-d closed §2b partially: Mail and Code tab construction
now defers to after `window.show()` via `QTimer.singleShot(0, ...)`; Files, Indexing
and Settings still build up front, flagged as a follow-up rather than attempted in
one pass given the file's size and risk. Measured in the build sandbox only —
662ms→180-410ms constructor time — with the owner's own <1.5s wall-clock target still
needing verification on the real machine; the order carries the exact reproduction
command. §2b stays unticked, honestly, and is 0r's one remaining open item.

Both orders' full diffs were verified against the pre-lane commit (`d042f09`) before
merging — additive only, no reversions — and the two pipeline.py/doctor.py test
failures surfaced during the post-merge sweep were independently reproduced against
that same unmodified commit, confirming they predate this session's work.

**2026-09-13 — 0t raised from a live fault, not from a plan.** An index run the
previous evening reported `0 files/min` and an ETA of `about 1823 days`. The
cause was not the indexer: plain `onnxruntime` 1.30.0 had been installed at
21:10 over the `onnxruntime-directml` 1.24.4 binaries — the two distributions
share one `site-packages\onnxruntime\` directory — so the machine lost
`DmlExecutionProvider` between a 19:03 run that logged *on the graphics card*
and a 23:36 run that logged *on the processor*. Everything after that follows:
CPU models breach the governor's 4,000MB ceiling, the compute fingerprint
changes and discards the measured rates, and the throughput collapse reaches the
user as an absurd ETA. `install.ps1` ships the same trap to every machine — it
installs the CPU wheel from unpinned transitive requirements first and the
DirectML wheel second, so GPU support survives only until the next `pip install`
that re-resolves `fastembed` or `rapidocr-onnxruntime`. 0t pins the pair, makes
the install order deterministic, gives `doctor.py` a check that can fail, and
puts a notice in the window when a machine loses a provider it used to have.

**The ETA arithmetic is deliberately not in 0t.** `format_eta`
(`app/ui/presenter.py:457`) guards only `files_per_minute <= 0`, so 0.067
files/min — printed as `0 files/min` on the same line — divides out to five
years. It is a separate defect in a separate layer and wants its own fix.

**2026-09-15 — 0h closed.** Its one open item was gated on a build sandbox with no
route to `huggingface.co`. This session runs directly on the Windows machine the app
ships for, not that sandbox — `curl https://huggingface.co` returns `HTTP 200` from
here — so the gate no longer holds. Ran the exact command the order's own 2026-09-07
note names: `venv\Scripts\python.exe -m pytest tests/unit/test_clip_lane_wiring.py -v`.
3 passed, 0 skipped, 48.30s; `test_a_photo_is_found_by_typing_a_description_of_it` ran
against the real `Qdrant/clip-ViT-B-32-vision`/`-text` towers (genuinely downloaded,
not stood in for) and passed. 0h moves to `SHIPPED`, 13/0. 0i and 0j's dependency on
0h is now satisfied.

**2026-09-15 — order 0's three remaining feature items closed, 52/6 to 55/3.**
`schema.sql:336` was re-verified rather than rebuilt: the §5 decision to hold
`SCHEMA_BASELINE_VERSION` at 4 still stands, its guard test still passes, and the
schema-versus-migration-replay cost was re-measured against today's
`CURRENT_VERSION` (22, up from 14) - a few tens of milliseconds either way, not a
reason to skip migrations that build `messages_fts`. **P8** closed on its latency
half, the way its own note said it could: `rerank_enabled` now defaults to `False`
across all four places that read it (`config.py`, `settings_registry.py`,
`rerank.py`'s fallback, `build_rerank`'s toolbar checkbox), leaving the toggle where
M12 put it. Its quality half - whether reranking is worth turning back on by default
- still needs `evaluate --builtin` against a real index and stays open as future
work, not as this item. **Relevance** found its recency half already shipped, in
`202626270157` §2d, and built only the missing filename-match half:
`app.search.filename_match`, a measured 0.05 bonus that persists into `rrf_score` so
later steps compose with it instead of discarding it, the way `definitions.boost`'s
own docstring records having happened once already. `test_recency.py`'s own measured
baseline moved from 14/20 to 15/20 as a direct, documented consequence and is
corrected in place. The three structural items in §7 (`cli.py`, `presenter.py`,
`SettingsController`/`IndexController`) were deliberately left untouched - "working
version first" defers them until the feature orders are done. Full account in
`docs/WORKORDER-202626082352-review-remediation.md`'s own three new dated notes.

**2026-09-15, later the same day — 0k closed.** §3 (search/browse
decoration) was the one section left open, and its own 2026-09-15 note had
already said exactly which half of 3a/3b/3c was missing: the inline row
badge (3a), the whole of offline preview (3b), and the Files-tab picker
control (3c). All three built and proven this session, plus a real,
pre-existing bug found and fixed along the way — `browse_files` (what
`/on` queries in the Files tab) never selected `volume_id`/`relative_path`
at all, so a file found by browsing to a catalogued volume opened
"missing" once selected, the identical bug 1b/3a had already fixed for
search results and never carried over to the browser. 0k moves to
SHIPPED, 17/0. See the order's own 2026-09-15 dated note (the later one)
for the full account, including the one line item not built (3b's
cached-thumbnail clause — checked against the code and found nothing to
hook into, not merely assumed absent) and the `files_view.py` 250-line
guard the new picker pushed over and then was brought back under.

**2026-09-16 — 0l moves from 8/9 to 12/5.** 1a's interactive dialog was the
only piece it was missing after 0k's tab shipped (its backend half was
already done 2026-09-15) - `check_renamed_source` (the tab's cheap pre-Scan
worker check), `scan_new_source`'s new `same_as` parameter, and
`RenameSuggestionDialog`, wired into a two-phase `shell.py` scan flow. 1d
and 3b-3 both needed only the tab's own help line, which did not exist
until now (`presenter.offline_media_help_text`, one function for both
sentences). 3d - the online-only results badge - rides 0513's §3a
decoration path exactly as named, now that that path is built: a new
`presenter.placeholder_marks` (a live `winfs.is_cloud_placeholder` check
per row, the same cost class `missing_paths` already pays) reaches the
same tooltip and inline-subtitle machinery 3a's offline-volume badge uses,
proven with a real `FILE_ATTRIBUTE_OFFLINE` round-trip rather than a mock.

**2a and 2b are assessed and deliberately left open**, not attempted
partially. Both are real, substantial features - a cataloguable cloud
volume kind with vendor-specific identity and a browser-routed Open action
(2a), and a folder-scoped opt-in with a size cap and its own CLI/UI surface
(2b) - neither of which shares much beyond the *read* guard §3 already
proved. The order's own 2026-09-16 note has the reasoning in full.
3b-2's on-tape ordering and one §4 test remain open for the same reason
they were before: no LTFS tape or mapped network drive exists on this
machine to verify real behaviour against, and this project's own standing
rule is not to guess at vendor behaviour nobody has watched. 2c stays
untouched, per the owner's DEFERRED INDEFINITELY decision.

**2026-09-15 — 0b's remainder: one of five closed, four re-verified still blocked.**
`docs/WORKORDER-202626270114-index-tuning.md` §6c (numpy/pyarrow end-to-end) is
done — `Embedder.embed()` returns a float32 `numpy.ndarray`, `VectorStore.add`
builds one `pyarrow.Table` per batch directly instead of a `list[dict]` LanceDB
converted a second time, measured 38.6% faster (median, every trial individually
faster) on a real LanceDB write path. §5e, §6d, §6h and §6i were
each re-checked against current code rather than assumed unchanged, and each is
still blocked on the same thing the 2026-08-27/2026-09-05 notes found: §5e
needs an idle-detection scheduler in `app/ui/shell.py`, a file several concurrent
worktrees are editing this week; §6d needs a third `FileStatus` and a product
decision for the owner, not this thread; §6h needs a new `onnx` dependency or
an unvetted external model repo, neither of which fastembed's catalogue offers
today; §6i's own condition (§6a shows conversion matters) is not met. 0b
moves from 35/5 to **36/4**. Full detail in the order's own dated notes, one under
each item.

**2026-09-15 — 0t closed, 24/24.** Built on the same real Windows venv this
register already runs on. `onnxruntime==1.24.4` is now pinned directly in
`requirements.txt`, matched by a documented `onnxruntime-directml==1.24.4`
pin — confirmed against PyPI as the newest version publishing both a plain
and a DirectML `cp312-win_amd64` wheel, closing the order's one
UNCONFIRMED item. `install.ps1` installs the DirectML wheel unconditionally
and last on any Windows machine with a display adapter
(`--force-reinstall --no-deps`, no more `[y/N]` prompt), verifies
`DmlExecutionProvider` immediately and fails loudly if it is absent, and
checks for a Leasha process holding the venv and stray `~*` stash
directories before touching packages at all. `doctor.py` gained two checks:
`check_onnxruntime_integrity` (required — fails on a version mismatch
between the two distributions or a stash remnant, but treats a
matching-version pair as the healthy, intended state, since section 3's own
fix means a correctly configured DirectML machine always carries both) and
`check_gpu_provider_intent` (optional — warns when an adapter has no
provider, silent when there never was an adapter or the probe failed to
run). `Pipeline.run()` now reports a lost-provider notice through the
existing `IndexStats.notices` mechanism — the same one
`_report_root_problems` already uses — so the Indexing tab shows it with no
new UI code. Verified end-to-end on this session's own real venv, which has
a genuine Intel Iris Xe adapter: reproduced the original fault (a plain
`pip install -r requirements.txt` against the pre-fix file pulled
`onnxruntime` 1.30.0), then fixed it and confirmed
`onnxruntime.get_available_providers()` returns
`['DmlExecutionProvider', 'CPUExecutionProvider']` and `doctor.py` prints
READY. 66 new tests across five files (`test_onnxruntime_pins.py`,
`test_doctor_onnxruntime.py`, `test_gpu_regression_notice.py`,
`test_resolve_gpu_regression.py`, `test_pipeline_gpu_regression.py`).

---

## 3. Held, draft, parked and shipped

| Ref | Order | Status | Done/Open | Note |
|---|---|---|---|---|
| `202626270547` | Test automation — the GUI clicked for real | RELEASED | **16 / 2** | Queue letter **0m**. 2026-09-20: real-app pywinauto journeys (7 pass; the app exits in 0.5-1.7 s after a real session), the order-by-order scenario coverage table, a measured nightly with pinned floors, and the opt-in scheduled-task installer (`scripts\install-nightly.ps1`, never registered) are built. **Open:** 1b (a few journeys need hardware or the owner's corpus - listed in the order's coverage table) and 5b (the owner registers the task). Run the suite with `scripts/run_suite.py` (see HANDOFF's traps) |
| `202626270611` | The Chat tab — a conversation, local sources first | RELEASED | 24 / 2 | Built 2026-09-19 on the owner's instruction, made conversational 2026-09-20, with optional off-by-default web augmentation (a recorded scope exception; only Wikipedia verified live). **The 85% floor was being measured against keyword-only retrieval** - `evaluate --chat` built its engine with no embedder and no vectors, the same mistake this repository made once before on the search evaluation. Fixed, and re-measured with the real stack: extractive **84.0%** (was 73.9%), citation validity 97.1%, absence honesty and router 100%, 0 sentences without a receipt. **Open:** 4b (84.0% against 85%, and 97.1% against 98% - a one-point miss, floor deliberately NOT lowered; try a stronger answerer) and 4c (first-token latency spread unmeasured) |
| `no-text-layer-advice` | The skip that says OCR does not exist | DRAFT | 0 / 9 | Raised 2026-09-21. `ERR_NO_TEXT_LAYER`'s advice says OCR is not something this app does; `OCR_MODES`, `_ocr_gate`, `ERR_OCR_HELD` and `ERR_OCR_UNAVAILABLE` all say otherwise. `pdf.py:17-23` already recorded the contradiction and fixed the code without touching the sentence. **One `[FINALISE]` open** — whether a false user-facing string is a correction or a forbidden reword — plus one UNCONFIRMED in §4 |
| `202626082213` | Install and distribution | **RELEASED** *(owner, 2026-10-05; was DRAFT)* | 0 / 0 | **2026-10-06: `Leasha-Setup-0.3.4.exe` built (325 MB) and copied to the Releases folder, with the model download, the health check and the LibreOffice tickbox in it. Open: installing it (the owner's) and acceptance A1-A9.** 2026-10-05: released by the owner and §4.1-4.3 built (`packaging/`), for the owner's own use. As written before: 2026-10-04, later (owner): the build licence is decided - no distribution for now (§5). Nothing packaging-related is open. Row corrected 2026-10-04 (owner): the five `[FINALISE]` decisions and signing were decided 2026-09-20 on the owner's delegation (the order's dated note; HANDOFF.md agrees). Still open: the licence a distributed PyQt6 build carries - see §5. As written before: **Five `[FINALISE]` decisions open.** See §5 |
| `202626270238` | Migrate PyQt6 → PySide6 | **RELEASED** *(owner, 2026-10-05; was DROPPED)* | **8 / 2** | **2026-10-05: released by the owner after a trial branch, and built: Leasha runs on PySide6 6.11.0.** Open: 2c's and §3's hand checks on Windows (close mid-search, close mid-index, the smoke test), both the owner's. As written before: **2026-09-27: dropped by the owner - Leasha stays on PyQt6, knowing the licence consequence (see §5's dated note).** Structural — deferred behind the working version |
| `202626270515` | Video and audio | **RELEASED** *(owner's instruction 2026-09-20)* | **4 / 0** | The file keeps its `-DRAFT` name. PyAV only (no ffmpeg), a background media backlog, open-at-time, per-frame pictures and faces, **off by default** (speech about 12x real time). **Closed 2026-09-20:** the last item - the picture stack on the owner's corpus - is ticked on a real 131-photograph run (131 indexed, 0 failed, 467 faces, 243 AI tags, 63.8 min). Its exit-139 crash was the OCR ladder's rung-2 probe driving the DirectML sessions outside `gpu_exclusive`; at four threads that also returned **no text at all while reporting success**. Fixed, and it explains the unexplained 2026-09-12 `crash.log` entry |
| `202626160950` | UI Redesign — one shell for Windows and macOS | **SHIPPED** | **50 / 0** | Closed 2026-09-20: 9j measured on a quiet machine against the pre-redesign commit `3da478a` - a results page paints 27% faster (259 to 189 ms) and 2,000 rows build 2.6x faster. The real-window pass (six faults at 125%) and the follow-ups (guard split, theme once, deferred F5/drop replay, Escape order, empty pinned panel, icon-only rail when short) are in the order's dated notes. The rail entry stays "Offline" (owner) |
| `space-report-and-idle-tune-ui-wiring` | Wire the Space Report and the idle-tune scheduler into the redesigned shell | **SHIPPED** | **7 / 0** | Raised 2026-09-16 by the crash-recovery session; both wirings built the same day in the redesign session (`reports_view.py`, `shell.py`); ticked 2026-09-16 by the same session's Windows run (`pytest tests/unit/test_idle_tune_and_space_report_ui.py -v`, 10 passed) — see the order's own dated note |
| `202626271328` | The pages reorg | **SHIPPED** | **13 / 0** | Row corrected 2026-09-16: the order's own file has said RELEASED and delivered 2026-09-05, every item ticked, since that date; this row still read DRAFT 0/13 — the "finished or lying" case §4 names, found while registering the UI Redesign draft |
| `202626081052` | OCR where it pays | **SUPERSEDED** | 10 / 7 | By `202626270508`'s ladder (decided 2026-09-20). Its seven open boxes are measurement steps for a design that was not built; left unticked as written |
| `202626081149` | The Code tab | **SUPERSEDED** *(corrected 2026-09-27; was PARKED (inferred))* | 0 / 0 | Row corrected 2026-09-27: not parked - §2 and §3 shipped (`CHANGELOG.md`, "Fixed — repository attribution can be undone, and the Code tab says what it hides"; HANDOFF lists it closed). The document has no checkboxes, hence 0 / 0. What was left (the row action for ignoring a repository, §2 item 1) is carried into `code-and-mail-world-class` §1c. As written before: — |
| `202626081801` | Git sharpness and mail preview | **SUPERSEDED** *(corrected 2026-09-27; was PARKED (inferred))* | 0 / 0 | Row corrected 2026-09-27: not parked - §1 `/message`, §2 tree filtering and §3 the mail preview all shipped (`CHANGELOG.md`, "Fixed — the git tree listed every repository whatever you typed" and "Fixed — mail previews now show the message rather than the index"). No checkboxes, hence 0 / 0. The next step for both surfaces is `code-and-mail-world-class`. As written before: — |
| `terabyte-scale` | Indexing 600GB, heading for 1.5TB | HELD *(inferred)* | 16 / 6 | — |
| `owner-pst-scale-run` | The PST scale run | HELD *(inferred)* | 0 / 4 | Owner-run, not code |
| `libraries-before-converters` | Libraries first, converters only where none exists | SHIPPED *(doctrine)* | 0 / 8 | Now non-negotiable #12 |
| `everything-tunable-has-a-ui` | Every tunable has a UI | SHIPPED *(doctrine)* | **6 / 0** | Row corrected 2026-09-27: the order's own 2026-09-20 note closed the last box (`history_cleared` now has a receiver in `shell.py`, proven by `test_clearing_the_history_stops_the_search_box_offering_it`); this row still read 5 / 1. As written before: Now non-negotiable #11. Recounted 2026-09-20 (was written 0 / 6). The one open box is the orphaned `history_cleared` signal - see the order's own note |
| `zip-archives` | Every file findable, reading inside `.zip` | SHIPPED | **39 / 0** | — |
| `202626081106` | Wildcards without growing the index | SHIPPED | **29 / 0** | — |
| `file-types-and-ocr` | Config-driven file types, format editor | SHIPPED | 22 / 0 | Recounted 2026-09-20 (was written 21 / 1); Status line backfilled in the order |
| `scope-change-search-and-chat` | Scope change — plain-English local search | SHIPPED | 9 / 0 | The decision that defines the product. Recounted 2026-09-20 (was written 8 / 1) |
| `202626081439` | A reset must leave nothing behind | SHIPPED *(inferred)* | 0 / 0 | — |
| `202626081059` | Search does not do what a person expects | SHIPPED *(inferred)* | 0 / 0 | — |
| `inbound-ui-fixes` | Three finished UI fixes | SHIPPED *(inferred)* | 0 / 0 | — |
| `git-search-backend` | Repository awareness | SHIPPED *(inferred)* | 0 / 0 | Phase 1 only; phase 2 (history) **not authorised** |
| `git-search-ui` | The Code tab | SHIPPED *(inferred)* | 0 / 0 | — |
| `ui-shell-and-results` | Results layout, preview, tray | SUPERSEDED | 0 / 0 | By `202626271510` |
| `CONVENTIONS` | How work orders work now | — | — | Not an order; the rules for orders |

---

## 4. Regenerating the numbers

The Done/Open columns are checkbox counts. From the repo root:

```powershell
Get-ChildItem docs\WORKORDER-*.md | ForEach-Object {
  $t = Get-Content $_ -Raw
  $d = ([regex]::Matches($t, '(?m)^\s*[-*]\s*\[[xX]\]')).Count
  $o = ([regex]::Matches($t, '(?m)^\s*[-*]\s*\[ \]')).Count
  '{0,-58} {1,4} {2,4}' -f $_.Name, $d, $o
}
```

A row whose Open count is zero and whose status is still `RELEASED` or `ACTIVE` is
either finished or lying, and either way somebody should look.

---

## 5. The five open packaging decisions

> **2026-10-04 (owner) - this section was stale; the five decisions below are taken.** The order's own note of 2026-09-20 recorded them on the owner's delegation, and HANDOFF.md says the same: (1) PyInstaller, one-folder; (2) per-user by default, per-machine as an option; (3) the installer asks where the index goes, default `%LOCALAPPDATA%\Leasha\Data`, checked against `REQUIRED_FREE_GB`; (4) no update check inside the app, updates through `winget upgrade` only; (5) Windows 11 and Windows 10 22H2 supported, Windows 11 only tested. Signing: unsigned for the first release, revisited only if the repository goes public. **The one packaging decision still open is the licence of a distributed build** (the 2026-09-27 note below). The text below is left as written.

`202626082213` is the only DRAFT holding decisions nobody can answer from the code.
Listed here because they gate Layer 9 and therefore any release.

1. PyInstaller one-folder versus uv with an embedded Python.
2. Per-user versus per-machine install.
3. The index default location — `%LOCALAPPDATA%\Leasha` is correct for privacy but
   sits on C:, and a 100GB corpus wants 150GB free.
4. The update mechanism.
5. The minimum supported Windows version.

**A sixth decision has moved underneath this order and was never revisited.** It was
written while the repository had no `LICENSE`, and concluded that free code signing
through SignPath — which requires a public codebase under a recognised OSS licence —
was therefore unavailable. `LICENSE` now exists and is MIT. The signing question is
open again.

> **2026-10-11 (owner) - distribution is on again, from GitHub Releases.** "make the distribution available now again from github but the version number may change so make it happen". The installer has in fact been public since the v1.0.2 release (2026-10-09). The website (`leasha.co.uk/app`) downloads through `https://github.com/jayminapatel/Leasha/releases/latest/download/Leasha-Setup.exe`, which names no version: GitHub resolves it to the newest release carrying a file of exactly that name, so every release now uploads its installer a second time as `Leasha-Setup.exe` (`packaging\build.ps1 -Publish`; v1.0.3 was given the copy by hand the same day, SHA256 unchanged). The licence question the note below defers is no longer GPL against commercial PyQt6 - Leasha has run on PySide6 under the LGPL-3.0 since 2026-10-05 - but `docs/THIRD_PARTY_NOTICES.md` names what the LGPL asks of a distributed copy and two of its three items are still open: the licence texts shipped with the installer and a source offer for Qt and FFmpeg (and the x264/x265 question for the `av` build). The note below is left as written.

> **2026-10-04 (owner) - decided: no distribution for now. Leasha is built and run for the owner only, and no copy, packaged or not, goes to anyone else. A build kept for the owner's own use carries no GPL obligation, so the licence question no longer holds Layer 9. It reopens before the first copy is handed to anyone else, and the choice then is GPL-3.0 for distributed builds or a commercial PyQt6 licence.**

**2026-09-27 - the licence of a distributed build is now an open decision too.** The
owner dropped the PySide6 migration (`202626270238`), so Leasha stays on PyQt6 6.11.0,
whose own metadata reads `GPL-3.0-only`. A packaged build handed to anyone else is
therefore a GPL work, while `LICENSE` reads MIT. Nothing is distributed today, so
nothing is wrong yet; but before the first packaged release the owner decides which
licence that build carries (for example GPL for distributed builds, or a commercial
PyQt6 licence). Packaging no longer waits on the migration; it waits on this.

**2026-09-30 - 1b and 1c merged, 9/1 each.** Both were merged straight to `main` as
`bea16e7` on the owner's word, without a PR, and the branch `feat/onnx-everywhere` named in
their rows is deleted. Each order has one open item: 1b §9, a real index run with photo
tags and speech (shared with 1a §3), and 1c §8, real-model checks of one Gemma and one
Llama 3 chat model (downloads approved by the owner the same day).

**2026-09-30, later - 1c shipped, 10/0.** Item 8 closed: both chat formats work on the real
models, neither beats Qwen at Interpret (Gemma offered with a note, Llama not). Two
faults found the same hour and fixed outside any order, as bug fixes: `OnnxLLM` ignored the
model it was handed, and `doctor.py`'s Outlook check *started* Outlook (Settings' health
check and the test suite both run it) - it now reads the registry.

**2026-09-30 - files moved to `archive/`.** The owner asked for unused files to be
archived. `WORKORDER-ui-shell-and-results.md` (row `ui-shell-and-results`, SUPERSEDED) is
now `archive/docs/WORKORDER-ui-shell-and-results.md`; its row is otherwise unchanged. The
other moves, and why each file is unused, are listed in `archive/README.md`.

**2026-09-30, the finishing pass.** 0y shipped (15/0) and 0z went from 0/24 to 22/2; 1a is
dropped on the owner's word. Counts are from §4's command. The `format_eta` defect recorded
in the 2026-09-13 note above ("a separate defect in a separate layer and wants its own fix")
is fixed: `app/ui/presenter/formatting.py` returns "estimating…" for any rate that prints as
0 (`RATE_THAT_PRINTS_AS_ZERO`), pinned in `tests/unit/test_presenter.py`. The rows for 0x,
0u, 0l, 0v, 1b, 0m and the Chat tab are unchanged: what is open in each needs the owner's
machine, data or decision, or is still being measured (0x 5c and 2d, Chat 4b and 4c).

**2026-09-30, later.** 0x is 50/2 (5c ticked). The measurements for 0x 2d and the Chat tab's 4b
and 4c were not taken - the owner stopped testing to run a real index - and each order's
2026-09-30 note gives the commands that remain.
