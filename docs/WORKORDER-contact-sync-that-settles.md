# Work order (One thread): contact sync that settles - no loops, no storms, faster

**Doc version:** 1.3 · **Updated:** 2026-12-06 · **Applies to:** app v1.2.0
**Thread:** One thread, branch `fix/contact-sync-photos` (`app/accounts/engine.py`, `app/accounts/service.py`,
`app/accounts/policy.py`, `app/accounts/providers/carddav.py`, `app/contacts/hub.py`, `app/ui/account_scheduler.py`,
`tests/unit/`, the docs)

**Status:** BUILT 2026-12-06 on branch `fix/contact-sync-photos`, 15 / 27 (open: 2d, 5a, 8-10); 8-10 built on `feat/contact-sync-fingerprint-probe-alerts`, 25 / 27 (open: 2d, 5a). RELEASED by the owner 2026-12-06 - relayed by the review session "Contacts sync and management review"
("give a workorder to the contact fix thread to fix all of it and continue"), then said in this thread: "build all and
test all together". Everything is built first and tested in one pass at the end (`CLAUDE.md`, 2026-10-13).

**Evidence.** Measured read-only by the review session on a copy of the owner's backup
`D:\LeashaIndex\Data\backups\contacts\contacts-20261205-214345-daily.db`, against the code as of 14:50 on 2026-12-06.
The same day, before this order, this branch fixed the picture dropped from the merge base, label case, vCard IM, the
delete-versus-edit loop, pictures for Google, Outlook and iCloud, the mirror held back by 36 duplicate groups, and the
Sync window's step-by-step progress (see `CHANGELOG.md`, 2026-12-06).

---

## 1. The scheduler's catch-up storm

About 8,500 runs were triggered as "schedule (catch-up)": 2,819 on 24 Oct and 562 on 25 Oct ended failed
(`ERR_ACCOUNT_UNREACHABLE`); 3,053 on 26 Oct, 1,496 on 27 Oct and 148 on 1 Nov ended held (`ERR_SYNC_CHANGES_HELD`).
Each pulled all four accounts. `policy.catch_up_due` looks only at `last_success`; it ignores `last_attempt`,
`MIN_GAP_S` and the backoff in `next_attempt_at`, so a run that ends held or failed is due again at the next tick.

- [x] **1a** Catch-up runs once per opened window, and never inside `MIN_GAP_S` or the backoff.
*Note 2026-12-06: built for the changes-held guard (`ERR_SYNC_CHANGES_HELD`). A run whose deletes the brake
held keeps its schedule: its adds and edits are written, only its deletes wait for Allow (1t D2).*

- [x] **1b** A held run does not re-run on a schedule at all until the person presses Allow.
- [x] **1c** Test: a simulated day with every run ending held or failed starts at most one catch-up plus the
  schedule's own slots.

## 2. Version first, then content

`_inbound` compares normalised content on every pull and never short-circuits on the version tag, so each server
quirk becomes a write loop. The Leasha CardDAV book rewrote the same 143 contacts on every run until 25 Nov, then the
same 62 (19 of the last 40 runs, 35-115 s each).

- [x] **2a** When a link is synced and the account's version equals the tag Leasha stored (from its own write or
  read-back), return before any content comparison. Every write path stores the tag the server returns next.
*Note 2026-12-06: "no Leasha-side edit" is built as no journal entry by anyone but that account since the
count's last run - an edit pulled from another account also lets the contact through, so a held contact still
carries other accounts' changes (the review session's finding). Cleared by hand with `leasha contacts settle-again`.*

- [x] **2b** Circuit breaker: a contact pushed to the same account in 3 consecutive runs with no Leasha-side edit
  between stops being pushed, is named in the sync log as "not settling at <account>" with its last difference by
  unit, and clears on the next local edit or by hand.
- [x] **2c** Convergence tests: for each provider fake, sync twice and the second writes 0. Fakes that re-encode
  pictures, change label case and add vendor fields.
- [ ] **2d** On the owner's data: the second Sync now after this branch shows `update_out` 0 for all four accounts.
  Needs the owner's accounts: UNVERIFIED until run.

## 3. CardDAV writes in parallel

`_many` and `delete_many` write one request at a time at about 0.5 s each: 790 deletes took 422 s (Leasha book) and
475 s (iCloud) on 25 Nov.

- [x] **3a** A small pool, 4 connections by default as a setting, falling back to 1 on a 429 or 503. Per-contact
  results kept, in order.
*Note 2026-12-06: measured with a simulated-latency CardDAV fake's own timings (0.05 s a request), not the
transport meter: 40 deletes 2.02 s on 1 connection, 0.51 s on 4. The real servers are not measured.*

- [x] **3b** Measured before and after with the transport meter. Whether iCloud tolerates 4 connections is
  UNCONFIRMED until measured.

## 4. The duplicate scan before every multi-account sync

`_safe_duplicates` scans `hub.all_cards()` on every sync: 3.0 s on the backup copy, 2.6 s of it in `all_cards` (four
queries per contact plus the picture blob).

- [x] **4a** `all_cards` gets a set-based loader: one query per table, no picture bytes unless asked for.
*Note 2026-12-06: keyed by the contacts' count, the sum of `rev` and the highest id (not `max(rev)`, which does
not move when an older contact is edited), with the rejected pairs, the shared values and the region.*

- [x] **4b** The safe-group result is cached, keyed by the contacts' `max(rev)` and the rejected and shared state.

## 5. The certain duplicates

36 certain groups (152 in all). Since 2026-12-06 they no longer hold back the other contacts' copy to every account;
they still wait to be merged.

- [ ] **5a** Offer the owner "Merge all safe matches" (`leasha contacts merge-safe`), asked first because it changes
  their live data, with a backup taken first and the Undo path named.

## 6. The contact journal is never pruned

68 MB of the 97 MB backup, 30,494 entries for 1,637 contacts, oldest 2026-10-11. `hub.snapshot` puts the whole
picture as base64 into both before and after of every update (10.4 MB in all).

- [x] **6a** The journal stores the picture's sha; picture bytes are kept once, in a side table by sha, so Undo still
  restores them.
- [x] **6b** Journal entries older than the Bin's retention are pruned, except those Undo of a still-listed sync run
  needs. `sync_runs` keeps the last 90 days or 500 runs per account.
- [x] **6c** A migration test, and a test that Undo still restores a picture.

## 7. Close-out

- [x] **7a** `scripts/run_suite.py --affected`, then the full suite, green, before a merge.
- [x] **7b** `HANDOFF.md` (the catch-up storm, the journal growth), `CHANGELOG.md` and the docs say what is true now.

---

*Added 2026-12-06: items 8-10, released by the owner ("Yes, send them") and relayed by the review session
"Contacts sync and management review". Borrowed from cutzenfriend/cardAndCalSyncer and vdirsyncer: read from
vdirsyncer's own code (`vdirsyncer/sync/__init__.py`, `is_changed`; `vobject.py`, `IGNORE_PROPS`, `hash_item`), an
item counts as changed only when its etag changed and the hash of its normalised raw text changed; the normalisation
drops server-written properties such as PRODID and REV; only etags are listed, and only items whose etag moved are
fetched. Not taken: their pairwise whole-item overwrite (no field merge, no undo), and the Fix UIDs and Google-trash
tools.*

## 8. Each account's own fingerprint (refines 2a)

- [x] **8a** On each `contact_links` row, a hash of the account's own raw representation as last received or read
  back: vCard text without PRODID, REV and the server's own X- properties for CardDAV; canonical JSON of the record
  without metadata and etag for Google and Graph.
- [x] **8b** On a pull: the same etag is unchanged. A different etag with the same hash is unchanged too: the
  version tag moves, no merge, no churn count. Only a different hash goes on to the `units()` merge.
- [x] **8c** Tests: a re-encoded picture, a label case change and a changed etag mask are each read as no change.

## 9. A Diagnose probe for each account

Accounts > account > Diagnose, and `leasha accounts diagnose <account>`.

- [x] **9a** Write a throwaway contact ("Leasha probe <timestamp>", a picture, mixed-case labels, two emails marked
  primary, a custom field, a long uid where the protocol takes one), read it back, delete it. Report by unit what the
  account dropped, renamed, re-encoded or added. Whether a contact imported with its original long uid fails at
  iCloud is UNCONFIRMED; the probe says.
*Note 2026-12-06: the proposal is words and a dict the person reads; nothing turns an account's options into
a connector's capabilities yet, so a confirmed proposal cannot be stored - that would be a new order. The result
is named beside a contact that does not settle ("Diagnose found: ...").*

- [x] **9b** The result is stored per account, used to propose capability settings the person confirms, and shown in
  the sync log when a contact does not settle (2b).
- [x] **9c** It writes to a live account, so it runs only when the person asks, and the delete is verified.
- [x] **9d** Tests with fakes that rewrite labels, re-encode pictures and drop fields.

## 10. Alerts on count drift and recovery

*Note 2026-12-06: the tray notice goes under the existing "an account has failed for 24 hours" switch (no
switch of its own), and the notice is in the run's names and the Sync window, not in the saved run's plan.*

- [x] **10a** The check after each sync already counts both sides. One notice (tray or toast, and the sync log) when
  an account's `in_step` turns false for 2 runs in a row; one when it comes back in step.
- [x] **10b** A notice is never repeated while the state has not changed.
- [x] **10c** Tests of the transitions.
