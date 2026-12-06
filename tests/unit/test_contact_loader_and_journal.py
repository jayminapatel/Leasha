"""Work order contact-sync-that-settles, items 4a, 6a, 6b and 6c.

Layer: L7 (with the store and schema 46 beneath it).

4a: `ContactHub.all_cards` loads the whole book with one query per table instead of four a contact,
and leaves the pictures' bytes in the database when asked (`photos=False`, the duplicate scan).
The cards are the same, in the same order, as the contact-by-contact path.

6a: a journal snapshot names its picture by sha; the bytes are kept once, in
`contact_journal_photos`, and Undo still puts the picture back - for new entries and for entries
written before schema 46, which the migration converts.

6b: `prune_history` forgets journal entries older than the Bin's retention unless an Undo still
needs them, and the pictures nothing names any more; `prune_sync_runs` keeps a run while it is
younger than 90 days or among its account's newest 500.
"""

from __future__ import annotations

import json
import sqlite3

import pytest

from app.contacts import dupes
from app.contacts.card import Card, Field, Photo
from app.contacts.hub import BIN_DAYS, ContactHub
from app.storage import migrations
from app.storage.sqlite_store import SqliteStore

DAY_MS = 86_400_000
A, B, C = b"\x89PNG picture A" * 40, b"\xff\xd8 picture B" * 40, b"GIF89a picture C" * 40


class Clock:
    def __init__(self, ms: int = 1_800_000_000_000) -> None:
        self.ms = ms

    def __call__(self) -> int:
        return self.ms

    @property
    def s(self) -> float:
        return self.ms / 1000.0


@pytest.fixture
def opened(tmp_path):
    store = SqliteStore(tmp_path / "contacts.db").connect()
    clock = Clock()
    yield store, ContactHub(store, clock_ms=clock), clock
    store.close()


def _card(given, family="", *, photo=None, fields=(), groups=(), favourite=False, **scalars):
    return Card(scalars={"given": given, "family": family, **scalars}, fields=list(fields),
                groups=list(groups), favourite=favourite, photo=photo)


def _account(store, name="Work"):
    with store.write() as conn:
        return int(conn.execute("INSERT INTO accounts (provider, address, name, added_at) VALUES (?,?,?,0)",
                                ("carddav", f"{name.lower()}@x.example", name)).lastrowid)


def _book(hub):
    """A varied book: fields of every shape, groups whose names sort differently by case, ties in
    the sort order, a name-only card, a picture shared by two people, one stored with no bytes,
    two certain duplicates and a contact in the Bin."""
    ids = {}
    ids["ann"] = hub.create(_card(
        "Ann", "Lee", company="Acme", title="Boss", notes="likes tea", favourite=True, photo=Photo("image/png", A),
        groups=("zeta", "Family", "alpha"),
        fields=(Field("email", "ann@acme.example", "work", primary=True), Field("email", "ann@home.example", "home"),
                Field("phone", "+44 7700 900123", "mobile", primary=True),
                Field("address", "1 High St", "home", {"street": "1 High St", "city": "Leeds", "country": "UK"}),
                Field("url", "https://ann.example", ""), Field("custom", "blue", "colour"))))
    ids["ann2"] = hub.create(_card("Ann", "Lee", photo=Photo("image/png", A),
                                   fields=(Field("email", "ann@acme.example", "other"),)))
    ids["bob1"] = hub.create(_card("Bob", "Same", fields=(Field("phone", "+44 7700 900999", "work"),),
                                   groups=("Family",)))
    ids["bob2"] = hub.create(_card("Bob", "Same", photo=Photo("image/jpeg", B)))
    ids["name_only"] = hub.create(_card("Cy"))
    ids["empty_photo"] = hub.create(_card("Di", "Dot", photo=Photo("image/gif", b"")))
    ids["binned"] = hub.create(_card("Ed", "Gone", photo=Photo("image/png", C),
                                     fields=(Field("email", "ed@x.example", "work"),), groups=("alpha",)))
    hub.delete(ids["binned"])
    ids["company"] = hub.create(_card("", "", company="Zed Ltd", fields=(Field("phone", "0113 496 0000", "work"),)))
    return ids


def _old_all_cards(hub, include_bin=False):
    """`all_cards` as it was before 4a: the id list, then `get_card` for each."""
    ids = [r[0] for r in hub.conn.execute(
        "SELECT id FROM contacts" + ("" if include_bin else " WHERE deleted_at IS NULL") + " ORDER BY sort_key")]
    return [(i, c) for i in ids if (c := hub.get_card(i)) is not None]


def _without_bytes(card):
    out = card.copy()
    if card.photo is not None:
        out.photo = Photo(card.photo.mime, b"", tag=card.photo.sha if card.photo.data else "")
    return out


# -- 4a: the set-based loader ---------------------------------------------------------------

@pytest.mark.parametrize("include_bin", [False, True])
def test_the_set_based_loader_gives_the_same_cards_in_the_same_order(opened, include_bin):
    _store, hub, _clock = opened
    _book(hub)
    old = _old_all_cards(hub, include_bin)
    assert len(old) == (8 if include_bin else 7)
    assert hub.all_cards(include_bin=include_bin) == old


@pytest.mark.parametrize("include_bin", [False, True])
def test_without_photos_only_the_bytes_differ(opened, include_bin):
    _store, hub, _clock = opened
    _book(hub)
    old = _old_all_cards(hub, include_bin)
    new = hub.all_cards(include_bin=include_bin, photos=False)
    assert [i for i, _ in new] == [i for i, _ in old]
    assert [c for _, c in new] == [_without_bytes(c) for _, c in old]
    for (_, n), (_, o) in zip(new, old):
        assert (n.photo is None) == (o.photo is None)
        if o.photo is not None:
            assert not n.photo.data
            assert (n.photo.sha, n.photo.ident, n.to_json()) == (o.photo.sha, o.photo.ident, o.to_json())


def test_the_duplicate_scan_finds_the_same_groups_without_the_bytes(opened):
    _store, hub, _clock = opened
    _book(hub)

    def scan(items):
        groups = dupes.scan_duplicates(items, hub.rejected_pairs(), hub.region, hub.shared_values())
        return [(g.ids, g.reasons, g.confidence, g.safe) for g in groups], \
            [g.ids for g in dupes.safe_groups(groups)]

    found = scan(hub.all_cards())
    assert found[0], "the book holds duplicates to find"
    assert scan(hub.all_cards(photos=False)) == found


def test_a_card_read_without_its_bytes_written_back_keeps_the_picture(opened):
    _store, hub, _clock = opened
    ids = _book(hub)
    card = dict(hub.all_cards(photos=False))[ids["ann"]]
    assert hub.update(ids["ann"], card) is False, "nothing changed"
    card.scalars["title"] = "Chief"
    assert hub.update(ids["ann"], card) is True
    assert hub.get_card(ids["ann"]).photo == Photo("image/png", A)


# -- 6a: pictures in the journal by sha ------------------------------------------------------

def _rows(hub):
    return hub.conn.execute("SELECT id, before, after FROM contact_journal ORDER BY id").fetchall()


def test_the_journal_names_pictures_by_sha_and_keeps_the_bytes_once(opened):
    _store, hub, _clock = opened
    cid = hub.create(_card("Ann", "Lee", photo=Photo("image/png", A)))
    hub.update(cid, _card("Ann", "Lee", photo=Photo("image/jpeg", B)))
    hub.update(cid, _card("Ann", "Leigh", photo=Photo("image/jpeg", B)))
    for row in _rows(hub):
        assert "b64" not in (row["before"] or "") + (row["after"] or "")
    update = json.loads(_rows(hub)[1]["before"])
    assert update["photo"] == {"mime": "image/png", "sha": Photo("image/png", A).sha}
    kept = dict(hub.conn.execute("SELECT sha, data FROM contact_journal_photos").fetchall())
    assert kept == {Photo("", A).sha: A, Photo("", B).sha: B}


def test_undo_puts_the_picture_back_for_a_new_entry(opened):
    _store, hub, _clock = opened
    cid = hub.create(_card("Ann", "Lee", photo=Photo("image/png", A)))
    hub.update(cid, _card("Ann", "Lee", photo=Photo("image/jpeg", B)))
    jid = hub.history(cid)[0].id
    assert hub.undo_entry(jid).undone == 1
    assert hub.get_card(cid).photo == Photo("image/png", A)
    hub.update(cid, _card("Ann", "Lee"))                       # the picture taken away ...
    assert hub.get_card(cid).photo is None
    assert hub.undo_entry(hub.history(cid)[0].id).undone == 1  # ... and given back
    assert hub.get_card(cid).photo == Photo("image/png", A)


def _back_to_schema_45(path):
    """Turn a schema-46 file into what schema 45 wrote: base64 pictures in the journal, no side table,
    none of the three `contact_links` columns."""
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    kept = {r["sha"]: (r["mime"], bytes(r["data"])) for r in conn.execute("SELECT * FROM contact_journal_photos")}
    import base64  # noqa: PLC0415

    def legacy(text):
        if not text:
            return text
        snap = json.loads(text)
        if snap.get("photo"):
            mime, data = kept[snap["photo"]["sha"]]
            snap["photo"] = {"mime": snap["photo"]["mime"], "b64": base64.b64encode(data).decode("ascii")}
        return json.dumps(snap)

    for r in conn.execute("SELECT id, before, after FROM contact_journal").fetchall():
        conn.execute("UPDATE contact_journal SET before = ?, after = ? WHERE id = ?",
                     (legacy(r["before"]), legacy(r["after"]), r["id"]))
    conn.execute("DROP TABLE contact_journal_photos")
    for col in ("push_streak", "push_streak_run", "not_settling"):
        conn.execute(f"ALTER TABLE contact_links DROP COLUMN {col}")
    conn.execute("UPDATE schema_version SET version = 45 WHERE id = 1")
    conn.commit()
    assert conn.execute("SELECT COUNT(*) FROM contact_journal WHERE before LIKE '%\"b64\"%'").fetchone()[0] > 0
    conn.close()


def test_schema_46_moves_old_journal_pictures_aside_and_undo_still_restores_them(tmp_path):
    assert migrations.MIGRATIONS[46].__name__ == "_v46_contact_sync_that_settles"
    assert migrations.CURRENT_VERSION >= 46
    path = tmp_path / "index.db"
    store = SqliteStore(path).connect()
    hub = ContactHub(store)
    cid = hub.create(_card("Ann", "Lee", photo=Photo("image/png", A)))
    hub.update(cid, _card("Ann", "Lee", photo=Photo("image/jpeg", B)))
    jid = hub.history(cid)[0].id
    hub.set_link(cid, _account(store), remote_id="r-1")
    store.close()
    _back_to_schema_45(path)

    store = SqliteStore(path).connect()
    try:
        assert migrations.read_version(store.conn) == migrations.CURRENT_VERSION
        hub = ContactHub(store)
        for row in _rows(hub):
            assert "b64" not in (row["before"] or "") + (row["after"] or "")
        assert json.loads(store.conn.execute("SELECT before FROM contact_journal WHERE id = ?", (jid,))
                          .fetchone()[0])["photo"] == {"mime": "image/png", "sha": Photo("", A).sha}
        kept = dict(store.conn.execute("SELECT sha, data FROM contact_journal_photos").fetchall())
        assert kept == {Photo("", A).sha: A, Photo("", B).sha: B}
        link = store.conn.execute("SELECT push_streak, push_streak_run, not_settling FROM contact_links "
                                  "WHERE contact_id = ?", (cid,)).fetchone()
        assert tuple(link) == (0, 0, "")
        assert hub.undo_entry(jid).undone == 1
        assert hub.get_card(cid).photo == Photo("image/png", A)
    finally:
        store.close()


def test_schema_46_is_idempotent_and_leaves_a_converted_entry_alone():
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE contact_links (id INTEGER PRIMARY KEY, contact_id INTEGER)")
    conn.execute("CREATE TABLE contact_journal (id INTEGER PRIMARY KEY, before TEXT, after TEXT)")
    conn.execute("INSERT INTO contact_links (contact_id) VALUES (1)")
    import base64  # noqa: PLC0415
    old = json.dumps({"card": {}, "photo": {"mime": "image/png", "b64": base64.b64encode(A).decode()}})
    conn.execute("INSERT INTO contact_journal (before, after) VALUES (?, NULL)", (old,))
    conn.execute("INSERT INTO contact_journal (before, after) VALUES (NULL, ?)", (json.dumps({"photo": None}),))
    migrations._v46_contact_sync_that_settles(conn)
    first = conn.execute("SELECT before, after FROM contact_journal ORDER BY id").fetchall()
    migrations._v46_contact_sync_that_settles(conn)                 # again: nothing more to do
    assert conn.execute("SELECT before, after FROM contact_journal ORDER BY id").fetchall() == first
    assert json.loads(first[0][0])["photo"] == {"mime": "image/png", "sha": Photo("", A).sha}
    assert first[1] == (None, json.dumps({"photo": None}))
    assert conn.execute("SELECT sha, mime, data FROM contact_journal_photos").fetchall() == \
        [(Photo("", A).sha, "image/png", A)]
    assert conn.execute("SELECT push_streak, push_streak_run, not_settling FROM contact_links").fetchone() == \
        (0, 0, "")


# -- 6b: pruning ------------------------------------------------------------------------------

def _run(store, account_id, started_s, *, status="ok"):
    with store.write() as conn:
        return int(conn.execute("INSERT INTO sync_runs (account_id, kind, started_at, status) VALUES (?,?,?,?)",
                                (account_id, "contacts", int(started_s), status)).lastrowid)


def _journal_ids(hub):
    return {r[0] for r in hub.conn.execute("SELECT id FROM contact_journal")}


def test_old_entries_go_and_recent_ones_stay(opened):
    _store, hub, clock = opened
    cid = hub.create(_card("Ann", "Lee"))
    old = _journal_ids(hub)
    clock.ms += (BIN_DAYS + 5) * DAY_MS
    hub.update(cid, _card("Ann", "Leigh"))
    recent = _journal_ids(hub) - old
    assert hub.prune_history()["journal"] == len(old)
    assert _journal_ids(hub) == recent


def test_entries_a_listed_sync_run_needs_stay(opened):
    store, hub, clock = opened
    acc = _account(store)
    listed = _run(store, acc, clock.s)
    gone = _run(store, acc, clock.s)
    kept = hub.create(_card("Ann", "Lee"), sync_id=listed)
    hub.create(_card("Bob", "Bell"), sync_id=gone)
    with store.write() as conn:
        conn.execute("DELETE FROM sync_runs WHERE id = ?", (gone,))     # no longer listed
    clock.ms += (BIN_DAYS + 5) * DAY_MS
    hub.prune_history()
    assert [(r.contact_id, r.sync_id) for r in (hub.journal_entry(j) for j in _journal_ids(hub))] == [(kept, listed)]
    assert hub.undo_sync(listed).undone == 1                            # the run can still be undone
    assert hub.get_row(kept) is None or hub.get_row(kept).deleted_at is not None


def test_what_undo_of_a_merge_or_a_restore_from_the_bin_needs_stays(opened):
    _store, hub, clock = opened
    a = hub.create(_card("Ann", "Lee", fields=(Field("email", "ann@x.example", "work"),)))
    b = hub.create(_card("Ann", "Lee", fields=(Field("email", "ann@x.example", "home"),)))
    hub.merge(a, [b])
    binned = hub.create(_card("Cy", "Cox"))
    hub.delete(binned)
    clock.ms += (BIN_DAYS + 5) * DAY_MS
    hub.prune_history()
    actions = {(r[0], r[1]) for r in hub.conn.execute("SELECT contact_id, action FROM contact_journal")}
    assert actions == {(a, "merge"), (b, "merged"), (binned, "delete")}
    assert hub.restore(binned) is True
    assert hub.unmerge(b).restored == b


def test_pictures_no_entry_names_go(opened):
    _store, hub, clock = opened
    cid = hub.create(_card("Ann", "Lee", photo=Photo("image/png", A)))
    hub.update(cid, _card("Ann", "Lee", photo=Photo("image/png", B)))
    clock.ms += (BIN_DAYS + 5) * DAY_MS
    hub.update(cid, _card("Ann", "Lee", photo=Photo("image/png", C)))       # names B (before) and C (after)
    removed = hub.prune_history()
    assert removed["pictures"] == 1
    kept = {r[0] for r in hub.conn.execute("SELECT sha FROM contact_journal_photos")}
    assert kept == {Photo("", B).sha, Photo("", C).sha}
    assert hub.undo_entry(hub.history(cid)[0].id).undone == 1
    assert hub.get_card(cid).photo == Photo("image/png", B)


def test_sync_runs_keep_ninety_days_or_five_hundred_per_account_whichever_keeps_more(opened):
    store, hub, clock = opened
    busy, quiet = _account(store, "Busy"), _account(store, "Quiet")
    old_s = clock.s - 100 * 86_400
    busy_runs = [_run(store, busy, old_s) for _ in range(520)]
    quiet_old = [_run(store, quiet, old_s) for _ in range(3)]
    stuck = _run(store, quiet, old_s, status="running")
    recent = [_run(store, busy, clock.s - 86_400) for _ in range(10)]
    assert hub.prune_sync_runs() == 30
    left = {r[0] for r in store.conn.execute("SELECT id FROM sync_runs")}
    # Busy: its 10 recent runs (younger than 90 days) and the newest 500 overall - 490 old ones
    assert left >= set(recent) and left & set(busy_runs) == set(busy_runs[-490:])
    assert left >= set(quiet_old) | {stuck}                  # Quiet holds far fewer than 500


def test_sync_runs_rule_with_a_small_limit(opened):
    store, hub, clock = opened
    acc = _account(store)
    old = [_run(store, acc, clock.s - 100 * 86_400) for _ in range(3)]
    young = [_run(store, acc, clock.s - 10 * 86_400) for _ in range(3)]
    assert hub.prune_sync_runs(per_account=2) == 3
    assert {r[0] for r in store.conn.execute("SELECT id FROM sync_runs")} == set(young)
    assert not set(old) & {r[0] for r in store.conn.execute("SELECT id FROM sync_runs")}
