"""Alerts on count drift and recovery: one notice when an account stops agreeing with Leasha, one when it agrees again.

Layer: L7

Work order "contact sync that settles", section 10. The check after each contacts sync (`ContactSyncEngine.check`,
order 1t 3c) already counts both sides and stores `in_step`. This module turns those checks into notices:

- **10a** one notice when an account's check is out of step for 2 syncs in a row, and one when it comes back in
  step;
- **10b** never the same notice twice while nothing has changed - three, four, ten out-of-step checks in a row say
  it once.

`step` is pure: the previous drift state and the new check in, the new state and the notice (or None) out. A check
that could not read the account (it carries `error`) changes nothing - it says neither "in step" nor "out".
`after_sync` is the one place with I/O: it reads and saves each account's drift state (`contacts:drift:<account
id>` in `index_state`) after a sync, puts the notice on the outcome's plan (`Plan.names`, buckets in `BUCKETS`)
where the tray's toasts (`app.ui.accounts.logic.toasts_for`) find it, writes it to the log, and tells the Sync
window's log through the run's progress callback.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Callable, Iterable, Mapping, Optional

from app.core.logging import logger

__all__ = ["OUT_OF_STEP_RUNS", "TITLES", "BUCKETS", "Notice", "empty_state", "step", "drift_words",
           "state_key", "load_state", "after_sync"]

_log = logger.bind(component="accounts.drift")

#: How many checks in a row must be out of step before the person is told (10a): one can be a write still landing.
OUT_OF_STEP_RUNS = 2

#: The toast's title for each kind of notice.
TITLES = {"drift": "Contacts out of step", "recovered": "Contacts back in step"}

#: The `Plan.names` bucket each kind of notice rides in, from the sync to the tray.
BUCKETS = {"drift": "drift_notice", "recovered": "recovered_notice"}


@dataclass(frozen=True)
class Notice:
    kind: str           # "drift" | "recovered"
    title: str
    text: str


def empty_state() -> dict:
    """The drift state of an account never checked: no out-of-step checks counted, nothing said."""
    return {"out": 0, "said": ""}


def drift_words(check: Mapping[str, Any]) -> str:
    """What differs, from a check's counts: "3 not at the account (Ann Lee, Bob Ray, Cy Dee); 1 not in Leasha"."""
    bits = []
    for key, word in (("missing_there", "not at the account"), ("not_here", "not in Leasha"),
                      ("changed_there", "changed there since")):
        n = int(check.get(f"{key}_n") or 0)
        if n:
            names = ", ".join(str(x) for x in (check.get(key) or [])[:3])
            bits.append(f"{n:,} {word}" + (f" ({names}{', ...' if n > 3 else ''})" if names else ""))
    waiting = int(check.get("waiting_create") or 0) + int(check.get("waiting_delete") or 0)
    if waiting:
        bits.append(f"{waiting:,} waiting to be written")
    return "; ".join(bits)


def step(state: Optional[Mapping[str, Any]], check: Optional[Mapping[str, Any]],
         account: str) -> tuple[dict, Optional[Notice]]:
    """The drift state after one more check of `account`, and the notice to give now, if any (10a, 10b).

    `state` is `{"out": out-of-step checks in a row, "said": the last notice given - "drift", "recovered" or ""}`.
    A missing check, an empty one (a "Fix these" forgets the check) or one that errored changes nothing."""
    cur = dict(empty_state(), **dict(state or {}))
    cur["out"] = int(cur.get("out") or 0)
    cur["said"] = str(cur.get("said") or "")
    if not check or check.get("error") or "in_step" not in check:
        return cur, None
    if check.get("in_step"):
        cur["out"] = 0
        if cur["said"] == "drift":
            cur["said"] = "recovered"
            count = int(check.get("count") or 0)
            return cur, Notice("recovered", TITLES["recovered"],
                               f"{account} and Leasha agree again: {count:,} contact{'s' if count != 1 else ''} "
                               "at the account, all in step.")
        return cur, None
    cur["out"] += 1
    if cur["out"] >= OUT_OF_STEP_RUNS and cur["said"] != "drift":
        cur["said"] = "drift"
        what = drift_words(check) or "the counts differ"
        return cur, Notice("drift", TITLES["drift"],
                           f"{account} and Leasha have not agreed after {cur['out']} syncs in a row: {what}. "
                           "Open Settings > Accounts to look.")
    return cur, None


def state_key(account_id: int) -> str:
    return f"contacts:drift:{int(account_id)}"


def load_state(store: Any, account_id: int) -> dict:
    """The saved drift state of an account (`empty_state` when there is none, or it cannot be read)."""
    raw = store.get_state(state_key(account_id))
    try:
        got = json.loads(raw) if raw else None
    except ValueError:
        got = None
    return dict(empty_state(), **got) if isinstance(got, dict) else empty_state()


def after_sync(store: Any, outcomes: Iterable[Any],
               progress: Optional[Callable[[dict], None]] = None) -> list[Notice]:
    """After a contacts sync: one drift step for each account whose check ran in it (`SyncOutcome.check`).

    Each notice is put on that outcome's plan (`BUCKETS`), logged, and told to `progress` as a line of the Sync
    window's log. Never fails a sync: a fault here is logged and the rest carry on."""
    told: list[Notice] = []
    for out in outcomes or ():
        check = getattr(out, "check", None)
        if not isinstance(check, dict):
            continue                                  # no check ran in this sync: nothing to count
        try:
            aid = int(out.account_id)
            name = str(getattr(out, "account_name", "") or f"Account {aid}")
            before = load_state(store, aid)
            after, notice = step(before, check, name)
            if after != before:
                store.set_state(state_key(aid), json.dumps(after))
            if notice is None:
                continue
            told.append(notice)
            plan = getattr(out, "plan", None)
            if plan is not None and hasattr(plan, "note"):
                plan.note(BUCKETS[notice.kind], notice.text)
            (_log.warning if notice.kind == "drift" else _log.info)("{}: {}", notice.title, notice.text)
            if progress is not None:
                progress({"phase": "done", "account_id": aid, "account": name,
                          "status": str(getattr(out, "status", "") or ""),
                          "step": f"{notice.title}: {notice.text}"})
        except Exception:                             # noqa: BLE001 - a notice never fails a sync
            _log.warning("drift check of {} skipped", getattr(out, "account_name", "?"), exc_info=True)
    return told
