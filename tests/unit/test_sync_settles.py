"""Contact sync settles: a second sync writes nothing (work order "contact sync that settles", 1w 2a-2c).

Layer: L7

Measured on the owner's book before this order: the Leasha CardDAV book had the same 143 contacts rewritten on
every run until 25 Nov, then the same 62 - each server quirk (a picture re-encoded, a label in another case, a
field the account adds of its own) became a write on every sync.

- 2a: when the account's version is the one Leasha stored, the record is not compared again; and every write
  stores the version the next read returns.
- 2b: a contact pushed to one account in 3 runs in a row with no edit in Leasha between is not pushed again; it is
  named, and a local edit or `settle_again` lets it go.
- 2c: for each kind of fake account, sync twice: the second writes 0.
"""

from __future__ import annotations

import pytest

from app.contacts.card import Card, Field
from tests.unit.accounts_fakes import BatchFakeProvider, FakeProvider, person
from tests.unit.test_contact_sync_engine import World, only
from tests.unit.test_contact_sync_photos import FACE, Reencoding


class VendorFields(FakeProvider):
    """An account that adds a field of its own to every record it stores (an Apple `X-ABUID`, a Google
    resource name), and writes every label in lower case."""

    def _keep(self, card: Card) -> Card:
        out = card.copy()
        out.fields = [Field(f.kind, f.value, f.label.lower(), dict(f.data), f.primary) for f in card.fields
                      if f.kind != "custom" or f.label != "x-vendor-id"]
        out.fields.append(Field("custom", f"v-{len(self.server.recs) + 1}", "x-vendor-id"))
        return out

    def create(self, card: Card) -> tuple[str, str]:
        return super().create(self._keep(card))

    def update(self, remote_id: str, version: str, card: Card) -> str:
        return super().update(remote_id, version, self._keep(card))


class ReadsAnotherVersion(FakeProvider):
    """An account whose write answers one version and whose read answers another for the same record (a Google
    etag depends on the fields asked for; Outlook's changeKey moves again when a picture is put on)."""

    def create(self, card: Card) -> tuple[str, str]:
        rid, _v = super().create(card)
        return rid, "from-the-write"

    def update(self, remote_id: str, version: str, card: Card) -> str:
        super().update(remote_id, version, card)
        return "from-the-write"


class BatchVendorFields(BatchFakeProvider, VendorFields):
    pass


def _world(tmp_path, kind):
    w = World(tmp_path)
    for name in ("Google", "Work"):
        aid = w.account(name)
        server = w.servers[aid]
        w.providers[aid] = {"plain": lambda s: FakeProvider(s), "batch": lambda s: BatchFakeProvider(s),
                            "reencoding": lambda s: Reencoding(s), "vendor": lambda s: VendorFields(s),
                            "batch-vendor": lambda s: BatchVendorFields(s),
                            "another-version": lambda s: ReadsAnotherVersion(s)}[kind](server)
    w.accounts.update_settings(mirror_contacts=True)
    return w


def _book(w, g):
    ann = person("Ann", "Lee", email="ann@x.example", phone="07700 900123")
    ann.fields.append(Field("url", "https://ann.example", "LinkedIn"))
    w.servers[g].add(ann)
    w.servers[g].add(person("Bob", "Ray", email="bob@x.example"))
    w.servers[g].add(person("Cy", "Dee", company="Acme"))


@pytest.mark.parametrize("kind", ["plain", "batch", "reencoding", "vendor", "batch-vendor", "another-version"])
def test_a_second_sync_writes_nothing(tmp_path, kind):
    w = _world(tmp_path, kind)
    try:
        g, m = w.accounts.find("Google").id, w.accounts.find("Work").id
        _book(w, g)
        w.sync()
        cid = w.hub.all_cards()[0][0]
        card = w.hub.get_card(cid)
        card.photo = FACE                                     # a picture to travel, and to be re-encoded
        w.hub.update(cid, card, actor="user")
        w.sync()
        w.sync()                                              # the accounts' own echoes come back here
        writes = {a: len(w.servers[a].writes) for a in (g, m)}
        outs = w.sync()
        assert {a: len(w.servers[a].writes) for a in (g, m)} == writes, kind
        assert all(o.plan.update_out == 0 and o.plan.create_out == 0 for o in outs), kind
        assert all(o.plan.merge_in == 0 for o in outs), kind
    finally:
        w.close()


# ---- 2a ------------------------------------------------------------------------------------------------

@pytest.fixture
def world(tmp_path):
    w = World(tmp_path)
    yield w
    w.close()


def test_a_record_at_the_version_leasha_stored_is_not_compared_again(world):
    g = world.account("Google")
    rid = world.servers[g].add(person("Ann", "Lee", email="ann@x.example"))
    world.sync()
    rec = world.servers[g].recs[rid]
    rec.card.fields.append(Field("custom", "quirk", "X-SERVER-NOTE"))   # the server's own echo, same version
    world.servers[g].seq += 1
    rec.seq = world.servers[g].seq
    out = only(world.sync(), g)
    assert out.plan.merge_in == 0 and out.plan.update_out == 0
    assert not any(f.label == "X-SERVER-NOTE" for f in world.hub.get_card(world.hub.all_cards()[0][0]).fields)


def test_a_record_with_a_new_version_is_still_compared_and_taken(world):
    g = world.account("Google")
    rid = world.servers[g].add(person("Ann", "Lee", email="ann@x.example"))
    world.sync()
    world.servers[g].edit(rid, person("Ann", "Lee", email="ann@x.example", company="Acme"))
    out = only(world.sync(), g)
    assert out.plan.merge_in == 1
    assert world.hub.get_card(world.hub.all_cards()[0][0]).get("company") == "Acme"


def test_a_write_stores_the_version_the_next_read_returns(world):
    g = world.account("Google")
    world.providers[g] = ReadsAnotherVersion(world.servers[g])
    world.servers[g].add(person("Ann", "Lee"))
    world.sync()
    cid = world.hub.all_cards()[0][0]
    card = world.hub.get_card(cid)
    card.scalars["company"] = "Acme"
    world.hub.update(cid, card, actor="user")
    assert only(world.sync(), g).plan.update_out == 1
    link = world.hub.link(cid, g)
    assert link.version_tag == str(world.servers[g].recs[link.remote_id].version)


# ---- 2b ------------------------------------------------------------------------------------------------

def _ping(world, cid, n, actor):
    """A change to the contact: by `account:<id>` it is that account's own echo coming back (the loop)."""
    card = world.hub.get_card(cid)
    card.scalars["company"] = f"Co {n}"
    world.hub.update(cid, card, actor=actor)


def test_a_contact_pushed_three_runs_in_a_row_is_held_named_and_released_by_a_local_edit(world):
    g = world.account("Google")
    world.servers[g].add(person("Ann", "Lee"))
    world.sync()
    cid = world.hub.all_cards()[0][0]
    for n in range(3):                                        # three runs, each pushing an echo from elsewhere
        _ping(world, cid, n, f"account:{g}")
        assert only(world.sync(), g).plan.update_out == 1
    _ping(world, cid, 3, f"account:{g}")
    out = only(world.sync(), g)
    assert out.plan.update_out == 0 and out.plan.not_settling == 1
    assert any(n.startswith("Ann Lee at Google: company") for n in out.plan.names["not_settling"])
    held = world.engine.not_settling()
    assert [(h["contact_id"], h["account_id"]) for h in held] == [(cid, g)] and "company" in held[0]["why"]
    assert out.plan.to_json()["not_settling"] == 1
    assert only(world.sync(), g).plan.update_out == 0         # still held, still named
    _ping(world, cid, 4, "user")                              # the person edits it in Leasha
    assert only(world.sync(), g).plan.update_out == 1
    assert world.engine.not_settling() == []


def test_a_run_that_does_not_push_it_starts_the_count_again(world):
    g = world.account("Google")
    world.servers[g].add(person("Ann", "Lee"))
    world.sync()
    cid = world.hub.all_cards()[0][0]
    for n in range(2):
        _ping(world, cid, n, f"account:{g}")
        world.sync()
    world.sync()                                              # in step: nothing pushed
    for n in range(2, 5):
        _ping(world, cid, n, f"account:{g}")
        assert only(world.sync(), g).plan.update_out == 1    # 1, 2, 3 in a row - not 3, 4, 5


def test_settle_again_lets_a_held_contact_be_written(world):
    g = world.account("Google")
    world.servers[g].add(person("Ann", "Lee"))
    world.sync()
    cid = world.hub.all_cards()[0][0]
    for n in range(4):
        _ping(world, cid, n, f"account:{g}")
        world.sync()
    assert world.engine.not_settling()
    assert world.engine.settle_again(g) == 1
    assert world.engine.not_settling() == []
    assert only(world.sync(), g).plan.update_out == 1


def test_a_dry_run_names_a_held_contact_and_changes_nothing(world):
    g = world.account("Google")
    world.servers[g].add(person("Ann", "Lee"))
    world.sync()
    cid = world.hub.all_cards()[0][0]
    for n in range(4):
        _ping(world, cid, n, f"account:{g}")
        world.sync()
    before = world.store.conn.execute("SELECT push_streak, not_settling FROM contact_links").fetchall()
    world.sync(dry_run=True)
    after = world.store.conn.execute("SELECT push_streak, not_settling FROM contact_links").fetchall()
    assert [tuple(r) for r in before] == [tuple(r) for r in after]



# ---- 4b ------------------------------------------------------------------------------------------------

def test_the_duplicate_scan_runs_again_only_when_the_book_changes(world, monkeypatch):
    from app.contacts import dupes
    scans = []
    real = dupes.scan_duplicates
    monkeypatch.setattr(dupes, "scan_duplicates", lambda *a, **k: scans.append(1) or real(*a, **k))
    g, _m = world.account("Google"), world.account("Work")
    world.servers[g].add(person("Ann", "Lee", email="ann@x.example"))
    world.accounts.update_settings(mirror_contacts=True)
    world.sync()
    first = len(scans)
    world.sync()
    assert len(scans) == first                                # nothing changed: the last answer stands
    cid = world.hub.all_cards()[0][0]
    card = world.hub.get_card(cid)
    card.scalars["company"] = "Acme"
    world.hub.update(cid, card, actor="user")
    world.sync()
    assert len(scans) == first + 1                            # an edit: scanned again
    world.hub.mark_shared(["email:ann@x.example"])
    world.sync()
    assert len(scans) == first + 2                            # a value marked shared: scanned again


def test_an_old_edit_in_the_history_does_not_keep_the_breaker_from_tripping(world):
    # The journal is in milliseconds and the sync log in seconds: compared as they were, every entry a contact
    # ever had read as "edited since", and on the owner's book (merges, clean-ups, enrichment) nothing tripped.
    g = world.account("Google")
    world.servers[g].add(person("Ann", "Lee"))
    world.sync()
    cid = world.hub.all_cards()[0][0]
    _ping(world, cid, 0, "cleanup")
    with world.store.write() as conn:                         # a minute before the loop starts
        conn.execute("UPDATE contact_journal SET at = at - 60000 WHERE actor = 'cleanup'")
    assert only(world.sync(), g).plan.update_out == 1        # the clean-up's own push: 1 in a row
    for n in range(1, 3):
        _ping(world, cid, n, f"account:{g}")
        assert only(world.sync(), g).plan.update_out == 1    # 2, 3
    _ping(world, cid, 3, f"account:{g}")
    assert only(world.sync(), g).plan.not_settling == 1      # the fourth is held


def test_a_held_contact_still_takes_an_edit_pulled_from_another_account(world):
    g, h = world.account("Google"), world.account("Home")
    world.servers[g].add(person("Ann", "Lee", email="ann@x.example"))
    world.sync()
    cid = world.hub.all_cards()[0][0]
    for n in range(4):
        _ping(world, cid, n, f"account:{g}")
        world.sync([g])
    assert world.engine.not_settling(g)
    _ping(world, cid, 9, f"account:{h}")                      # Home's edit, taken into Leasha
    assert only(world.sync([g]), g).plan.update_out == 1      # and carried to Google after all
    assert world.engine.not_settling(g) == []


def test_a_contact_that_does_not_settle_is_named_with_what_diagnose_found(world):
    from app.accounts import probe
    g = world.account("Google")
    world.servers[g].add(person("Ann", "Lee"))
    world.sync()
    cid = world.hub.all_cards()[0][0]
    found = {"ok": True, "units": {"renamed": [{"sent": "LinkedIn", "got": "linkedin", "case_only": True}],
                                   "dropped": [], "reencoded": [], "added": [], "changed": [], "kept": []}}
    world.store.set_state(probe.STATE_KEY.format(account_id=g), __import__("json").dumps(found))
    words = probe.propose(found)["words"]
    for n in range(4):
        _ping(world, cid, n, f"account:{g}")
        out = only(world.sync(), g)
    assert words and any(f"Diagnose found: {words[0]}" in n for n in out.plan.names["not_settling"])
