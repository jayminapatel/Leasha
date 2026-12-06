"""Each account's own fingerprint of a contact (work order "contact sync that settles", 1w 8a-8c).

Layer: L7

Borrowed from vdirsyncer (`sync/__init__.py` `is_changed`, `vobject.py` `IGNORE_PROPS` and `hash_item`): a record
counts as changed only when its version moved AND the hash of its own form, without the server's bookkeeping,
moved. A record re-saved by the account, an etag that depends on the fields asked for, a picture the account
re-encoded once and keeps that way: a new version, the same fingerprint - nothing to merge, nothing to count.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from app.accounts.providers import _common
from app.contacts import vcard
from app.contacts.card import Field
from tests.unit.accounts_fakes import FakeProvider, FakeServer, person
from tests.unit.test_contact_sync_engine import World, only
from tests.unit.test_contact_sync_photos import FACE, Reencoding
from tests.unit.test_provider_google_people import gp, person as gperson, tr  # noqa: F401 - fixtures

CARD = ("BEGIN:VCARD\r\nVERSION:3.0\r\nPRODID:-//Apple Inc.//iCloud Web Address Book 2420B39//EN\r\n"
        "N:Lee;Ann;;;\r\nFN:Ann Lee\r\nEMAIL;type=INTERNET;type=WORK:ann@x.example\r\n"
        "REV:2026-12-06T10:00:00Z\r\nUID:abc\r\nEND:VCARD\r\n")


# ---- 8a: the fingerprint itself --------------------------------------------------------------------------

def test_a_vcard_resaved_by_the_server_has_the_same_fingerprint():
    resaved = (CARD.replace("2420B39", "2501A11").replace("REV:2026-12-06T10:00:00Z", "REV:2026-12-07T08:00:00Z")
               .replace("UID:abc\r\n", "UID:abc\r\nX-FC-CLUSTER-ID:99\r\n"))
    assert vcard.fingerprint(resaved) == vcard.fingerprint(CARD)


def test_a_folded_line_is_the_same_line():
    assert vcard.fingerprint(CARD.replace("FN:Ann Lee", "FN:Ann L\r\n ee")) == vcard.fingerprint(CARD)


def test_a_vcard_whose_content_changed_has_another_fingerprint():
    assert vcard.fingerprint(CARD.replace("ann@x.example", "ann@y.example")) != vcard.fingerprint(CARD)
    assert vcard.fingerprint(CARD, "groups:a") != vcard.fingerprint(CARD, "groups:b")   # its groups count


def test_a_json_record_without_its_etag_and_metadata_is_what_is_hashed():
    a = {"resourceName": "people/c1", "etag": "e1", "metadata": {"sources": [{"etag": "s1"}]},
         "names": [{"givenName": "Ann", "metadata": {"primary": True, "source": {"etag": "x"}}}]}
    b = {"resourceName": "people/c1", "etag": "e2", "metadata": {"sources": [{"etag": "s2"}]},
         "names": [{"givenName": "Ann", "metadata": {"primary": True, "source": {"etag": "y"}}}]}
    assert _common.json_fingerprint(a) == _common.json_fingerprint(b)
    b["names"][0]["givenName"] = "Anne"
    assert _common.json_fingerprint(a) != _common.json_fingerprint(b)
    g1 = {"id": "x", "changeKey": "k1", "@odata.etag": "W/1", "lastModifiedDateTime": "t1", "givenName": "Ann"}
    g2 = {"id": "x", "changeKey": "k2", "@odata.etag": "W/2", "lastModifiedDateTime": "t2", "givenName": "Ann"}
    assert _common.json_fingerprint(g1, "Contacts", "m:1") == _common.json_fingerprint(g2, "Contacts", "m:1")
    assert _common.json_fingerprint(g1, "Contacts", "m:1") != _common.json_fingerprint(g2, "Contacts", "m:2")


def test_google_gives_the_same_fingerprint_under_another_etag(gp):  # noqa: F811
    one = gp._remote(gperson(1))
    two = gp._remote(gperson(1, etag="another-mask", metadata={"sources": [
        {"type": "CONTACT", "updateTime": "2026-10-01T10:00:00.123456Z", "etag": "#zz"}]}))
    assert one.fingerprint and one.fingerprint == two.fingerprint and one.version != two.version


# ---- 8b: the engine trusts it ----------------------------------------------------------------------------

class Printed(FakeProvider):
    """An account that names each record's own form: a fingerprint per record, kept on the server, which a test
    moves (a real change) or leaves (a re-save)."""

    def __init__(self, server: FakeServer, *, auto: bool = False) -> None:
        super().__init__(server)
        self.auto = auto

    def _fp(self, rc):
        if rc.card is None:
            return rc
        fps = self.server.__dict__.setdefault("fps", {})
        if self.auto:                                          # the stored form, as the account keeps it
            fps[rc.remote_id] = vcard.fingerprint(vcard.dumps(rc.card))
        return replace(rc, fingerprint=fps.setdefault(rc.remote_id, f"fp-{rc.remote_id}-1"))

    def pull(self, token):
        for page in super().pull(token):
            page.changes = [self._fp(c) for c in page.changes]
            yield page

    def get(self, remote_id):
        rc = super().get(remote_id)
        return self._fp(rc) if rc is not None else None


class PrintedReencoding(Reencoding):
    def get(self, remote_id):
        rc = super().get(remote_id)
        if rc is None or rc.card is None:
            return rc
        return replace(rc, fingerprint=vcard.fingerprint(vcard.dumps(rc.card)))

    def pull(self, token):
        for page in super().pull(token):
            page.changes = [c if c.card is None else replace(c, fingerprint=vcard.fingerprint(vcard.dumps(c.card)))
                            for c in page.changes]
            yield page


@pytest.fixture
def world(tmp_path):
    w = World(tmp_path)
    yield w
    w.close()


def _resave(server, rid, card):
    """The account saves the record again: a new version, and - as the test asks - the same fingerprint."""
    server.edit(rid, card)


def test_a_new_version_with_the_same_fingerprint_is_not_merged_and_the_version_moves(world):
    g = world.account("Google")
    world.providers[g] = Printed(world.servers[g])
    rid = world.servers[g].add(person("Ann", "Lee", email="ann@x.example"))
    world.sync()
    cid = world.hub.all_cards()[0][0]
    quirk = person("Ann", "Lee", email="ann@x.example")
    quirk.fields = [Field(f.kind, f.value, f.label.upper(), dict(f.data), f.primary) for f in quirk.fields]
    quirk.fields.append(Field("custom", "z9", "X-Vendor"))     # label case moved, a vendor field: a re-save
    _resave(world.servers[g], rid, quirk)
    out = only(world.sync(), g)
    assert out.plan.merge_in == 0 and out.plan.update_out == 0
    assert world.engine._churn_hold() is None
    link = world.hub.link(cid, g)
    assert link.version_tag == str(world.servers[g].recs[rid].version)   # only the version moved
    assert not any(f.label == "X-Vendor" for f in world.hub.get_card(cid).fields)


def test_a_new_fingerprint_is_compared_and_taken(world):
    g = world.account("Google")
    world.providers[g] = Printed(world.servers[g])
    rid = world.servers[g].add(person("Ann", "Lee"))
    world.sync()
    world.servers[g].edit(rid, person("Ann", "Lee", company="Acme"))
    world.servers[g].fps[rid] = "fp-changed"
    out = only(world.sync(), g)
    assert out.plan.merge_in == 1
    assert world.hub.get_card(world.hub.all_cards()[0][0]).get("company") == "Acme"
    assert world.hub.link(world.hub.all_cards()[0][0], g).fingerprint == "fp-changed"


def test_an_unknown_fingerprint_falls_back_to_comparing_content(world):
    g = world.account("Google")                                # a FakeProvider gives no fingerprint
    rid = world.servers[g].add(person("Ann", "Lee"))
    world.sync()
    world.servers[g].edit(rid, person("Ann", "Lee", company="Acme"))
    assert only(world.sync(), g).plan.merge_in == 1


def test_a_write_keeps_the_fingerprint_of_the_read_back(world):
    g = world.account("Google")
    world.providers[g] = Printed(world.servers[g], auto=True)
    world.servers[g].add(person("Ann", "Lee"))
    world.sync()
    cid = world.hub.all_cards()[0][0]
    card = world.hub.get_card(cid)
    card.scalars["company"] = "Acme"
    world.hub.update(cid, card, actor="user")
    assert only(world.sync(), g).plan.update_out == 1
    link = world.hub.link(cid, g)
    assert link.fingerprint == world.servers[g].fps[link.remote_id]


def test_a_picture_the_account_reencoded_is_read_as_no_change(world):
    g = world.account("Google")
    world.providers[g] = PrintedReencoding(world.servers[g])
    rid = world.servers[g].add(person("Ann", "Lee"))
    world.sync()
    cid = world.hub.all_cards()[0][0]
    card = world.hub.get_card(cid)
    card.photo = FACE
    world.hub.update(cid, card, actor="user")
    world.sync()                                              # sent; the account keeps it re-encoded
    held = world.servers[g].recs[rid].card.photo
    assert held is not None and held.data != FACE.data
    _resave(world.servers[g], rid, world.servers[g].recs[rid].card.copy())   # re-saved: a new version
    writes = len(world.servers[g].writes)
    out = only(world.sync(), g)
    assert out.plan.merge_in == 0 and out.plan.update_out == 0 and len(world.servers[g].writes) == writes
    assert world.hub.get_card(cid).photo.sha == FACE.sha       # Leasha keeps its own picture


def test_schema_47_adds_the_fingerprint_column(world):
    cols = {r[1] for r in world.store.conn.execute("PRAGMA table_info(contact_links)")}
    assert "fingerprint" in cols
