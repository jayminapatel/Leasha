"""CardDAV batches written over several connections at once.

Contact sync that settles (docs/WORKORDER-contact-sync-that-settles.md), items 3a and 3b. One request at a time,
790 deletes took 422 s on the owner's CardDAV book and 475 s on iCloud (25 Nov). `create_many` / `update_many` /
`delete_many` now write `connections` contacts at once (4 by default, the `carddav_connections` account setting).
These pin: the pool is at least 2.5 times faster than one connection on a server that takes 0.05 s a request (3b's
measurement), every result comes back in the order the contacts were given, the first 429 or 503 drops the rest
of the batch to one connection and the refused contact is written once more, `connections=1` sends exactly what it
always sent, and group cards are still written once a batch. Whether iCloud itself takes 4 connections is
UNCONFIRMED until measured against it.

`SlowBook` is an in-memory CardDAV book behind the `Transport` contract that sleeps on every request and counts how
many are in flight; `person` is reused from `test_provider_carddav_server.py`.
"""

from __future__ import annotations

import threading
import time
from typing import Optional

import pytest

from app.accounts.http import Meter, RetryingTransport
from app.accounts.provider import HttpResponse
from app.accounts.providers.carddav import CardDavProvider
from app.accounts.store import AccountSettings
from app.core.errors import AppErrorException

from tests.unit.test_provider_carddav_server import person

BOOK = "https://dav.example.org/book/"


class SlowBook:
    """A CardDAV book in memory: PUT, GET and DELETE with etags, `delay` seconds a request. `limit_at`: the request
    with that number (from 1) is answered 429 once, the way a server that wants fewer connections would."""

    def __init__(self, delay: float = 0.05, limit_at: Optional[int] = None, status: int = 429) -> None:
        self.delay, self.limit_at, self.status = delay, limit_at, status
        self.items: dict[str, tuple[str, str]] = {}
        self.lock = threading.Lock()
        self.seq = 0
        self.in_flight = 0
        self.peak = 0
        #: [method, name, answer status, in flight when it started, started at, answered at]
        self.log: list[list] = []
        self.refuse_all: Optional[int] = None

    def request(self, method, url, *, headers=None, body=None, timeout=30.0) -> HttpResponse:
        assert url.startswith(BOOK), url
        name = url[len(BOOK):]
        headers = dict(headers or {})
        with self.lock:
            self.in_flight += 1
            self.peak = max(self.peak, self.in_flight)
            number = len(self.log) + 1
            self.log.append([method, name, 0, self.in_flight, time.perf_counter(), 0.0])
        try:
            time.sleep(self.delay)
            with self.lock:
                resp = self._answer(method, name, headers, body, number)
                self.log[number - 1][2] = resp.status
                self.log[number - 1][5] = time.perf_counter()
                return resp
        finally:
            with self.lock:
                self.in_flight -= 1

    def _answer(self, method, name, headers, body, number) -> HttpResponse:
        if self.refuse_all is not None:
            return HttpResponse(self.refuse_all, {}, b"")
        if self.limit_at is not None and number == self.limit_at:
            return HttpResponse(self.status, {"retry-after": "0"}, b"slow down")
        have = self.items.get(name)
        match = headers.get("If-Match")
        if method == "PUT":
            if headers.get("If-None-Match") == "*" and have is not None:
                return HttpResponse(412, {}, b"")
            if match is not None and (have is None or have[0] != match):
                return HttpResponse(412, {}, b"")
            self.seq += 1
            etag = f'"e{self.seq}"'
            self.items[name] = (etag, (body or b"").decode("utf-8"))
            return HttpResponse(201 if have is None else 204, {"etag": etag}, b"")
        if method == "GET":
            if have is None:
                return HttpResponse(404, {}, b"")
            return HttpResponse(200, {"etag": have[0]}, have[1].encode("utf-8"))
        if method == "DELETE":
            if have is None:
                return HttpResponse(404, {}, b"")
            if match is not None and have[0] != match:
                return HttpResponse(412, {}, b"")
            del self.items[name]
            return HttpResponse(204, {}, b"")
        return HttpResponse(405, {}, b"")

    def of(self, method: str) -> list[list]:
        return [row for row in self.log if row[0] == method]


def make(book, connections: int, **kw) -> CardDavProvider:
    kw.setdefault("group_mode", "categories")
    return CardDavProvider(book, lambda: "Basic x", addressbook_url=BOOK, connections=connections, **kw)


def seeded(n: int, connections: int, delay: float = 0.05) -> tuple[SlowBook, CardDavProvider, list]:
    """A book holding `n` contacts made by the connector, written with no delay."""
    book = SlowBook(delay=0.0)
    cd = make(book, connections)
    made = cd.create_many([person(f"P{i:02d}") for i in range(n)])
    assert all(r.ok for r in made)
    book.delay = delay
    book.log.clear()
    book.peak = 0
    return book, cd, made


# ---------------------------------------------------------------- 3b: measured, before and after

def _timed_deletes(connections: int, n: int = 40) -> tuple[float, SlowBook, list]:
    book, cd, made = seeded(n, connections)
    started = time.perf_counter()
    out = cd.delete_many([(r.remote_id, book.items[r.remote_id][0]) for r in made])
    return time.perf_counter() - started, book, out


@pytest.mark.slow
def test_forty_deletes_over_four_connections_are_at_least_two_and_a_half_times_faster():
    one, book1, out1 = _timed_deletes(1)
    four, book4, out4 = _timed_deletes(4)
    assert all(r.ok for r in out1) and all(r.ok for r in out4)
    assert not book1.items and not book4.items
    assert book1.peak == 1 and book4.peak == 4
    assert one / four >= 2.5, f"one connection {one:.2f} s, four {four:.2f} s"


@pytest.mark.slow
def test_forty_creates_over_four_connections_are_faster_and_each_result_is_its_own_contact():
    def timed(connections: int):
        book = SlowBook()
        cd = make(book, connections)
        cards = [person(f"P{i:02d}") for i in range(40)]
        started = time.perf_counter()
        out = cd.create_many(cards)
        return time.perf_counter() - started, book, out

    one, _b1, _o1 = timed(1)
    four, book, out = timed(4)
    assert one / four >= 2.5, f"one connection {one:.2f} s, four {four:.2f} s"
    for i, r in enumerate(out):                                   # result i is the contact given i-th
        assert r.ok and f"P{i:02d}" in book.items[r.remote_id][1]


# ---------------------------------------------------------------- results in order

def test_each_result_is_in_the_place_of_its_contact_conflicts_and_refusals_included():
    book, cd, made = seeded(12, 4, delay=0.01)
    items = []
    for i, r in enumerate(made):
        etag = '"stale"' if i in (2, 7) else book.items[r.remote_id][0]
        items.append((r.remote_id, etag, person(f"New{i:02d}")))
    out = cd.update_many(items)
    assert [r.conflict for r in out] == [i in (2, 7) for i in range(12)]
    for i, r in enumerate(out):
        if i not in (2, 7):
            assert r.ok and r.remote_id == made[i].remote_id
            assert f"New{i:02d}" in book.items[r.remote_id][1]

    gone = cd.delete_many([(made[0].remote_id, '"stale"'), ("nobody.vcf", ""), (made[1].remote_id, "")])
    assert [(r.ok, r.conflict) for r in gone] == [(False, True), (True, False), (True, False)]
    assert gone[1].remote_id == "nobody.vcf" and gone[2].remote_id == made[1].remote_id


# ---------------------------------------------------------------- a server that asks for fewer connections

def _one_at_a_time_after(book: SlowBook) -> None:
    """Every request that started once the refused one and those in flight with it were answered was alone."""
    refused = next(row for row in book.log if row[2] in (429, 503))
    drained = max(row[5] for row in book.log if row[4] <= refused[5])
    later = [row for row in book.log if row[4] >= drained]
    assert later, "the batch should have gone on after the refusal"
    assert all(row[3] == 1 for row in later), [row[3] for row in later]


@pytest.mark.parametrize("status", [429, 503])
def test_a_429_or_503_the_transport_waits_out_drops_the_rest_of_the_batch_to_one_connection(status):
    book, _cd, made = seeded(24, 4, delay=0.01)
    book.limit_at, book.status = 3, status
    meter = Meter()
    cd = make(RetryingTransport(book, sleep=lambda s: None, meter=meter), 4)
    out = cd.delete_many([(r.remote_id, book.items[r.remote_id][0]) for r in made])
    assert all(r.ok for r in out) and not book.items
    assert meter.retries == 1                                 # the transport's own retry rule sent it once more
    _one_at_a_time_after(book)


def test_a_429_that_reaches_the_connector_is_written_once_more_on_one_connection():
    book, cd, made = seeded(24, 4, delay=0.01)
    book.limit_at = 5
    out = cd.delete_many([(r.remote_id, book.items[r.remote_id][0]) for r in made])
    assert all(r.ok for r in out) and not book.items
    refused_name = book.log[4][1]
    assert [row[2] for row in book.log if row[1] == refused_name] == [429, 204]
    _one_at_a_time_after(book)


def test_with_one_connection_a_429_that_reaches_the_connector_stops_the_batch_as_before():
    book, cd, made = seeded(6, 1, delay=0.0)
    book.limit_at = 2
    with pytest.raises(AppErrorException) as caught:
        cd.delete_many([(r.remote_id, book.items[r.remote_id][0]) for r in made])
    assert caught.value.error.code == "ERR_PROVIDER_LIMIT"
    assert len(book.log) == 2


def test_a_sign_in_failure_on_any_connection_stops_the_whole_batch():
    book, cd, made = seeded(20, 4, delay=0.01)
    book.refuse_all = 401
    with pytest.raises(AppErrorException) as caught:
        cd.delete_many([(r.remote_id, "") for r in made])
    assert caught.value.error.code == "ERR_ACCOUNT_SIGNIN_EXPIRED"
    assert len(book.log) <= 4                                 # each connection stopped at its first refusal


# ---------------------------------------------------------------- one connection is what it always was

def test_one_connection_sends_every_request_in_order_one_at_a_time():
    book, cd, made = seeded(10, 1, delay=0.0)
    out = cd.delete_many([(r.remote_id, book.items[r.remote_id][0]) for r in made])
    assert all(r.ok for r in out)
    assert [row[1] for row in book.log] == [r.remote_id for r in made]
    assert book.peak == 1

    cards = [person(f"Q{i}") for i in range(5)]
    book.log.clear()
    made = cd.create_many(cards)
    assert [row[1] for row in book.of("PUT")] == [r.remote_id for r in made]
    assert all(row[3] == 1 for row in book.log)


def test_the_connection_count_is_clamped_to_one_to_eight():
    book = SlowBook()
    assert make(book, 0).connections == 1
    assert make(book, 99).connections == CardDavProvider.MAX_CONNECTIONS == 8
    assert CardDavProvider(book, lambda: "Basic x", addressbook_url=BOOK).connections == 1   # the setting gives 4


# ---------------------------------------------------------------- group cards, once a batch

def _group_card(book: SlowBook) -> tuple[str, str]:
    return next((n, t) for n, (_e, t) in book.items.items() if "KIND:group" in t)


def test_deleting_many_in_parallel_takes_them_out_of_their_group_card_with_one_write():
    book = SlowBook(delay=0.0)
    cd = make(book, 4, group_mode="cards")
    cards = [person(f"G{i}") for i in range(8)]
    for c in cards:
        c.groups = ["Team"]
    made = cd.create_many(cards)
    assert all(r.ok for r in made)
    group, text = _group_card(book)
    assert text.count("X-ADDRESSBOOKSERVER-MEMBER") == 8
    book.log.clear()

    out = cd.delete_many([(r.remote_id, book.items[r.remote_id][0]) for r in made[:6]])
    assert all(r.ok for r in out)
    assert [row for row in book.of("PUT")] and all(row[1] == group for row in book.of("PUT"))
    assert len(book.of("PUT")) == 1                           # one write of the group card for six deletes
    _name, text = _group_card(book)
    assert text.count("X-ADDRESSBOOKSERVER-MEMBER") == 2


# ---------------------------------------------------------------- the setting

def test_the_setting_defaults_to_four_and_a_stored_value_is_clamped():
    assert AccountSettings().carddav_connections == 4
    assert AccountSettings.from_json('{"carddav_connections": 0}').carddav_connections == 1
    assert AccountSettings.from_json('{"carddav_connections": 50}').carddav_connections == 8
    assert AccountSettings.from_json('{"carddav_connections": "lots"}').carddav_connections == 4
    assert AccountSettings.from_json(AccountSettings(carddav_connections=2).to_json()).carddav_connections == 2
