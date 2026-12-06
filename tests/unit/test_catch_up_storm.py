"""Work order "contact sync that settles" (docs/WORKORDER-contact-sync-that-settles.md), items 1a, 1b and 1c.

Layer: L7

About 8,500 contact syncs on the owner's laptop were started as "schedule (catch-up)": a run that ended
held (`ERR_SYNC_CHANGES_HELD`) or failed (`ERR_ACCOUNT_UNREACHABLE`) was due again as a catch-up at the next
30-second tick, because `policy.catch_up_due` looked only at the last success. These tests drive
`AccountService.due_work` / `run_due` the way `app/ui/account_scheduler.py` does, on a fake clock, through a
whole day:

* 1a - the catch-up runs at most once per opened window, and never inside `MIN_GAP_S` or the backoff;
* 1b - a held run is not started again on a schedule until the person presses Allow (or syncs by hand);
* 1c - a simulated day with every run ending held, and one with every run ending failed, starts at most one
  catch-up plus the schedule's own slots.
"""

from __future__ import annotations

import types
from datetime import datetime, timedelta

import pytest
from keyring.backend import KeyringBackend

import app.accounts.store as account_store
from app.accounts.policy import (
    CATCH_UP_DELAY_S, MIN_GAP_S, AccountSyncState, SyncPolicy, catch_up_due, record_failure,
)
from app.accounts.secrets import SecretStore
from app.accounts.service import AccountService
from app.accounts.store import ScheduleSetting
from app.core.errors import AppErrorException, make_error
from app.storage.sqlite_store import SqliteStore
from tests.unit.accounts_fakes import FakeProvider, FakeServer, person

TICK = timedelta(seconds=30)                      # `account_scheduler.TICK_MS`
OPENED = datetime(2026, 10, 26, 9, 0, 0)          # the window opens; the last sync was the evening before
HOURLY = SyncPolicy("interval", 60)


class MemoryKeyring(KeyringBackend):
    priority = 1

    def __init__(self):
        super().__init__()
        self.data = {}

    def set_password(self, service, username, password):
        self.data[(service, username)] = password

    def get_password(self, service, username):
        return self.data.get((service, username))

    def delete_password(self, service, username):
        self.data.pop((service, username), None)


class Clock:
    """One fake clock for the service, the engine and the account store (which stamps runs and attempts)."""

    def __init__(self, at: datetime) -> None:
        self.t = at.timestamp()

    def __call__(self) -> float:
        return self.t

    @property
    def now(self) -> datetime:
        return datetime.fromtimestamp(self.t)

    def set(self, at: datetime) -> None:
        self.t = at.timestamp()


@pytest.fixture
def world(tmp_path, monkeypatch):
    clock = Clock(OPENED - timedelta(hours=14))
    monkeypatch.setattr(account_store, "time", types.SimpleNamespace(time=clock))
    store = SqliteStore(tmp_path / "k.db").connect()
    providers = {}
    svc = AccountService(store, secrets=SecretStore(backend=MemoryKeyring()), clock=clock,
                         provider_for=lambda a: providers[a.id])
    svc.accounts.update_settings(dry_run_first=False, backup_contacts=False, check_after_sync=False,
                                 contacts=ScheduleSetting("interval", 60), mail=ScheduleSetting("manual"))
    aid = svc.accounts.add("google", "home@x.com", "Home")
    server = FakeServer()
    server.add(person("Ann", "Lee"))
    providers[aid] = FakeProvider(server)
    assert svc.sync_now(aid)[0].status == "ok"    # the last good sync, 14 hours before the window opens
    yield types.SimpleNamespace(svc=svc, aid=aid, clock=clock, provider=providers[aid])
    store.close()


def scheduled_runs(svc, aid):
    return [r for r in svc.accounts.runs(account_id=aid, kind="contacts") if r.trigger.startswith("schedule")]


def a_day_of_ticks(w, hours: int = 24) -> None:
    """What `account_scheduler._scheduled` does on every tick, on the fake clock instead of `datetime.now()`."""
    w.clock.set(OPENED)
    end = OPENED + timedelta(hours=hours)
    while w.clock.now < end:
        w.clock.set(w.clock.now + TICK)
        now = w.clock.now
        if w.svc.due_work(now, window_opened_at=OPENED):
            w.svc.run_due(now, window_opened_at=OPENED)


def churn_every_time(w, monkeypatch) -> None:
    """The churn guard fires on every sync it is asked about, as on 26-27 Oct: every run ends held."""
    err = make_error("ERR_SYNC_CHANGES_HELD", "test", account="Home", count="9", linked="10", what="a label")
    monkeypatch.setattr(w.svc.engine, "_churn", lambda *a, **k: err)


# ---- 1c: a simulated day ---------------------------------------------------------------------------------

def test_a_day_of_held_runs_starts_one_sync_and_nothing_more_until_allow(world, monkeypatch):
    churn_every_time(world, monkeypatch)
    a_day_of_ticks(world)
    runs = scheduled_runs(world.svc, world.aid)
    assert len(runs) == 1                                           # was one every minute, all day
    assert runs[0].status == "held" and runs[0].error_code == "ERR_SYNC_CHANGES_HELD"
    assert sum(1 for r in runs if r.trigger == "schedule (catch-up)") <= 1

    # Allow: the person's sync with the brake lifted goes through, and the schedule takes up again.
    out = world.svc.sync_now(world.aid, allow_brake=True)
    assert out[0].status == "ok"
    later = world.clock.now + timedelta(minutes=61)
    assert [(w.account.id, w.reason) for w in world.svc.due_work(later, window_opened_at=OPENED)] \
        == [(world.aid, "schedule")]


@pytest.mark.slow
def test_a_day_of_failed_runs_starts_at_most_one_catch_up_plus_the_schedules_own_slots(world):
    world.provider.fail_with = AppErrorException(
        make_error("ERR_ACCOUNT_UNREACHABLE", "test", account="Home", reason="no network"))
    a_day_of_ticks(world)
    runs = scheduled_runs(world.svc, world.aid)
    assert all(r.status == "failed" for r in runs)
    assert sum(1 for r in runs if r.trigger == "schedule (catch-up)") <= 1
    # The hourly slots of one day, the backoff's 1, 2, 4 ... 32-minute retries under the hourly cap, and the
    # one catch-up. Before the fix this was a run on every 30-second tick: 2,880.
    assert 20 <= len(runs) <= 24 + 7 + 1
    starts = sorted(r.started_at for r in runs)
    assert all(b - a >= MIN_GAP_S for a, b in zip(starts, starts[1:]))


# ---- 1b: a held run waits for the person ---------------------------------------------------------------

def test_a_run_whose_deletes_the_brake_held_stays_on_its_schedule(world):
    # Only the deletes wait for Allow (1t D2); the account's adds and edits keep syncing on the schedule.
    svc, aid = world.svc, world.aid
    world.clock.set(OPENED)
    run_id = svc.accounts.start_run(svc.accounts.get(aid), "contacts", "schedule")
    svc.accounts.finish_run(run_id, "held", error_code="ERR_SYNC_DELETE_BRAKE", error_text="held")
    assert svc.due_work(OPENED + timedelta(hours=5))


# ---- 1a: the catch-up rule itself ------------------------------------------------------------------------

def test_the_catch_up_is_spent_by_any_attempt_since_the_window_opened():
    last_ok = OPENED - timedelta(hours=14)
    now = OPENED + timedelta(minutes=5)
    before = AccountSyncState(last_success=last_ok, last_attempt=last_ok)
    assert catch_up_due(HOURLY, last_ok, now, OPENED, state=before) == OPENED + timedelta(seconds=CATCH_UP_DELAY_S)
    tried = AccountSyncState(last_success=last_ok, last_attempt=OPENED + timedelta(minutes=1))
    assert catch_up_due(HOURLY, last_ok, now, OPENED, state=tried) is None


def test_the_catch_up_never_falls_inside_the_minimum_gap_or_the_backoff():
    last_ok = OPENED - timedelta(hours=14)
    # A failure just before the window opened (the last session): its backoff still stands.
    failing = AccountSyncState(last_success=last_ok)
    for i in range(4):                                               # 4 failures: 8 minutes' backoff
        failing = record_failure(failing, OPENED - timedelta(seconds=30 - i))
    at = catch_up_due(HOURLY, last_ok, OPENED + timedelta(minutes=2), OPENED, state=failing)
    assert at is not None and at >= failing.last_attempt + timedelta(minutes=8)
    # An attempt 10 s before the window opened: not again within MIN_GAP_S of it.
    recent = AccountSyncState(last_success=last_ok, last_attempt=OPENED - timedelta(seconds=10))
    at = catch_up_due(SyncPolicy("interval", 5), last_ok, OPENED + timedelta(minutes=2), OPENED, state=recent)
    assert at is not None and at >= recent.last_attempt + timedelta(seconds=MIN_GAP_S)


def test_without_the_state_the_catch_up_rule_is_unchanged():
    last_ok = OPENED - timedelta(hours=14)
    assert catch_up_due(HOURLY, last_ok, OPENED, OPENED) == OPENED + timedelta(seconds=CATCH_UP_DELAY_S)
