"""Diagnose: a probe of what one contacts account does to a contact (WO contact sync that settles, items 9a-9d).

Layer: L7

9a  A throwaway contact ("Leasha probe <timestamp>", a picture, mixed-case labels, two primary emails, a custom
    field, a long uid where the protocol takes one) is written, read back and deleted; the report is by unit -
    dropped, renamed, re-encoded, added. The iCloud long-uid question stays UNCONFIRMED unless the probe shows it.
9b  The result is stored per account and turned into proposed capability settings, in words, that nothing applies.
9c  It writes to a live account, so the delete is always tried - even when the read-back fails - and verified; a
    delete that fails names the contact so the person can remove it. It writes nothing while the account syncs.
9d  Fakes that rewrite labels to lower case, re-encode pictures, drop custom fields, and fail the delete.

No test opens a connection: every account here is a fake.
"""

from __future__ import annotations

import argparse
import json

import pytest

from app.accounts import probe
from app.accounts.provider import RemoteContact
from app.accounts.secrets import SecretStore
from app.accounts.service import AccountService
from app.contacts import vcard
from app.contacts.card import ALL_CAPS, KINDS, Capabilities, Card, Field, Photo
from app.core.errors import AppErrorException, make_error
from tests.unit.accounts_fakes import FakeProvider, FakeServer
from tests.unit.accounts_ui_fakes import MemoryKeyring
from tests.unit.test_contact_sync_engine import World

NOW = 1_765_000_000.0


def _refused() -> AppErrorException:
    return AppErrorException(make_error("ERR_ACCOUNT_REJECTED", "fake", account="F", reason="no"))


class Shaping(FakeProvider):
    """An account that does to a contact what real ones do: lower-cases labels (vCard), re-encodes a picture
    (Google, Outlook, iCloud), drops custom fields, forgets the primary flag, adds a value of its own."""

    def __init__(self, server: FakeServer, caps: Capabilities = ALL_CAPS, *, lower: bool = False,
                 reencode: bool = False, drop_custom: bool = False, drop_primary: bool = False,
                 adds: bool = False, fail_delete: bool = False, fail_read: bool = False) -> None:
        super().__init__(server, caps)
        self.lower, self.reencode, self.drop_custom = lower, reencode, drop_custom
        self.drop_primary, self.adds, self.fail_delete, self.fail_read = drop_primary, adds, fail_delete, fail_read
        self.deletes: list[str] = []
        self.gets: list[str] = []

    def _store(self, card: Card) -> Card:
        out = card.copy()
        out.fields = [Field(f.kind, f.value, f.label.lower() if self.lower else f.label, dict(f.data),
                            False if self.drop_primary else f.primary)
                      for f in card.fields if not (self.drop_custom and f.kind == "custom")]
        if self.adds:
            out.fields.append(Field("url", "https://account.example/p/1", "profile"))
        if card.photo is not None and self.reencode:
            out.photo = Photo("image/jpeg", card.photo.data + b"~re-encoded")
        return out

    def create(self, card):
        return super().create(self._store(card))

    def get(self, remote_id):
        self.gets.append(remote_id)
        if self.fail_read and len(self.gets) == 1:
            raise _refused()
        return super().get(remote_id)

    def delete(self, remote_id, version):
        self.deletes.append(remote_id)
        if self.fail_delete:
            raise _refused()
        super().delete(remote_id, version)


class UidBook(Shaping):
    """A CardDAV-shaped fake: the connector's own PUT, so a contact can be written under a uid of the probe's
    choosing. `shorten` keeps only the first 36 characters of the uid; `refuse` refuses the long-uid write."""

    def __init__(self, server: FakeServer, *, shorten: bool = False, refuse: bool = False, **kw) -> None:
        super().__init__(server, **kw)
        self.files: dict[str, str] = {}
        self.shorten, self.refuse = shorten, refuse
        self.puts: list[str] = []

    def _ensure_book(self) -> str:
        return "book"

    def _body_for(self, card: Card, uid: str) -> bytes:
        return vcard.dumps(card, version="3.0", uid=uid).encode("utf-8")

    def _put(self, name: str, body: bytes, extra: dict) -> str:
        self.puts.append(name)
        if self.refuse:
            raise _refused()
        text = body.decode("utf-8")
        if self.shorten:
            uid = probe._uid_in(text)
            text = text.replace("\r\n ", "").replace(uid, uid[:36])
        self.files[name] = text
        return "e1"

    def _head(self, name: str):
        return ("e1", self.files[name]) if name in self.files else None

    def get(self, remote_id):
        if remote_id in self.files:
            return RemoteContact(remote_id, "e1", Card(scalars={"given": "held"}))
        if remote_id.endswith(".vcf"):
            return None
        return super().get(remote_id)

    def delete(self, remote_id, version):
        if remote_id in self.files:
            self.deletes.append(remote_id)
            del self.files[remote_id]
            return
        super().delete(remote_id, version)


def _run(provider, **kw):
    return probe.diagnose(provider, "GB", now=NOW, account="Acct", **kw)


def _units(result, what):
    return result["units"][what]


# -- 9a: the contact and the report by unit ----------------------------------------------------------------------

def test_the_probe_contact_carries_what_sync_trips_on():
    card = probe.probe_card(NOW)
    assert card.get("given").startswith("Leasha probe ")
    assert card.photo is not None and card.photo.data.startswith(b"\x89PNG")
    labels = {f.label for f in card.fields}
    assert {"Mobile", "LinkedIn"} <= labels
    assert len([f for f in card.values("email") if f.primary]) == 2
    assert card.values("custom")


def test_an_account_that_keeps_everything_reports_nothing_lost_and_deletes_it():
    server = FakeServer()
    p = Shaping(server)
    r = _run(p)
    assert r["ok"] and r["read_back"] and r["delete_verified"] and not r["left_behind"]
    for what in ("dropped", "renamed", "reencoded", "added", "changed"):
        assert _units(r, what) == [], what
    assert "photo" in _units(r, "kept")
    assert server.live() == {}                                    # nothing left at the account
    assert probe.propose(r)["words"] == ["This account kept everything it was sent, as sent."]


def test_labels_written_back_in_lower_case_are_reported_as_renamed_by_case():
    r = _run(Shaping(FakeServer(), lower=True))
    renamed = {x["sent"]: x for x in _units(r, "renamed")}
    assert renamed["Mobile"]["got"] == "mobile" and renamed["Mobile"]["case_only"]
    assert renamed["LinkedIn"]["got"] == "linkedin"
    assert _units(r, "dropped") == []
    prop = probe.propose(r)
    assert "Labels come back lower case." in prop["words"]
    assert prop["settings"]["labels"] == "lower case"


def test_a_re_encoded_picture_is_reported_as_re_encoded_not_dropped():
    r = _run(Shaping(FakeServer(), reencode=True))
    [item] = _units(r, "reencoded")
    assert item["kind"] == "photo" and item["sent"] != item["got"] and item["got_bytes"] > item["sent_bytes"]
    assert not any(d["kind"] == "photo" for d in _units(r, "dropped"))
    prop = probe.propose(r)
    assert prop["settings"]["pictures"] == "re-encoded"
    assert any("Pictures are re-encoded" in w for w in prop["words"])


def test_a_dropped_custom_field_is_reported_and_proposed():
    r = _run(Shaping(FakeServer(), drop_custom=True))
    assert [d["kind"] for d in _units(r, "dropped")] == ["custom"]
    prop = probe.propose(r)
    assert prop["settings"]["drops"] == ["custom"]
    assert "This account drops custom fields." in prop["words"]
    assert prop["applied"] is False


def test_a_lost_primary_flag_and_a_value_the_account_added_are_reported():
    r = _run(Shaping(FakeServer(), drop_primary=True, adds=True))
    flags = [c for c in _units(r, "changed") if c["what"] == "primary"]
    assert {c["kind"] for c in flags} == {"email", "phone"} and len(flags) == 3
    [added] = _units(r, "added")
    assert added["kind"] == "url" and "account.example" in added["got"]
    prop = probe.propose(r)
    assert prop["settings"]["primary"] is False and prop["settings"]["adds"] == ["url"]


def test_what_the_account_cannot_hold_by_design_is_not_expected_back():
    caps = Capabilities(kinds=frozenset(KINDS) - {"custom"})
    r = _run(Shaping(FakeServer(), caps, drop_custom=True))
    assert _units(r, "dropped") == []
    assert any(k.startswith("f:custom:") for k in _units(r, "outside_caps"))


# -- 9c: the delete is always tried, and verified -----------------------------------------------------------------

def test_the_delete_is_tried_and_verified_even_when_the_read_back_fails():
    server = FakeServer()
    p = Shaping(server, fail_read=True)
    r = _run(p)
    assert not r["read_back"] and not r["ok"]
    assert p.deletes == [r["remote_id"]]
    assert r["deleted"] and r["delete_verified"] and not r["left_behind"]
    assert server.live() == {}
    assert len(p.gets) == 2                                        # the read back, then the check after the delete


def test_a_failed_delete_is_reported_loudly_with_the_contacts_name():
    server = FakeServer()
    p = Shaping(server, fail_delete=True)
    r = _run(p)
    assert len(p.deletes) == 2                                     # tried, and tried once more with a fresh read
    assert not r["deleted"] and not r["delete_verified"] and not r["ok"]
    assert r["left_behind"] == r["name"] and r["name"].startswith("Leasha probe ")
    lines = probe.report_lines(r)
    assert any(line.startswith("!!") and r["name"] in line and "delete it" in line for line in lines)
    assert r["long_uid"]["status"] == "not-tried"                  # nothing more is written to such an account


def test_a_refused_write_writes_nothing_more_and_says_the_name_to_look_for():
    class Refuses(Shaping):
        def create(self, card):
            raise _refused()

    p = Refuses(FakeServer())
    r = _run(p)
    assert not r["written"] and p.deletes == [] and r["left_behind"] == r["name"] and r["left_behind_maybe"]
    assert any("may have been left" in line for line in probe.report_lines(r))


# -- the long uid ---------------------------------------------------------------------------------------------

def test_google_and_microsoft_take_no_uid_and_the_icloud_question_stays_unconfirmed():
    r = _run(Shaping(FakeServer()), account_kind="google")
    assert r["long_uid"]["status"] == "not-applicable" and not r["long_uid"]["tried"]
    assert r["icloud_long_uid"] == "UNCONFIRMED"


def test_a_carddav_book_that_keeps_a_long_uid_says_so_and_the_contact_is_deleted():
    p = UidBook(FakeServer())
    r = _run(p, account_kind="carddav", server="https://dav.example.com")
    lu = r["long_uid"]
    assert lu["tried"] and lu["status"] == "kept" and lu["length"] == probe.LONG_UID_LENGTH
    assert lu["deleted"] and lu["delete_verified"] and p.files == {}
    assert r["icloud_long_uid"] == "UNCONFIRMED"                  # not iCloud: the question stays open
    assert r["ok"]


def test_on_icloud_the_probe_itself_answers_the_long_uid_question():
    p = UidBook(FakeServer(), shorten=True)
    r = _run(p, account_kind="apple")
    assert r["long_uid"]["status"] == "changed" and r["icloud_long_uid"].startswith("CONFIRMED")
    p2 = UidBook(FakeServer(), refuse=True)
    r2 = _run(p2, account_kind="apple")
    assert r2["long_uid"]["status"] == "refused" and r2["icloud_long_uid"].startswith("CONFIRMED")
    assert not r2.get("left_behind_uid") and r2["ok"]             # nothing was written, nothing left behind


# -- 9b: stored per account, through the service; a sync running means nothing is written ---------------------

@pytest.fixture
def world(tmp_path):
    w = World(tmp_path)
    yield w
    w.close()


def _service(world):
    return AccountService(world.store, secrets=SecretStore(backend=MemoryKeyring()),
                          provider_for=lambda acct: world.providers[acct.id])


def test_the_service_runs_the_probe_and_stores_the_result_per_account(world):
    aid = world.account("Acct")
    world.providers[aid] = Shaping(world.servers[aid], lower=True)
    svc = _service(world)
    r = svc.diagnose_contacts(aid)
    assert r["account_id"] == aid and r["account"] == "Acct" and r["ok"]
    raw = world.store.get_state(f"contacts:probe:{aid}")
    assert raw and json.loads(raw)["at"] == r["at"]
    assert probe.stored_result(world.store, aid)["units"]["renamed"]
    assert world.servers[aid].live() == {} and world.hub.count() == 0   # nothing at the account, nothing here


def test_while_the_account_syncs_the_probe_writes_nothing_and_stores_nothing(world):
    aid = world.account("Acct")
    svc = _service(world)
    held = svc._claim([(aid, "contacts")])
    try:
        r = svc.diagnose_contacts(aid)
    finally:
        svc._release(held)
    assert r["busy"] and not r["written"] and world.servers[aid].writes == []
    assert probe.stored_result(world.store, aid) is None


# -- the command line ------------------------------------------------------------------------------------------

def test_leasha_accounts_diagnose_prints_the_report_in_plain_words(world, capsys):
    from app.cli._common import EXIT_OK
    from app.cli.accounts import _dispatch
    aid = world.account("Acct")
    world.providers[aid] = Shaping(world.servers[aid], lower=True, reencode=True, drop_custom=True)
    svc = _service(world)
    code = _dispatch(argparse.Namespace(accounts_action="diagnose", account="Acct", json=False), svc)
    out = capsys.readouterr().out
    assert code == EXIT_OK
    assert "Diagnose: Acct" in out and "deleted it and checked it is gone" in out
    assert 'label "LinkedIn" came back "linkedin" (letter case only)' in out
    assert "re-encoded: picture" in out and "dropped: custom" in out
    assert "UNCONFIRMED" in out and "This account drops custom fields." in out
    assert probe.stored_result(world.store, aid) is not None


def test_leasha_accounts_diagnose_json_and_a_failed_delete_is_an_error_exit(world, capsys):
    from app.cli._common import EXIT_ERROR
    from app.cli.accounts import _dispatch
    aid = world.account("Acct")
    world.providers[aid] = Shaping(world.servers[aid], fail_delete=True)
    svc = _service(world)
    code = _dispatch(argparse.Namespace(accounts_action="diagnose", account="Acct", json=True), svc)
    data = json.loads(capsys.readouterr().out)
    assert code == EXIT_ERROR and data["left_behind"].startswith("Leasha probe ")


# -- the window --------------------------------------------------------------------------------------------------

@pytest.mark.qt
def test_the_diagnose_button_asks_first_then_shows_the_report(tmp_path, monkeypatch):
    pytest.importorskip("PySide6")
    pytest.importorskip("keyring")
    from tests.unit.accounts_ui_fakes import make_service, qt, settle, wait_until
    from app.ui.accounts import panel as pm, parts
    from app.ui.accounts_page import AccountsPage

    qt()
    servers: dict[int, FakeServer] = {}
    providers: dict[int, Shaping] = {}
    store, svc = make_service(tmp_path, provider_for=lambda acct: providers[acct.id])
    try:
        aid = svc.accounts.add("carddav", "a@x.com", "Home", options={"server_url": "https://x"})
        servers[aid] = FakeServer()
        providers[aid] = Shaping(servers[aid], lower=True)
        shown: list = []
        monkeypatch.setattr(pm, "show_report", lambda parent, title, lines, bad=False: shown.append((lines, bad)))
        p = AccountsPage(lambda: svc)
        p.ensure_built()
        p.refresh()
        settle(p)
        p.account_list.select(aid)
        wait_until(lambda: p.panel._id == aid, 2)
        pn = p.panel

        monkeypatch.setattr(parts, "confirm", lambda *a, **k: False)     # Cancel: nothing is written
        pn.diagnose_button.click()
        wait_until(lambda: False, 0.2)
        assert servers[aid].writes == [] and shown == []

        asked: list = []
        monkeypatch.setattr(parts, "confirm", lambda *a, **k: asked.append(a[2]) or True)
        pn.diagnose_button.click()
        assert wait_until(lambda: bool(shown))
        assert "test contact" in asked[0] and "deletes it" in asked[0]
        lines, bad = shown[0]
        assert not bad and any("came back \"linkedin\"" in line for line in lines)
        assert "Diagnose finished" in pn.notice.text()
        assert servers[aid].live() == {}
        p.close()
        p.deleteLater()
    finally:
        store.close()
