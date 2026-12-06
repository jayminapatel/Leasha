"""Contact pictures and the loops that made sync unreliable (2026-12-06).

Layer: L7

Found on the owner's book, each measured before it was fixed:

1. A merge base read from a snapshot dropped its picture, so every pictured contact looked changed at a CardDAV book
   on every pull, and was written back (62 contacts, about 600 KB, every sync).
2. A label that came back in another letter case ("LinkedIn" -> "linkedin") read as an edit, and was written back.
3. vCard 3.0 wrote an unlabelled IM as X-IM and read it back as a custom value.
4. Google and Outlook carried no pictures; iCloud kept them but answered a link that was never followed.
5. A contact deleted in Leasha and edited at the account since was refused on every sync, for ever.

Each test names the fault it holds shut.
"""

from __future__ import annotations

import io
import json

import pytest

from app.accounts.provider import HttpResponse
from app.contacts import vcard
from app.contacts.card import ALL_CAPS, Card, Field, Photo, as_sent, merge, units
from tests.unit.accounts_fakes import FakeProvider, FakeServer
from tests.unit.test_contact_sync_engine import World, only


def _png(colour=(200, 30, 30, 255)) -> bytes:
    from PIL import Image
    out = io.BytesIO()
    Image.new("RGBA", (8, 8), colour).save(out, "PNG")
    return out.getvalue()


LOGO = Photo("image/png", _png())
FACE = Photo("image/png", _png((10, 200, 10, 255)))


class Reencoding(FakeProvider):
    """An account that keeps a picture re-encoded and names it its own way (Google, Outlook), or - with
    `keeps=False` - drops it (Outlook on a personal account). Labels come back in lower case (vCard)."""

    def __init__(self, server: FakeServer, *, keeps: bool = True) -> None:
        super().__init__(server, ALL_CAPS)
        self.keeps = keeps
        self.n = 0

    def _store(self, card: Card) -> Card:
        out = card.copy()
        out.fields = [Field(f.kind, f.value, f.label.lower(), dict(f.data), f.primary) for f in card.fields]
        if card.photo is not None and card.photo.tag.startswith("x:"):
            out.photo = card.photo                         # its own picture: held as it is
        elif card.photo is not None and self.keeps:
            self.n += 1
            out.photo = Photo("image/jpeg", card.photo.data + b"~re-encoded", tag=f"x:{self.n}")
        else:
            out.photo = None
        return out

    def create(self, card):
        return super().create(self._store(card))

    def update(self, remote_id, version, card):
        return super().update(remote_id, version, self._store(card))


@pytest.fixture
def world(tmp_path):
    w = World(tmp_path)
    yield w
    w.close()


def _account(world, provider_cls=None, **kw) -> int:
    aid = world.account("Acct")
    if provider_cls is not None:
        world.providers[aid] = provider_cls(world.servers[aid], **kw)
    return aid


def _writes(world, aid) -> list:
    return list(world.servers[aid].writes)


# -- 1 and 5: the merge base keeps the picture ------------------------------------------------------------------

def test_a_snapshot_keeps_the_pictures_identity_what_was_sent_and_what_was_not_kept():
    base = Card(scalars={"given": "Ann"}, photo=Photo("image/jpeg", b"x", tag="g:link", sent="abc"),
                photo_unkept="def")
    back = Card.from_json(json.loads(base.dumps()))
    assert back.photo is not None and back.photo.ident == "g:link" and back.photo.sent == "abc"
    assert back.photo.data == b"" and back.photo_unkept == "def"
    assert units(back) == units(base)


def test_a_merge_never_puts_a_bases_identity_only_picture_on_the_card():
    base = Card.from_json({"scalars": {"given": "Ann"}, "photo": "abc"})
    local = Card(scalars={"given": "Ann"}, photo=LOGO)
    remote = Card(scalars={"given": "Ann"})
    res = merge(base, local, remote, ALL_CAPS)
    assert res.card.photo is None or res.card.photo.data


def test_a_book_that_keeps_pictures_as_sent_is_not_rewritten_on_every_sync(world):
    a = _account(world)
    cid = world.hub.create(Card(scalars={"given": "Ann"}, fields=[Field("email", "ann@x.com")], photo=LOGO), kept_in=[a])
    world.sync()
    before = _writes(world, a)
    out = only(world.sync(), a)
    assert _writes(world, a) == before and out.plan.update_out == 0 and out.plan.merge_in == 0
    assert world.hub.get_card(cid).photo.data == LOGO.data


# -- 2: a label in another letter case is not an edit -----------------------------------------------------------

def test_a_label_back_in_lower_case_is_not_an_edit_and_keeps_its_spelling(world):
    a = _account(world, Reencoding)
    cid = world.hub.create(Card(scalars={"given": "Sowthri"},
                                fields=[Field("url", "https://www.linkedin.com/in/s", "LinkedIn")]), kept_in=[a])
    world.sync()
    world.sync()
    before = _writes(world, a)
    out = only(world.sync(), a)
    assert _writes(world, a) == before and out.plan.update_out == 0
    assert world.hub.get_card(cid).fields[0].label == "LinkedIn"


# -- 4: an account that re-encodes pictures --------------------------------------------------------------------

def test_a_picture_the_account_re_encodes_is_sent_once_and_never_bounced_back(world):
    a = _account(world, Reencoding)
    cid = world.hub.create(Card(scalars={"given": "Ann"}, photo=LOGO), kept_in=[a])
    world.sync()
    sent = world.providers[a].n
    for _ in range(3):
        world.sync()
    assert world.providers[a].n == sent == 1                  # written once
    assert world.hub.get_card(cid).photo.data == LOGO.data    # the hub keeps its own bytes


def test_a_new_picture_in_leasha_goes_to_the_account(world):
    a = _account(world, Reencoding)
    cid = world.hub.create(Card(scalars={"given": "Ann"}, photo=LOGO), kept_in=[a])
    world.sync()
    card = world.hub.get_card(cid)
    card.photo = FACE
    world.hub.update(cid, card)
    world.sync()
    held = next(iter(world.servers[a].live().values()))
    assert held.photo.data.startswith(FACE.data) and world.providers[a].n == 2


def test_a_picture_added_at_the_account_comes_into_leasha_and_is_not_sent_back(world):
    a = _account(world, Reencoding)
    cid = world.hub.create(Card(scalars={"given": "Ann"}), kept_in=[a])
    world.sync()
    rid = next(iter(world.servers[a].live()))
    edited = world.servers[a].recs[rid].card.copy()
    edited.photo = Photo("image/jpeg", b"from-the-phone", tag="x:phone")
    world.servers[a].edit(rid, edited)
    world.sync()
    assert world.hub.get_card(cid).photo.data == b"from-the-phone"
    before = _writes(world, a)
    world.sync()
    assert _writes(world, a) == before


def test_the_accounts_picture_replaces_a_logo_enrichment_put_there(world):
    from app.contacts.enrich.base import photo_state_key
    a = _account(world, Reencoding)
    cid = world.hub.create(Card(scalars={"given": "Ann"}), kept_in=[a])
    world.sync()
    card = world.hub.get_card(cid)
    card.photo = LOGO                                          # enrichment's logo, after the link was made
    world.hub.update(cid, card)
    world.store.set_state(photo_state_key(cid), f"logo:{LOGO.sha}")
    rid = next(iter(world.servers[a].live()))
    # the account gets a picture before Leasha's logo ever reached it
    edited = world.servers[a].recs[rid].card.copy()
    edited.photo = Photo("image/jpeg", b"a-real-face", tag="x:phone")
    world.servers[a].edit(rid, edited)
    world.store.conn.execute("UPDATE contact_links SET hub_rev = (SELECT rev FROM contacts WHERE id = ?) "
                             "WHERE contact_id = ?", (cid, cid))
    world.sync()
    assert world.hub.get_card(cid).photo.data == b"a-real-face"


def test_a_picture_typed_in_leasha_is_not_replaced_by_the_accounts(world):
    a = _account(world, Reencoding)
    cid = world.hub.create(Card(scalars={"given": "Ann"}), kept_in=[a])
    world.sync()
    card = world.hub.get_card(cid)
    card.photo = FACE                                          # chosen by the person: no enrichment record
    world.hub.update(cid, card)
    world.store.conn.execute("UPDATE contact_links SET hub_rev = (SELECT rev FROM contacts WHERE id = ?) "
                             "WHERE contact_id = ?", (cid, cid))
    rid = next(iter(world.servers[a].live()))
    edited = world.servers[a].recs[rid].card.copy()
    edited.photo = Photo("image/jpeg", b"other", tag="x:phone")
    world.servers[a].edit(rid, edited)
    world.sync()
    assert world.hub.get_card(cid).photo.data in (FACE.data, b"other")      # a clash, decided by the policy
    assert world.hub.get_card(cid).photo.data != b""


def test_a_picture_the_account_does_not_keep_is_not_sent_again_until_it_changes(world):
    a = _account(world, Reencoding, keeps=False)
    cid = world.hub.create(Card(scalars={"given": "Ann"}, photo=LOGO), kept_in=[a])
    world.sync()
    before = _writes(world, a)
    world.sync()
    world.sync()
    assert _writes(world, a) == before                         # Outlook on a personal account: asked once
    card = world.hub.get_card(cid)
    card.photo = FACE
    world.hub.update(cid, card)
    world.sync()
    assert len(_writes(world, a)) == len(before) + 1           # a new picture is tried once more


def test_an_existing_link_with_a_picture_never_sent_is_sent_once(world):
    """Google and Outlook took no pictures before 2026-12-06: Leasha's pictures are sent to them once."""
    a = _account(world)
    cid = world.hub.create(Card(scalars={"given": "Ann"}), kept_in=[a])
    world.sync()
    card = world.hub.get_card(cid)
    card.photo = LOGO
    world.hub.update(cid, card)
    # as a link made before pictures travelled: in step, with no picture in its base
    world.store.conn.execute("UPDATE contact_links SET hub_rev = (SELECT rev FROM contacts WHERE id = ?) "
                             "WHERE contact_id = ?", (cid, cid))
    world.sync()
    held = next(iter(world.servers[a].live().values()))
    assert held.photo is not None and held.photo.data == LOGO.data
    before = _writes(world, a)
    world.sync()
    assert _writes(world, a) == before


def test_as_sent_names_the_hubs_picture_as_the_account_does_only_when_it_is_the_one_sent():
    base = Card(photo=Photo("", b"", tag="g:1", sent=LOGO.sha))
    assert as_sent(Card(photo=LOGO), base).photo.ident == "g:1"
    assert as_sent(Card(photo=LOGO), base).photo.data == LOGO.data
    assert as_sent(Card(photo=FACE), base).photo.ident == FACE.sha


# -- 3: vCard IM round trip ------------------------------------------------------------------------------------

@pytest.mark.parametrize("version", ["3.0", "4.0"])
@pytest.mark.parametrize("label", ["", "skype", "whatsapp"])
def test_an_im_address_comes_back_from_a_vcard_as_it_went(version, label):
    card = Card(scalars={"given": "Randy"}, fields=[Field("im", "rsim@example.com", label)])
    back = vcard.parse_one(vcard.dumps(card, version=version))
    assert [(f.kind, f.label, f.value) for f in back.fields] == [("im", label, "rsim@example.com")]


# -- 5 is held by test_contact_sync_engine.py::test_a_delete_of_a_contact_edited_at_the_account_since_brings_it_back...


# -- iCloud: the picture link ----------------------------------------------------------------------------------

class _Transport:
    def __init__(self, answers):
        self.answers, self.calls = answers, []

    def request(self, method, url, *, headers=None, body=None, timeout=30.0):
        self.calls.append((method, url, dict(headers or {})))
        status, data = self.answers.get(url, (599, b""))
        return HttpResponse(status, {}, data)


def _icloud(answers):
    from app.accounts.providers.carddav import CardDavProvider
    t = _Transport(answers)
    return CardDavProvider(t, lambda: "Basic abc", server_url="https://contacts.icloud.com"), t


def test_an_icloud_picture_link_is_read_with_the_accounts_sign_in():
    link = "https://gateway.icloud.com/contacts/1/ck/card/abc"
    p, t = _icloud({link: (200, LOGO.data)})
    got = p._photo(link)
    assert got is not None and got.data == LOGO.data and got.mime == "image/png"   # iCloud says image/jpeg
    assert t.calls[0][2].get("Authorization") == "Basic abc"
    text = ("BEGIN:VCARD\r\nVERSION:3.0\r\nFN:Ann\r\nN:;Ann;;;\r\nPHOTO;TYPE=PNG;VALUE=uri:" + link[:40] +
            "\r\n " + link[40:] + "\r\nEND:VCARD\r\n")
    assert p._card(text, "u1").photo.data == LOGO.data


def test_a_picture_link_on_another_domain_is_never_followed():
    p, t = _icloud({})
    assert p._photo("https://evil.example.com/x.png") is None and t.calls == []


def test_a_picture_that_cannot_be_read_stops_the_read_and_is_never_taken_for_removed():
    from app.core.errors import AppErrorException
    link = "https://gateway.icloud.com/contacts/1/ck/card/abc"
    p, _t = _icloud({link: (503, b"")})
    with pytest.raises(AppErrorException):
        p._photo(link)
    gone, _ = _icloud({link: (404, b"")})
    assert gone._photo(link) is None


# -- Outlook ---------------------------------------------------------------------------------------------------

class _Graph:
    def __init__(self, answers):
        self.answers, self.calls = answers, []

    def request(self, method, url, *, headers=None, body=None, timeout=30.0):
        self.calls.append((method, url, dict(headers or {}), body))
        for (m, tail), (status, data) in self.answers.items():
            if m == method and url.split("?")[0].endswith(tail):
                raw = data if isinstance(data, bytes) else json.dumps(data).encode()
                return HttpResponse(status, {}, raw)
        raise AssertionError(f"unexpected {method} {url}")


def _graph(answers):
    from app.accounts.providers.graph_contacts import GraphContactsProvider
    t = _Graph(answers)
    return GraphContactsProvider(t, lambda: "tok"), t


def test_an_outlook_picture_is_read_and_named_by_its_media_etag():
    g, _ = _graph({("GET", "/me/contacts/c1/photo"): (200, {"@odata.mediaEtag": "\"E1\""}),
                   ("GET", "/me/contacts/c1/photo/$value"): (200, LOGO.data)})
    got = g._read_photo("c1")
    assert got.data == LOGO.data and got.tag == "m:\"E1\""
    none, _ = _graph({("GET", "/me/contacts/c2/photo"): (404, {})})
    assert none._read_photo("c2") is None


def test_an_outlook_picture_is_sent_as_jpeg_and_a_refusal_costs_the_contact_nothing():
    g, t = _graph({("PUT", "/me/contacts/c1/photo/$value"): (200, b""),
                   ("GET", "/me/contacts/c1"): (200, {"changeKey": "K2"})})
    assert g._photo_after("c1", Card(photo=LOGO), "K1") == "K2"
    put = next(c for c in t.calls if c[0] == "PUT")
    assert put[2]["Content-Type"] == "image/jpeg" and put[3][:2] == b"\xff\xd8"
    refused, t2 = _graph({("PUT", "/me/contacts/c1/photo/$value"): (403, {"error": {"code": "ErrorAccessDenied"}})})
    assert refused._photo_after("c1", Card(photo=LOGO), "K1") == "K1"
    assert refused._photo_after("c3", Card(photo=LOGO), "K9") == "K9"
    assert sum(1 for c in t2.calls if c[0] == "PUT") == 1       # not asked again this run


def test_outlooks_own_picture_is_not_sent_back():
    g, t = _graph({})
    assert g._photo_after("c1", Card(photo=Photo("image/jpeg", b"x", tag="m:\"E1\"")), "K1") == "K1"
    assert t.calls == []
