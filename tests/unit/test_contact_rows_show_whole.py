"""Every detail of a contact shows whole, in the editor and in the read view.

Layer: L5

The owner (2026-12-06), with a screenshot of the editor: "the numbers etc dont display make the default just a
icon and arrange so it always shows this is for all details in edit and view". An email or phone row was a
label combo, the value and a "Set default" button side by side, and the value was left a few characters
(".com", "4751"); the address boxes were cut to "To..." and "Riyad". Now the Default marker is an icon, a value
sits beside its label only while it fits there whole and goes to a line of its own when it does not, an address
lays its boxes two to a line or one by the same test, and the read view wraps a long email or web address at
its dots and slashes instead of cutting it off - while Copy still gives back exactly what is there.
"""

from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLineEdit, QToolButton, QVBoxLayout, QWidget

from app.contacts.card import Card, Field
from app.ui.contacts.fields import FieldList, ValueBox
from app.ui.contacts.reader import ZWSP, ContactReader, WholeValue, breakable

FIELDS = [Field("email", "jayminpatel.personal@example.com", "home", primary=True),
          Field("email", "j.patel@consulting-firm.example", "work"),
          Field("phone", "+44 7911 123456", "mobile", primary=True),
          Field("phone", "+971 50 123 4751", "work"),
          Field("address", "Al Olaya Street, Riyadh", "home",
                {"street": "Al Olaya Street, Tower 7, Floor 12", "city": "Riyadh", "postcode": "12214",
                 "region": "Riyadh Province", "country": "Saudi Arabia"}),
          Field("url", "https://www.consulting-firm.example/people/jaymin-patel", "work")]


def _editor_rows(qtbot, width: int) -> tuple[QWidget, list[FieldList]]:
    host = QWidget()
    qtbot.addWidget(host)
    col = QVBoxLayout(host)
    lists = []
    for kind in ("email", "phone", "address", "url"):
        fl = FieldList(kind)
        fl.set_fields([f for f in FIELDS if f.kind == kind])
        col.addWidget(fl)
        lists.append(fl)
    host.resize(width, 10)
    host.show()
    for _ in range(3):
        QApplication.processEvents()
        host.resize(width, host.sizeHint().height())
    QApplication.processEvents()
    return host, lists


def _shows_whole(edit: QLineEdit | ValueBox) -> bool:
    if isinstance(edit, ValueBox):                       # it wraps, so its height is what has to be enough
        return edit.words_height() <= edit.viewport().height() and edit.verticalScrollBar().value() == 0
    return edit.fontMetrics().horizontalAdvance(edit.text()) + 12 <= edit.width()


def test_the_default_marker_is_an_icon_and_still_says_which_in_words(qtbot):
    _host, lists = _editor_rows(qtbot, 420)
    first, second = lists[0].rows
    for row in (first, second):
        assert row.main.toolButtonStyle() == Qt.ToolButtonStyle.ToolButtonIconOnly
        assert row.main.accessibleName() == "Main email"
    assert first.main.isChecked() and "is the default" in first.main.toolTip()
    assert not second.main.isChecked() and second.main.toolTip().startswith("Make this the default")
    assert first.main.text() == "Default" and second.main.text() == "Set default"   # the words, for the reader
    assert first.main.width() <= 40, "the marker should be an icon's width, not a word's"


@pytest.mark.parametrize("width", [420, 340, 300])
def test_every_value_in_the_editor_shows_whole(qtbot, width):
    host, lists = _editor_rows(qtbot, width)
    held = [e for fl in lists for r in fl.rows for e in [r.value, *r.parts.values()]
            if isinstance(e, (QLineEdit, ValueBox)) and e.text() and e.isVisible()]
    assert len(held) == 9
    cut = [(e.text(), e.width()) for e in held if not _shows_whole(e)]
    assert not cut, f"cut at {width}px: {cut}"
    assert host.width() <= width, "the rows should fit the panel, not push it wider"


def test_a_value_beside_its_label_always_has_the_room_it_needs(qtbot):
    """The label is held to a minimum width wider than its words need, and the row counted only the words: a
    value could stay on the label's line up to 36 pixels short (2026-12-25). Holds in any font, at any width."""
    beside = 0
    for width in range(300, 561, 10):
        _host, lists = _editor_rows(qtbot, width)
        for row in (r for fl in lists for r in fl.rows if r.kind != "address" and r.value_is_beside_label()):
            beside += 1
            assert row.value.width() >= row._needs(row.value), (
                f"{row.value.text()} at {width}px: {row.value.width()} wide, needs {row._needs(row.value)}")
    assert beside, "no value sat beside its label at any width, so nothing was checked"


def test_a_value_sits_beside_its_label_while_it_fits_and_under_it_when_it_does_not(qtbot):
    _host, lists = _editor_rows(qtbot, 420)
    phone, url = lists[1].rows[0], lists[3].rows[0]
    assert phone.value_is_beside_label()
    assert not url.value_is_beside_label()
    phone.value.setText("+44 7911 123456 extension 4751 - ask reception for the night desk, then the duty manager")
    QApplication.processEvents()
    assert not phone.value_is_beside_label() and _shows_whole(phone.value)
    phone.value.setText("+44 7911 123456")
    QApplication.processEvents()
    assert phone.value_is_beside_label()


def test_a_value_wider_than_the_panel_wraps_and_still_holds_one_line(qtbot):
    _host, lists = _editor_rows(qtbot, 300)
    box = lists[3].rows[0].value
    one_line = lists[1].rows[0].value.height()
    long = "https://www.consulting-firm.example/people/" + "jaymin-patel-" * 12
    box.setText(long)
    QApplication.processEvents()
    assert box.height() > one_line and _shows_whole(box) and box.text() == long
    box.setText("short.example")
    QApplication.processEvents()
    assert box.height() == one_line, "the box should come back to one line"
    QTest.keyClick(box, Qt.Key.Key_Return)
    assert box.text() == "short.example", "Enter should not start a second line"
    QApplication.clipboard().setText("one\r\ntwo\n")
    box.selectAll()
    box.paste()
    assert box.text() == "one two"
    assert lists[3].rows[0].to_field().value == "one two"


def test_an_address_is_two_boxes_to_a_line_when_wide_and_one_when_narrow(qtbot):
    _host, lists = _editor_rows(qtbot, 520)
    assert lists[2].rows[0].address_columns() == 2
    _host, lists = _editor_rows(qtbot, 300)
    assert lists[2].rows[0].address_columns() == 1


def test_the_address_and_website_rows_have_no_empty_value_box(qtbot):
    _host, lists = _editor_rows(qtbot, 420)
    address = lists[2].rows[0]
    assert not address.value.isVisible()
    assert all(b.isVisible() for b in address.findChildren(QToolButton) if b is address.remove)


# ---- the read view ---------------------------------------------------------------------------------------

def test_a_long_word_gets_break_points_and_ordinary_words_do_not():
    assert breakable("+44 7911 123456") == "+44 7911 123456"
    assert breakable("Riyadh") == "Riyadh"
    assert breakable("jayminpatel.personal@example.com").replace(ZWSP, "") == "jayminpatel.personal@example.com"
    assert breakable("jayminpatel.personal@example.com").count(ZWSP) == 3
    assert all(len(part) <= 16 for part in breakable("x" * 40).split(ZWSP))


def test_the_read_view_wraps_a_long_value_and_never_cuts_it(qtbot):
    card = Card(scalars={"given": "Jaymin", "family": "Patel"}, fields=list(FIELDS))
    reader = ContactReader()
    qtbot.addWidget(reader)
    reader.show_contact(1, card, kept_in=["Google"])
    reader.resize(340, 900)
    reader.show()
    QApplication.processEvents()
    values = [w for w in reader.details.findChildren(WholeValue) if w.text() in {f.value for f in FIELDS}]
    assert len(values) == 6
    for w in values:
        assert w.height() >= w.heightForWidth(w.width()), f"{w.text()!r} is cut off"
    url = next(w for w in values if w.text().startswith("https://"))
    line = url.fontMetrics().height()
    assert url.heightForWidth(url.width()) > line, "a web address wider than the panel should wrap"
    assert "jayminpatel.personal@example.com" in reader.text()          # text() is what it holds, no break points


def test_copy_from_the_read_view_gives_back_exactly_what_is_there(qtbot):
    label = WholeValue("jayminpatel.personal@example.com")
    qtbot.addWidget(label)
    label.setWordWrap(True)
    label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse
                                  | Qt.TextInteractionFlag.TextSelectableByKeyboard)
    label.show()
    label.setSelection(0, len(breakable(label.text())))
    QTest.keyClick(label, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
    QTest.keyRelease(label, Qt.Key.Key_Control)        # QTest leaves Qt believing Ctrl is held
    assert QApplication.clipboard().text() == "jayminpatel.personal@example.com"
    assert label.accessibleName() == "jayminpatel.personal@example.com"
