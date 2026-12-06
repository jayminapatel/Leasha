"""The Sync window says what the sync is doing, step by step (2026-12-06).

Layer: L7 (engine events) and L5 (the window's words), no window opened.

The owner: "in the sync window should show details what it is doing as it is not clear what is going on need more
info on progress and what it is doing". Until then an account waiting its turn, the duplicate scan, the copy to
every account and the check said nothing but "Syncing contacts now", and writing never said what kind of write.
"""

from __future__ import annotations

import pytest

from app.ui.contacts_tools.sync_dialog import step_line
from app.ui.presenter.account_activity import _running
from tests.unit.accounts_fakes import person
from tests.unit.test_contact_sync_engine import World


@pytest.fixture
def world(tmp_path):
    w = World(tmp_path)
    yield w
    w.close()


def _events(world, **kw) -> list[dict]:
    seen: list[dict] = []
    world.engine.sync(progress=seen.append, **kw)
    return seen


def test_every_step_of_a_sync_comes_with_a_sentence(world):
    g, m = world.account("Google"), world.account("Work")
    world.servers[g].add(person("Ann", "Lee", email="ann@x.example"))
    world.accounts.update_settings(mirror_contacts=True)
    steps = [(e["account"], e["phase"], e["step"]) for e in _events(world)]
    phases = {p for _a, p, _s in steps}
    assert {"waiting", "reading", "read", "planning", "writing", "done"} <= phases
    assert all(s for _a, _p, s in steps)                       # never a step without words
    said = [s for a, _p, s in steps if a == "Work"]
    assert any(s.startswith("Waiting its turn") for s in said)
    assert any("1 to add" in s for s in said)                  # what is to be written, by kind
    assert any(s.startswith("Adding Ann Lee") for s in said)   # and who, as it goes
    assert said[-1].startswith("Finished") and "1 added" in said[-1]


def test_a_read_says_what_it_found(world):
    g = world.account("Google")
    world.servers[g].add(person("Ann", "Lee"))
    world.servers[g].add(person("Bob", "Ray"))
    read = [e["step"] for e in _events(world) if e["phase"] == "read"]
    assert read and "2 new" in read[0] and "Waiting for the other accounts" in read[0]


def test_a_stopped_account_says_why(world):
    from app.core.errors import AppErrorException, make_error
    g = world.account("Google")
    world.providers[g].fail_with = AppErrorException(make_error("ERR_ACCOUNT_SIGNIN_EXPIRED", "test", account="G"))
    done = [e["step"] for e in _events(world) if e["phase"] == "done"]
    assert done and done[0].startswith("Stopped")


def test_the_log_says_each_step_once_and_a_line_every_few_contacts_not_every_one():
    said: dict = {}
    lines = [step_line({"account": "Work", "account_id": 2, "phase": "waiting", "step": "Waiting its turn"}, said),
             step_line({"account": "Work", "account_id": 2, "phase": "waiting", "step": "Waiting its turn"}, said)]
    assert lines == ["Work: Waiting its turn", ""]
    writes = [step_line({"account": "Work", "account_id": 2, "phase": "writing", "done": n, "total": 100,
                         "current": f"P{n}", "step": f"Adding P{n} ({n + 1} of 100)"}, said) for n in range(100)]
    assert sum(1 for w in writes if w) == 4                    # 0, 25, 50, 75
    switch = step_line({"account": "Work", "account_id": 2, "phase": "writing", "done": 80, "total": 100,
                        "current": "Q", "step": "Updating Q (81 of 100)"}, said)
    assert switch == "Work: Updating Q (81 of 100)"            # adding -> updating is always said
    other = step_line({"account": "Home", "account_id": 3, "phase": "reading", "done": 10, "step": "Reading"}, said)
    assert other == "Home: Reading"                            # accounts are remembered apart


def test_a_row_shows_the_engines_sentence_instead_of_syncing_contacts_now():
    base = {"account_id": 1, "name": "Work", "kind": "contacts"}

    def row(live: dict):
        return _running({"live_progress": live}, base, "", "")

    a = row({"phase": "planning", "step": "Looking for duplicates before copying contacts between the accounts"})
    assert a.headline == "Looking for duplicates before copying" and "Looking for duplicates" in a.detail
    w = row({"phase": "waiting", "step": "Waiting its turn: the accounts are read one at a time (2 ahead of it)"})
    assert w.headline == "Waiting its turn" and "2 ahead" in w.detail
    r = row({"phase": "reading", "done": 300, "step": "Reading Work: 300 contact(s) read so far - 4 new"})
    assert "300 contacts so far" in r.headline and "4 new" in r.detail
