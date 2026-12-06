"""Alerts on count drift and recovery (work order "contact sync that settles", section 10).

Layer: L7

10a one notice when an account's check after a sync is out of step 2 syncs in a row, and one when it comes back
in step - on the outcome (for the tray's toast), in the log and in the Sync window's log; 10b never the same
notice twice while the state has not changed; 10c these tests: the transitions of `app.accounts.drift.step`, the
service path end to end with the fake accounts, and the toast path (`app.ui.accounts.logic.toasts_for`).
"""

from __future__ import annotations

import json
from datetime import datetime
from types import SimpleNamespace as NS

import pytest

from app.accounts import drift
from app.accounts.store import AccountSettings
from app.storage.sqlite_store import SqliteStore
from app.ui.accounts import logic

from tests.unit.accounts_fakes import FakeProvider, FakeServer, person

IN = {"at": 1, "count": 3, "in_step": True}
OUT = {"at": 2, "count": 4, "in_step": False, "not_here_n": 1, "not_here": ["Gus Ghost"],
       "missing_there_n": 0, "missing_there": [], "changed_there_n": 0, "changed_there": []}
ERR = {"at": 3, "error": "The account could not be reached."}


def _walk(checks, state=None):
    """Feed checks one after another; the notices given, by kind ("" for none), and the last state."""
    said = []
    for c in checks:
        state, notice = drift.step(state, c, "Home")
        said.append(notice.kind if notice else "")
    return said, state


# ------------------------------------------------------------------------------------------- the transitions
def test_one_check_out_of_step_says_nothing():
    assert _walk([IN, OUT])[0] == ["", ""]


def test_two_checks_out_of_step_in_a_row_say_it_once():
    said, state = _walk([IN, OUT, OUT])
    assert said == ["", "", "drift"]
    assert state == {"out": 2, "said": "drift"}


def test_a_third_check_out_of_step_does_not_say_it_again():
    assert _walk([OUT, OUT, OUT, OUT])[0] == ["", "drift", "", ""]


def test_back_in_step_says_so_once_and_then_nothing():
    said, state = _walk([OUT, OUT, IN, IN])
    assert said == ["", "drift", "recovered", ""]
    assert state == {"out": 0, "said": "recovered"}


def test_in_step_with_nothing_said_before_says_nothing():
    assert _walk([IN, IN, OUT, IN])[0] == ["", "", "", ""]


def test_one_out_between_two_in_step_checks_is_not_a_streak():
    assert _walk([OUT, IN, OUT, IN])[0] == ["", "", "", ""]


def test_a_check_that_errored_changes_nothing():
    state = {"out": 1, "said": ""}
    after, notice = drift.step(state, ERR, "Home")
    assert after == state and notice is None
    assert _walk([OUT, ERR, OUT])[0] == ["", "", "drift"]           # the error neither breaks nor adds to the streak
    assert _walk([OUT, OUT, ERR, ERR])[0] == ["", "drift", "", ""]  # nor says "back in step"


def test_no_check_or_an_emptied_check_changes_nothing():
    state = {"out": 1, "said": "drift"}
    for c in (None, {}):
        assert drift.step(state, c, "Home") == (state, None)


def test_drifting_again_after_a_recovery_is_told_again():
    assert _walk([OUT, OUT, IN, OUT, OUT])[0] == ["", "drift", "recovered", "", "drift"]


def test_the_notices_name_the_account_and_what_differs():
    _, notice = drift.step({"out": 1, "said": ""}, dict(OUT, missing_there_n=5,
                                                       missing_there=["Ann", "Bob", "Cy"]), "Home")
    assert notice.title == "Contacts out of step"
    assert notice.text.startswith("Home and Leasha have not agreed after 2 syncs in a row: ")
    assert "5 not at the account (Ann, Bob, Cy, ...)" in notice.text and "1 not in Leasha (Gus Ghost)" in notice.text
    _, back = drift.step({"out": 2, "said": "drift"}, IN, "Home")
    assert back.title == "Contacts back in step"
    assert back.text == "Home and Leasha agree again: 3 contacts at the account, all in step."


def test_waiting_writes_are_named_as_what_differs():
    words = drift.drift_words({"in_step": False, "waiting_create": 2, "waiting_delete": 1})
    assert words == "3 waiting to be written"


# ------------------------------------------------------------------------------------------- the service path
class GhostProvider(FakeProvider):
    """A fake account whose list of contacts also holds records its change log never serves: always "not here"."""

    def __init__(self, server: FakeServer, **kw) -> None:
        super().__init__(server, **kw)
        self.ghosts: dict[str, tuple[str, str]] = {}

    def list_ids(self):
        return {**super().list_ids(), **self.ghosts}


@pytest.fixture
def svc(tmp_path):
    from app.accounts.service import AccountService
    from tests.unit.mail_sync_fakes import secret_store
    store = SqliteStore(tmp_path / "svc.db").connect()
    providers: dict[int, GhostProvider] = {}
    s = AccountService(store, secrets=secret_store(), provider_for=lambda a: providers[a.id])
    s.accounts.update_settings(dry_run_first=False, backup_contacts=False)
    aid = s.accounts.add("google", "home@example.com", "Home", direction="two-way")
    server = FakeServer()
    for i in range(3):
        server.add(person(f"P{i}", email=f"p{i}@x.com"))
    providers[aid] = GhostProvider(server, page_size=50)
    s.t_aid, s.t_provider = aid, providers[aid]
    yield s
    store.close()


def _sync(svc):
    events: list[dict] = []
    (out,) = [o for o in svc.sync_now(svc.t_aid, "contacts", progress=events.append) if o.account_id == svc.t_aid]
    notes = {k: v for k, v in (out.plan.names or {}).items() if k in drift.BUCKETS.values()}
    told = [e for e in events if str(e.get("step", "")).startswith(tuple(drift.TITLES.values()))]
    return out, notes, told


def test_the_service_tells_a_drift_once_and_the_recovery_once(svc):
    out, notes, told = _sync(svc)
    assert out.check["in_step"] and notes == {} and told == []
    svc.t_provider.ghosts = {"ghost1": ("1", "Gus Ghost")}
    out, notes, told = _sync(svc)
    assert not out.check["in_step"] and notes == {} and told == []                  # one out: not yet
    out, notes, told = _sync(svc)
    assert list(notes) == ["drift_notice"] and "Gus Ghost" in notes["drift_notice"][0]
    assert len(told) == 1 and told[0]["account_id"] == svc.t_aid and told[0]["phase"] == "done"
    assert json.loads(svc.store.get_state(f"contacts:drift:{svc.t_aid}")) == {"out": 2, "said": "drift"}
    assert _sync(svc)[1:] == ({}, [])                                                # still out: not again
    svc.t_provider.ghosts = {}
    out, notes, told = _sync(svc)
    assert out.check["in_step"] and list(notes) == ["recovered_notice"] and len(told) == 1
    assert _sync(svc)[1:] == ({}, [])                                                # still in step: nothing
    assert json.loads(svc.store.get_state(f"contacts:drift:{svc.t_aid}")) == {"out": 0, "said": "recovered"}


def test_a_sync_without_the_check_counts_nothing(svc):
    svc.t_provider.ghosts = {"ghost1": ("1", "Gus Ghost")}
    _sync(svc)
    svc.accounts.update_settings(check_after_sync=False)
    for _ in range(2):
        out, notes, _told = _sync(svc)
        assert out.check is None and notes == {}
    assert json.loads(svc.store.get_state(f"contacts:drift:{svc.t_aid}")) == {"out": 1, "said": ""}


def test_the_service_drift_reaches_the_toast(svc):
    svc.t_provider.ghosts = {"ghost1": ("1", "Gus Ghost")}
    _sync(svc)
    out, _notes, _told = _sync(svc)
    toasts = logic.toasts_for(AccountSettings(), [], [out], datetime.now(), set())
    assert [t.title for t in toasts] == ["Contacts out of step"]
    assert toasts[0].text.startswith("Home and Leasha have not agreed after 2 syncs in a row")


# ------------------------------------------------------------------------------------------- the toast path
def _out(run_id=1, **names):
    return NS(status="ok", account_id=1, account_name="Home", run_id=run_id,
              plan=NS(conflicts=0, held_conflicts=0, names=dict(names)))


def test_a_drift_notice_is_one_toast_and_is_not_sent_twice():
    told: set[str] = set()
    o = _out(drift_notice=["Home and Leasha have not agreed after 2 syncs in a row: 1 not in Leasha."])
    toasts = logic.toasts_for(AccountSettings(), [], [o], datetime.now(), told)
    assert [(t.title, t.text) for t in toasts] == [
        ("Contacts out of step", "Home and Leasha have not agreed after 2 syncs in a row: 1 not in Leasha.")]
    assert logic.toasts_for(AccountSettings(), [], [o], datetime.now(), told) == []      # the same run: once


def test_a_recovery_notice_is_its_own_toast():
    o = _out(run_id=2, recovered_notice=["Home and Leasha agree again: 3 contacts at the account, all in step."])
    (t,) = logic.toasts_for(AccountSettings(), [], [o], datetime.now(), set())
    assert t.title == "Contacts back in step" and t.key == "recovered_notice:1:2"


def test_the_drift_toasts_honour_the_account_trouble_switch():
    off = AccountSettings(notify_failed_24h=False)
    o = _out(drift_notice=["x"], recovered_notice=["y"])
    assert logic.toasts_for(off, [], [o], datetime.now(), set()) == []


def test_an_outcome_without_notices_still_sends_nothing():
    assert logic.toasts_for(AccountSettings(), [], [_out()], datetime.now(), set()) == []
