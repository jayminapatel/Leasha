"""Diagnose: what one contacts account does to a contact it is given.

Layer: L7

Work order "contact sync that settles", items 9a-9d. The probe writes one throwaway contact through the
account's own connector (`create`), reads it back (`get`), deletes it (`delete`) and reads once more to prove the
delete (`get` answers None, or a card of None). The contact carries what sync has tripped on: a picture, labels in
mixed case ("Mobile", "LinkedIn"), two emails both marked primary, a custom field, and - where the protocol takes
one - a long uid.

**The report is by unit** (`app.contacts.card.units`, cut to the connector's own `caps` with `project`): what the
account dropped, renamed (a label written another way, letter case included), re-encoded (a picture kept, with
other bytes), added (values it put there itself), and changed (a value written another way, a primary flag
lost). What the connector does not hold by design is listed apart, as not expected back.

**It writes to a live account (9c).** It runs only when the person asks - Accounts > account > Diagnose, or
`leasha accounts diagnose <account>` - and the delete is always tried, even when the read-back fails, and is
verified. A delete that fails or cannot be verified is reported loudly with the contact's name, so the person can
remove it by hand.

**The long uid.** CardDAV names a contact by a uid the writer chooses; the connector's own `create` always mints a
36-character one, so the long uid is written as a second, separate contact through the connector's own PUT. Google
and Microsoft take no uid from the writer (they name every contact themselves), so there is nothing to try there.
Whether a contact imported with its original long uid fails at iCloud stays UNCONFIRMED unless this probe, run on
an iCloud account, shows it.

**What is done with the result (9b).** It is stored per account (`index_state`, key `contacts:probe:<id>`), and
`propose` turns it into capability settings in words and as a dict, for the person to confirm. Nothing is applied:
there is no per-account place today that changes a connector's `caps`, so the proposal is advice only.
"""

from __future__ import annotations

import io
import json
import re
from datetime import datetime
from typing import Any, Optional

from app.contacts.card import ALL_CAPS, Card, Field, Photo, display_name, field_key, project, units

__all__ = ["PROBE_PREFIX", "STATE_KEY", "LONG_UID_LENGTH", "probe_card", "compare", "diagnose", "busy_result",
           "store_result", "stored_result", "propose", "report_lines"]

#: Every probe contact's name starts so; a person finding one left behind knows what it is.
PROBE_PREFIX = "Leasha probe"

#: Where a result is kept, per account (`store.set_state`).
STATE_KEY = "contacts:probe:{account_id}"

#: Long enough to be past any client's 36-character UUID and the lengths servers are said to choke on.
LONG_UID_LENGTH = 160

_VERSION = 1


# ----------------------------------------------------------------------------------------------- the contact
def _png() -> bytes:
    """A small real PNG, drawn with PIL (a few colours, so a server's re-encoding has something to change)."""
    from PIL import Image, ImageDraw  # noqa: PLC0415

    img = Image.new("RGB", (32, 32), (30, 90, 200))
    draw = ImageDraw.Draw(img)
    draw.rectangle((8, 8, 23, 23), fill=(240, 200, 40))
    draw.line((0, 31, 31, 0), fill=(200, 30, 30), width=3)
    out = io.BytesIO()
    img.save(out, "PNG")
    return out.getvalue()


def _stamp(now: float) -> str:
    return datetime.fromtimestamp(now).strftime("%Y-%m-%d %H:%M:%S")


def probe_card(now: float) -> Card:
    """The throwaway contact: its name is "Leasha probe <timestamp>"."""
    stamp = _stamp(now)
    return Card(
        scalars={"given": f"{PROBE_PREFIX} {stamp}", "company": "Leasha",
                 "notes": "Written by Leasha's Diagnose to see what this account keeps. Safe to delete."},
        fields=[
            Field("phone", "+44 7700 900123", "Mobile", primary=True),
            Field("email", "probe.one@example.com", "Work", primary=True),
            Field("email", "probe.two@example.com", "Home", primary=True),
            Field("url", "https://www.linkedin.com/in/leasha-probe", "LinkedIn"),
            Field("custom", f"probe {stamp}", "Leasha Probe Field"),
        ],
        photo=Photo("image/png", _png()),
    )


def _long_uid(now: float) -> str:
    head = f"leasha-probe-{int(now)}-"
    return (head + "0123456789abcdef" * 16)[:LONG_UID_LENGTH]


# -------------------------------------------------------------------------------------------- comparing
def _why(exc: BaseException) -> str:
    err = getattr(exc, "error", None)
    msg = getattr(err, "message", "") if err is not None else ""
    return msg or str(exc) or type(exc).__name__


def _by_key(card: Card, caps: Any, region: str) -> dict[str, Field]:
    out: dict[str, Field] = {}
    for f in project(card, caps, region).fields:
        out.setdefault("f:" + field_key(f, region), f)
    return out


def _show(key: str, value: Any) -> str:
    if key == "photo":
        return str(value or "")
    if isinstance(value, tuple):                 # a field's (label, value, data, primary)
        label, text = value[0], value[1]
        return f"{text} ({label})" if label else str(text)
    return str(value)


def _kind(key: str) -> str:
    if key.startswith("f:"):
        return key[2:].split(":", 1)[0]
    if key.startswith("s:"):
        return key[2:]
    if key.startswith("g:"):
        return "group"
    return key


def compare(sent_card: Card, got_card: Optional[Card], caps: Any, region: str) -> dict[str, list]:
    """What the account did to `sent_card`, by unit, over what `caps` holds."""
    sent = project(sent_card, caps, region)
    out: dict[str, list] = {"dropped": [], "renamed": [], "reencoded": [], "added": [], "changed": [],
                            "kept": [], "outside_caps": []}
    full = units(sent_card, ALL_CAPS, region)
    held = units(sent, caps, region)
    out["outside_caps"] = sorted(k for k in full if k not in held)
    if got_card is None:                          # nothing read back: nothing to say about what was kept
        return out
    got = project(got_card, caps, region)
    back = units(got, caps, region)
    sent_fields, got_fields = _by_key(sent, caps, region), _by_key(got, caps, region)
    for key, value in held.items():
        if key not in back:
            out["dropped"].append({"unit": key, "kind": _kind(key), "sent": _show(key, value)})
            continue
        if key == "photo":
            a, b = sent.photo, got.photo
            if a is not None and b is not None and b.data and a.data != b.data:
                out["reencoded"].append({"unit": key, "kind": "photo", "sent": a.sha, "got": b.sha,
                                         "sent_bytes": len(a.data), "got_bytes": len(b.data),
                                         "sent_mime": a.mime, "got_mime": b.mime})
            else:
                out["kept"].append(key)
            continue
        if key.startswith("f:"):
            fs, fg = sent_fields[key], got_fields[key]
            same = True
            if fs.label != fg.label:
                same = False
                case_only = " ".join(fs.label.split()).casefold() == " ".join(fg.label.split()).casefold()
                out["renamed"].append({"unit": key, "kind": fs.kind, "sent": fs.label, "got": fg.label,
                                       "case_only": case_only})
            if fs.value != fg.value or fs.data != fg.data:
                same = False
                out["changed"].append({"unit": key, "kind": fs.kind, "what": "value", "sent": fs.value,
                                       "got": fg.value})
            if fs.primary != fg.primary:
                same = False
                out["changed"].append({"unit": key, "kind": fs.kind, "what": "primary", "sent": fs.primary,
                                       "got": fg.primary})
            if same:
                out["kept"].append(key)
            continue
        if back[key] != value:
            out["changed"].append({"unit": key, "kind": _kind(key), "what": "value", "sent": _show(key, value),
                                   "got": _show(key, back[key])})
        else:
            out["kept"].append(key)
    for key, value in back.items():
        if key not in held:
            out["added"].append({"unit": key, "kind": _kind(key), "got": _show(key, value)})
    return out


# ------------------------------------------------------------------------------------------- the long uid
def _uid_in(text: str) -> str:
    unfolded = re.sub(r"\r?\n[ \t]", "", text or "")
    for line in unfolded.splitlines():
        name, sep, value = line.partition(":")
        if sep and name.split(";", 1)[0].strip().upper() == "UID":
            return value.strip()
    return ""


def _long_uid_probe(provider: Any, card: Card, uid: str, *, icloud: bool) -> dict[str, Any]:
    """Write `card` under `uid` (a CardDAV connector only), read the uid back, delete it, verify the delete."""
    out: dict[str, Any] = {"tried": False, "written": False, "length": len(uid), "status": "not-applicable",
                           "kept": None,
                           "deleted": False, "delete_verified": False, "error": "",
                           "confirmed": False,
                           "words": "This account takes no uid from the writer (Google and Microsoft name every "
                                    "contact themselves), so there is no long uid to try."}
    if not all(callable(getattr(provider, n, None)) for n in ("_ensure_book", "_body_for", "_put")):
        return out
    out.update(tried=True, status="refused", words="")
    name = f"{uid}.vcf"
    etag = ""
    try:
        provider._ensure_book()
        etag = provider._put(name, provider._body_for(card, uid), {"If-None-Match": "*"})
        out["written"] = True
    except Exception as exc:                                    # noqa: BLE001 - the answer is the finding
        out["error"] = _why(exc)
        out["words"] = f"The account refused a contact with a {len(uid)}-character uid: {out['error']}"
        _settle_uid_question(out, icloud)
        return out
    try:
        head = getattr(provider, "_head", None)
        got = head(name) if callable(head) else None
        back = _uid_in(got[1]) if got else ""
        etag = (got[0] if got else "") or etag
        out["kept"] = back == uid
        if out["kept"]:
            out["status"] = "kept"
            out["words"] = f"The account kept a {len(uid)}-character uid as written."
        elif back:
            out["status"] = "changed"
            out["words"] = f"The account took the contact but changed its {len(uid)}-character uid (to {len(back)})."
        else:
            out["status"] = "unread"
            out["words"] = "The account took the contact, but its uid could not be read back."
    except Exception as exc:                                    # noqa: BLE001
        out["error"] = _why(exc)
        out["status"] = "unread"
        out["words"] = f"The account took the contact, but reading it back failed: {out['error']}"
    finally:
        out["deleted"], out["delete_verified"], err = _delete_and_verify(provider, name, etag)
        if err:
            out["error"] = out["error"] or err
    _settle_uid_question(out, icloud)
    return out


def _settle_uid_question(out: dict[str, Any], icloud: bool) -> None:
    """Only a probe run on iCloud itself answers the iCloud question; anything else leaves it UNCONFIRMED."""
    out["confirmed"] = bool(icloud and out["tried"] and out["status"] in ("kept", "changed", "refused"))


# --------------------------------------------------------------------------------------- write, read, delete
def _delete_and_verify(provider: Any, remote_id: str, version: str) -> tuple[bool, bool, str]:
    """(deleted, verified, error). One retry on a version race, with the version read fresh."""
    deleted, error = False, ""
    try:
        provider.delete(remote_id, version)
        deleted = True
    except Exception as first:                                  # noqa: BLE001
        error = _why(first)
        try:
            fresh = provider.get(remote_id)
            if fresh is None or fresh.card is None:
                deleted, error = True, ""
            else:
                provider.delete(remote_id, fresh.version or "")
                deleted, error = True, ""
        except Exception as second:                             # noqa: BLE001
            error = _why(second)
    verified = False
    try:
        after = provider.get(remote_id)
        verified = after is None or after.card is None
        if not verified:
            error = error or "the contact is still at the account after the delete"
    except Exception as exc:                                    # noqa: BLE001
        error = error or f"the delete could not be checked: {_why(exc)}"
    return deleted, verified, error


def diagnose(provider: Any, hub_region: str, *, now: float, account: str = "", account_kind: str = "",
             server: str = "") -> dict[str, Any]:
    """Write, read back, delete and verify one throwaway contact; report what the account did to it.

    `account` is the account's name (for the words), `account_kind` its provider ("apple", "google", ...) and
    `server` its address-book URL, used only to say whether this was iCloud."""
    caps = getattr(provider, "caps", None) or ALL_CAPS
    card = probe_card(now)
    name = display_name(card)
    icloud = account_kind == "apple" or "icloud.com" in (server or "").lower()
    result: dict[str, Any] = {
        "version": _VERSION, "at": float(now), "at_text": _stamp(now), "account": account,
        "account_kind": account_kind, "connector": type(provider).__name__, "name": name,
        "written": False, "remote_id": "", "read_back": False, "deleted": False, "delete_verified": False,
        "left_behind": "", "errors": [], "ok": False,
        "units": compare(card, None, caps, hub_region),
    }
    try:
        remote_id, version = provider.create(card)
    except Exception as exc:                                    # noqa: BLE001 - reported, nothing else written
        result["errors"].append(f"writing the probe contact failed: {_why(exc)}")
        result["left_behind"] = name
        result["left_behind_maybe"] = True
        result["long_uid"] = _long_uid_skipped("Not tried: the first test contact could not be written.")
        result["icloud_long_uid"] = "UNCONFIRMED"
        return result
    result.update(written=True, remote_id=str(remote_id))
    latest = version or ""
    try:
        got = provider.get(remote_id)
        if got is None or got.card is None:
            result["errors"].append("the probe contact could not be read back")
        else:
            result["read_back"] = True
            latest = got.version or latest
            result["units"] = compare(card, got.card, caps, hub_region)
    except Exception as exc:                                    # noqa: BLE001
        result["errors"].append(f"reading the probe contact back failed: {_why(exc)}")
    finally:
        deleted, verified, err = _delete_and_verify(provider, remote_id, latest)
        result.update(deleted=deleted, delete_verified=verified)
        if err:
            result["errors"].append(f"deleting the probe contact: {err}")
        if not verified:
            result["left_behind"] = name
    if result["delete_verified"]:
        result["long_uid"] = _long_uid_probe(provider, card, _long_uid(now), icloud=icloud)
    else:                                         # an account whose delete misbehaves is not written to again
        result["long_uid"] = _long_uid_skipped("Not tried: the first test contact's delete was not confirmed.")
    if result["long_uid"].get("written") and not result["long_uid"]["delete_verified"]:
        result["left_behind_uid"] = name
        result["errors"].append(f"deleting the long-uid probe contact: "
                                f"{result['long_uid']['error'] or 'not verified'}")
    result["icloud_long_uid"] = ("CONFIRMED by this probe" if result["long_uid"]["confirmed"] else "UNCONFIRMED")
    result["ok"] = bool(result["read_back"] and result["delete_verified"]
                        and not result.get("left_behind_uid"))
    return result


def _long_uid_skipped(words: str) -> dict[str, Any]:
    return {"tried": False, "written": False, "length": LONG_UID_LENGTH, "status": "not-tried", "kept": None,
            "deleted": False, "delete_verified": False, "error": "", "confirmed": False, "words": words}


def busy_result(account: str, now: float) -> dict[str, Any]:
    """The answer when the account is syncing: nothing is written, nothing is stored."""
    return {"version": _VERSION, "at": float(now), "at_text": _stamp(now), "account": account, "busy": True,
            "ok": False, "written": False, "errors": [f"{account or 'This account'} is syncing now; Diagnose "
                                                     "writes nothing while it does. Try again when it finishes."]}


# ---------------------------------------------------------------------------------------------- storing (9b)
def store_result(store: Any, account_id: int, result: dict[str, Any]) -> None:
    store.set_state(STATE_KEY.format(account_id=int(account_id)), json.dumps(result, sort_keys=True))


def stored_result(store: Any, account_id: int) -> Optional[dict[str, Any]]:
    raw = store.get_state(STATE_KEY.format(account_id=int(account_id)))
    if not raw:
        return None
    try:
        out = json.loads(raw)
    except (TypeError, ValueError):
        return None
    return out if isinstance(out, dict) else None


# -------------------------------------------------------------------------------------------- proposing (9b)
_KIND_WORDS = {
    "custom": "custom fields", "email": "email addresses", "phone": "phone numbers", "url": "web addresses",
    "address": "postal addresses", "date": "dates", "related": "related people", "social": "social profiles",
    "im": "chat addresses", "photo": "pictures", "notes": "notes", "company": "the company",
    "given": "the first name", "group": "groups",
}


def propose(result: dict[str, Any]) -> dict[str, Any]:
    """Capability settings the probe suggests, as words and as a dict, for the person to confirm.

    Nothing is applied here or anywhere: `applied` is always False."""
    settings: dict[str, Any] = {}
    words: list[str] = []
    u = result.get("units") or {}
    if not result.get("read_back"):
        return {"words": ["Nothing to propose: the probe contact was not read back."], "settings": {},
                "applied": False}
    dropped_kinds = sorted({d["kind"] for d in u.get("dropped", [])})
    if dropped_kinds:
        settings["drops"] = dropped_kinds
        for kind in dropped_kinds:
            words.append(f"This account drops {_KIND_WORDS.get(kind, kind)}.")
    renamed = u.get("renamed", [])
    if renamed and all(r.get("case_only") for r in renamed):
        lower = all(r["got"] == r["got"].lower() for r in renamed)
        settings["labels"] = "lower case" if lower else "case changed"
        words.append("Labels come back lower case." if lower else "Labels come back in another letter case.")
    elif renamed:
        settings["labels"] = "renamed"
        words.append("Labels come back renamed: " + ", ".join(f"{r['sent']} -> {r['got']}" for r in renamed) + ".")
    if any(r["kind"] == "photo" for r in u.get("reencoded", [])):
        settings["pictures"] = "re-encoded"
        words.append("Pictures are re-encoded: the bytes read back are not the bytes sent.")
    primaries = [c for c in u.get("changed", []) if c.get("what") == "primary"]
    if primaries:
        settings["primary"] = False
        words.append("The primary flag is not kept as written (two primary emails came back otherwise).")
    reformatted = [c for c in u.get("changed", []) if c.get("what") == "value"]
    if reformatted:
        settings["reformats"] = sorted({c["kind"] for c in reformatted})
        words.append("Values come back written another way: "
                     + ", ".join(_KIND_WORDS.get(k, k) for k in settings["reformats"]) + ".")
    added = u.get("added", [])
    if added:
        settings["adds"] = sorted({a["kind"] for a in added})
        words.append("The account adds values of its own: "
                     + ", ".join(_KIND_WORDS.get(k, k) for k in settings["adds"]) + ".")
    lu = result.get("long_uid") or {}
    if lu.get("tried"):
        settings["long_uid"] = lu.get("status")
        words.append(lu.get("words", ""))
    if not words:
        words.append("This account kept everything it was sent, as sent.")
    return {"words": words, "settings": settings, "applied": False}


# -------------------------------------------------------------------------------------------- the words
def report_lines(result: dict[str, Any]) -> list[str]:
    """The result in plain words, for the command line and the window."""
    who = result.get("account") or "The account"
    lines: list[str] = [f"Diagnose: {who}, {result.get('at_text', '')}"]
    if result.get("busy"):
        return lines + list(result.get("errors") or [])
    if result.get("left_behind"):
        maybe = " may have been" if result.get("left_behind_maybe") else " was"
        lines.append(f"!! A test contact{maybe} left at the account: \"{result['left_behind']}\". "
                     "Please delete it there by hand.")
    if result.get("left_behind_uid"):
        lines.append(f"!! The long-uid test contact \"{result['left_behind_uid']}\" may still be at the account. "
                     "Please delete it there by hand.")
    if not result.get("written"):
        lines.append("The test contact could not be written.")
    elif not result.get("read_back"):
        lines.append("The test contact was written but could not be read back.")
    else:
        lines.append(f"Wrote \"{result.get('name', '')}\", read it back, "
                     + ("deleted it and checked it is gone." if result.get("delete_verified")
                        else "but the delete could not be confirmed."))
    u = result.get("units") or {}
    if result.get("read_back"):
        for item in u.get("dropped", []):
            lines.append(f"  dropped: {item['kind']} {item.get('sent', '')}".rstrip())
        for item in u.get("renamed", []):
            note = " (letter case only)" if item.get("case_only") else ""
            lines.append(f"  renamed: {item['kind']} label \"{item['sent']}\" came back \"{item['got']}\"{note}")
        for item in u.get("reencoded", []):
            lines.append(f"  re-encoded: picture, {item['sent_bytes']} bytes sent, {item['got_bytes']} came back")
        for item in u.get("changed", []):
            if item.get("what") == "primary":
                lines.append(f"  changed: {item['kind']} {item['unit'].split(':', 2)[-1]} "
                             f"primary {'yes' if item['sent'] else 'no'} came back "
                             f"{'yes' if item['got'] else 'no'}")
            else:
                lines.append(f"  changed: {item['kind']} \"{item['sent']}\" came back \"{item['got']}\"")
        for item in u.get("added", []):
            lines.append(f"  added: {item['kind']} {item.get('got', '')}".rstrip())
        touched = {i["unit"] for i in [*u.get("renamed", []), *u.get("reencoded", []), *u.get("changed", [])]}
        total = len(u.get("kept", [])) + len(u.get("dropped", [])) + len(touched)
        lines.append(f"  kept as sent: {len(u.get('kept', []))} of {total} values")
        if u.get("outside_caps"):
            lines.append("  not expected back (this kind of account does not hold them): "
                         + ", ".join(u["outside_caps"]))
    lu = result.get("long_uid") or {}
    if lu:
        lines.append(f"Long uid ({lu.get('length', LONG_UID_LENGTH)} characters): {lu.get('words', '')}")
    lines.append(f"Whether iCloud refuses a contact imported with its original long uid: "
                 f"{result.get('icloud_long_uid', 'UNCONFIRMED')}.")
    for err in result.get("errors") or []:
        lines.append(f"Problem: {err}")
    if result.get("read_back"):
        prop = propose(result)
        lines.append("Suggested settings (nothing is changed until you confirm):")
        lines += [f"  - {w}" for w in prop["words"] if w]
    return lines
