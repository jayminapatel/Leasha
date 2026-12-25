"""Colours, and following the system theme rather than imposing one.

Layer: L5

The first version hardcoded a dark palette. On a machine set to light mode that
is not a style choice, it is a bug: the application looks like it belongs to a
different operating system, and on a bright screen in an office it is harder to
read, not easier.

**The palette is one set of names with two sets of values.** Every rule below
refers to a token - `surface`, `text`, `accent` - so the two themes cannot drift
apart, and adding a third (high contrast, say) means adding values rather than
rewriting rules. Qt stylesheets have no variables, so the substitution happens
in Python before the sheet is handed to Qt.

**Detection, not a setting.** Qt 6.5 exposes the OS preference through
`QStyleHints.colorScheme()`, and it changes at runtime when somebody flips the
system switch. There is a manual override for the cases where the OS is wrong
about what somebody wants, but the default is to follow.
"""

from __future__ import annotations

from typing import Optional

__all__ = [
    "Theme", "palette_for", "stylesheet", "detect_scheme", "SCHEMES",
    "theme_colours", "RADIUS", "BUTTON", "TOOLTIP", "TOOLTIP_SIZES", "tooltip_tokens",
    "SPACING", "SPACE_XS", "SPACE_S", "SPACE_M", "SPACE_L", "SPACE_XL",
    "FOCUS_WIDTH", "FOCUS", "WEIGHT", "weight", "radius_px",
]

SCHEMES = ("system", "light", "dark")


class Theme:
    LIGHT = "light"
    DARK = "dark"


#: Both palettes, same keys. A token missing from one is a visible bug in that
#: theme only, which is exactly the sort of thing nobody notices for months - so
#: a test asserts the two have identical key sets.
PALETTES: dict[str, dict[str, str]] = {
    Theme.DARK: {
        # **Near-neutral, and deliberately low in chroma.** The old greys were
        # blue-tinted, which reads as a consumer app; a tool somebody keeps open
        # all day should recede. Two steps of lift - window, surface - and one
        # more for a raised control, rather than four barely-distinguishable
        # greys nobody could order by eye.
        "window": "#191a1c",
        "surface": "#1f2023",
        "surface_alt": "#26282b",
        "surface_hover": "#2d2f33",
        "border": "#303236",
        "border_strong": "#3d4045",
        "divider": "#26282b",
        "text": "#e4e6e8",
        "text_dim": "#a0a6ac",
        # **Faint, but still readable** (order 0x section 9, 2026-09-27). This
        # was #71777e: 3.6 to 1 on a card and 3.9 on the window, and it is the
        # colour of every result count, hint, table header and "Nothing logged
        # yet" - small text that WCAG AA asks to reach 4.5. Lifted just far
        # enough: 5.1 on a card, 5.4 on the window, still clearly quieter than
        # `text_dim`. Was #71777e, if the old look is ever wanted back.
        "text_faint": "#8a9097",
        # **The accent is the brand navy, lifted for a dark ground.** The old
        # blue read as "any Qt app"; the UI Redesign order (202626160950 §0.1)
        # made the splash's navy the one colour the shell owns. On black the
        # navy itself vanishes, so the dark accent is the same hue raised to a
        # lavender that still reads as the same family beside the rail.
        "accent": "#9d8cf0",
        # **A press is seen** (review 2026-10-14, DS-12): the filled button's
        # `:pressed` was its rest colour, so a click gave no feedback. A step
        # darker than the accent, as the hover (`focus_ring`) is a step lighter;
        # `accent_on` on it measures 4.8 to 1.
        "accent_pressed": "#8473e0",
        "accent_soft": "#2a2150",
        "accent_text": "#c3b7ff",
        "accent_bar": "#9d8cf0",
        "focus_ring": "#ab9cf5",
        "highlight": "#ffd479",
        # **The rail is a neutral grey, not the brand navy** (owner direction,
        # 2026-09-16: the rail should read as a Windows-style side pane that
        # follows the theme, not a fixed-colour brand strip). Built from the
        # same surface tokens as everything else so it stays aligned with the
        # rest of the window rather than drifting as its own palette; the
        # selected item keeps a soft accent tint so it still reads as chosen.
        "rail": "#26282b",             # == surface_alt
        "rail_text": "#a0a6ac",        # == text_dim
        "rail_on": "#ffffff",
        "rail_on_text": "#ffffff",     # text on the rail's own hover/selected fill
        # **Text and icons on a solid accent fill** - the "Open" button, a chip's
        # remove cross under the pointer. Near-black here, because the dark
        # accent is a light lavender: the white `rail_on` these used measured
        # 2.8 to 1 on it (order 0x section 9, 2026-09-27), under the 4.5 body
        # text needs. This is 6.5 to 1. `rail_on` keeps its other uses.
        "accent_on": "#15131f",
        "rail_on_bg": "#2a2150",       # == accent_soft
        "rail_hover": "#2d2f33",       # == surface_hover
        # **Kind badges carry the brand stripes** (§0.1-5), identical in both
        # palettes by design - a badge is a label, and a label that changes
        # hue with the theme is two labels. 2026-10-04, the brand assessment:
        # the splash's three colours with a white word on them measured
        # 2.1:1 on orange and 2.4:1 on lime, so the badges are the brand's
        # text-safe tints of the same hues (brand.json `textSafe`) - white on
        # them is 5.8, 5.6, 5.0 and 5.4 to 1. The splash keeps the full
        # colours: there they are stripes, not grounds for a word.
        "kind_doc": "#0866bd",
        "kind_mail": "#a35200",
        "kind_code": "#6b7600",
        "kind_other": "#6c6685",       # the brand's chrome
        # A chip is a removable filter drawn on the accent's soft ground.
        "chip_bg": "#2a2150",
        "chip_text": "#c3b7ff",
        # A toast inverts the ground so it is seen without being loud.
        "toast_bg": "#e8e5f2",
        "toast_text": "#15131f",
        # Matched words get a tinted ground behind them (§4c) rather than bold
        # alone; `highlight` stays for the accessible text and older callers.
        "mark": "#4a3a00",
        "mark_text": "#ffe08a",
        "warning": "#d98b5b",
        # **A third state, added for the log.** `warning` was the only
        # not-fine colour, and a log that paints an error the same as a
        # warning cannot answer the question it is open to answer - *which
        # lines are the bad ones*. Muted rather than pillar-box: this sits in
        # a wall of text, and a saturated red at 12px vibrates against a dark
        # ground. See `ui/log_lines.TOKENS`, which names it and never a value.
        "danger": "#d97070",
        # **The fine state** (2026-10-12). "Ready" in the file-types table and
        # a diff's added lines had no token, so each had its own green -
        # `#2e7d32` and `#2da44e`, 3.2 to 1 on a dark card, both under the 4.5
        # a word in a table needs. A muted green to sit beside `danger`: 6.0 to
        # 1 on a card, 6.5 on the window, 5.5 on `surface_alt`.
        "success": "#5fae73",
        # **The photo viewer's ground, the same in both palettes** (2026-10-12).
        # A photograph is judged against near-black whatever the window's theme
        # is, so this is a fixed backdrop like the kind badges are fixed labels.
        # White on it is 18.9 to 1; the month pill is this at alpha 150 over a
        # thumbnail, and over a white one the white word still measures 4.7.
        "backdrop": "#111111",
        "backdrop_text": "#ffffff",
        # Text on `accent` where a line edit selects. The dark theme's accent is a
        # light violet, so the text on it is dark (2026-10-08, the owner: white on
        # it, and dark on the light theme's near-black indigo, could not be read).
        "selection_text": "#15131f",
        "scroll": "#3a3d42",
        "scroll_hover": "#4c5057",
    },
    Theme.LIGHT: {
        # Warm-neutral rather than blue-grey, for the same reason as the dark
        # palette: a quieter ground makes the content the only thing with
        # colour in it.
        "window": "#f7f7f8",
        "surface": "#ffffff",
        "surface_alt": "#f0f1f3",
        "surface_hover": "#e8eaed",
        "border": "#dcdee2",
        "border_strong": "#c2c6cc",
        "divider": "#ebecef",
        "text": "#1b1d20",
        "text_dim": "#585e66",
        # Darkened for the same reason as the dark palette's (0x section 9):
        # #858b93 was 3.4 to 1 on white and 3.2 on the window. This is 4.9 and
        # 4.6, and still lighter than `text_dim`. Was #858b93.
        "text_faint": "#6b7178",
        # The brand's indigo, `15084B` (2026-10-04; was the splash's navy
        # #2b1a7a, a second indigo nobody had measured against the first).
        # 18.0 to 1 on white; the soft ground is the same hue at a whisper.
        "accent": "#15084b",
        # Between the near-black rest and the lighter hover, so all three differ
        # (DS-12); white on it is 13.5 to 1.
        "accent_pressed": "#2a1a80",
        "accent_soft": "#e9e4fb",
        "accent_text": "#15084b",
        "accent_bar": "#15084b",
        "focus_ring": "#4a37b0",
        # See the dark palette's comment: a neutral grey rail, aligned with
        # the rest of the window's own surface tokens rather than a fixed
        # navy. `rail_on` stays white - it is also used elsewhere (chip
        # removal) for text on a dark accent fill - so the rail's own
        # hover/selected text uses `rail_on_text` instead, dark enough to
        # read on this theme's light grey/light accent fills.
        # (2026-09-27, order 0x section 9: chip removal and the "Open" button
        # now take `accent_on` below, not `rail_on`, and the rail's chosen icon
        # takes `rail_on_text`. `rail_on` is still white in both themes.)
        "rail": "#f0f1f3",             # == surface_alt
        "rail_text": "#585e66",        # == text_dim
        "rail_on": "#ffffff",
        "rail_on_text": "#15084b",     # == accent_text
        # White on the navy accent: 13.7 to 1. See the dark palette's note.
        "accent_on": "#ffffff",
        "rail_on_bg": "#e9e4fb",       # == accent_soft
        "rail_hover": "#e8eaed",       # == surface_hover
        "kind_doc": "#0866bd",
        "kind_mail": "#a35200",
        "kind_code": "#6b7600",
        "kind_other": "#6c6685",
        "chip_bg": "#e9e4fb",
        "chip_text": "#15084b",
        "toast_bg": "#1b1826",
        "toast_text": "#f6f5f9",
        "mark": "#fff0c2",
        "mark_text": "#4a3400",
        "scroll": "#c9ccd1",
        "scroll_hover": "#adb1b8",
        # Darker than the dark theme's, because yellow highlight on white is
        # nearly invisible - the same token needs a different value, which is
        # the whole reason these are two palettes rather than one with a flag.
        "highlight": "#8a5a00",
        "warning": "#a5541f",
        # Darker than the dark theme's, for the same reason the highlight is:
        # the same token needs a different value on a white ground, which is
        # why these are two palettes rather than one with a flag.
        "danger": "#a32020",
        # Darker than the dark theme's green for the same reason again: 5.3 to
        # 1 on white, 5.0 on the window, 4.7 on `surface_alt`. The old diff
        # green `#2da44e` was 3.2 on white. See the dark palette's note.
        "success": "#2a7a3b",
        # Identical to the dark palette's - see the note there.
        "backdrop": "#111111",
        "backdrop_text": "#ffffff",
        "selection_text": "#ffffff",
    },
}

#: One sheet, written against tokens. `{token}` is substituted before Qt sees it.
_TEMPLATE = """
/* **One type scale, and a dense one.** Sizes were chosen per-widget - 13, 15,
   12, 11, 10 - which is five sizes doing the work of three and no relationship
   between them. Four steps now, all multiples of one chosen body size (12px by
   default, Settings > Appearance): small for secondary and metadata, body,
   large for the search box, display for the one headline that earns it. A tool
   somebody keeps open all day wants more on screen, not larger letters. */
QWidget {{ background: {window}; color: {text}; font-size: {body}; }}
/* **Text draws on whatever is behind it.** The rule above gives every widget the
   window colour, labels and check boxes included, so on a card (a group box, the
   toast, the rail pill) each one painted a grey box of its own around its text.
   Found on 2026-09-20 by grabbing the real window on Windows at 125%: every
   settings row and the whole of the toast had them. An id rule with its own
   background still wins over this one. */
QLabel, QCheckBox, QRadioButton {{ background: transparent; }}

/* **The search box is the one control that should feel large.** Everything
   else tightens; this stays roomy because it is where every session starts and
   because a cramped input invites cramped queries.

   **Every other text box is body size** (2026-10-10). This rule used to say
   `large` for every QLineEdit, which made the address, shortcut and key boxes
   in Settings 15px beside 13px labels, drop-downs and number fields - and
   larger than the chat message box, a QPlainTextEdit at 13px. `#searchBox`
   below carries the large size itself. */
QLineEdit, #contactValue {{
    background: {surface}; border: 1px solid {border}; border-radius: {radius_input};
    padding: 7px 10px; font-size: {body}; selection-background-color: {accent};
    selection-color: {selection_text};
}}
QLineEdit:hover, #contactValue:hover {{ border-color: {border_strong}; }}
/* Selected text in every text view reads as dark-on-tint, the way the search
   box's drop-down does. Left to the system it was Windows' selection blue
   behind black text, which nobody could read (2026-10-08). */
QTextEdit, QPlainTextEdit, QTextBrowser {{
    selection-background-color: {accent_soft}; selection-color: {text};
}}
/* **The one box that is the app** (202626160950 §3). Larger radius, a
   stronger edge, and a shadow-less lift by contrast alone - Qt stylesheets
   have no box-shadow, so the surface colour against the window does the
   lifting. `#searchBox` is the Search page's input; every other QLineEdit
   keeps the rule above. */
#searchBox {{
    border: 1px solid {border_strong}; border-radius: {radius_box};
    padding: 9px 14px; font-size: {large};
}}
#searchBox:focus {{ border: {focus_width} solid {focus_ring}; padding: 8px 13px; }}
/* The same box in its opening state, centred and roomy - roomier at the sides
   only (UI phase B): the box no longer moves between the two states, and a
   taller opening box would still have shifted everything under it. */
#searchBox[empty_state="true"] {{ padding: 9px 20px; font-size: {large}; }}
#searchBox[empty_state="true"]:focus {{ padding: 8px 19px; }}
/* **Two pixels of accent, not one.** A focus ring that only changes hue is
   invisible to somebody who cannot separate those hues, and hard to spot for
   everybody else on a dense screen. Width carries it as well as colour - the
   same reasoning as `#statWarn` and the tab bar.

   **One width for every ring** (review 2026-10-14, DS-4): `focus_width`, 2px,
   on every `:focus` rule in this sheet and in the painted rows
   (`widgets/paint_kit.py`). Where a control's resting border is 1px or none,
   its focus rule takes the difference off the padding, so focus never moves
   the words inside it. */
QLineEdit:focus, #contactValue:focus {{ border: {focus_width} solid {focus_ring}; padding: 6px 9px; }}
QLineEdit:disabled, #contactValue:disabled {{ background: {surface_alt}; color: {text_faint}; }}

/* QListView is named explicitly. The results list stopped being a
   QListWidget when rows became data rather than widgets, and this rule was
   not updated - so the one list people look at most had no surface, no
   border and no radius, while every other list did. */
QListWidget, QListView, QTableWidget, QTableView, QPlainTextEdit, QTreeWidget, QTreeView {{
    background: {surface}; border: 1px solid {border}; border-radius: {radius_control};
    /* Rows own their own separation; a grid of lines is the single most dated
       thing a Qt table does. */
    gridline-color: {divider};
    alternate-background-color: {surface};
}}
/* **Borderless rows** (202626160950 §1b): the painted results list and the
   thumbnail grid sit directly on the window with no frame - the rows are the
   surface. Tables and trees keep their frame because a grid without an edge
   loses its columns. */
#resultsList, #thumbnailGrid, #pinnedList, #recentList {{
    border: none; background: transparent;
}}
/* **Hover before selection.** A dense list with no hover state gives no
   feedback that a row is a target at all, which is most of why a table feels
   inert rather than responsive.

   **The view classes are named, not only the widget ones** (review 2026-10-14,
   DS-3). `QTableWidget::item` does not reach a bare `QTableView` - the Contacts
   table, the Photos Details table, a spreadsheet preview - so those had the
   platform's own hover and selection, the same bug QListView once had above. */
QListWidget::item:hover, QListView::item:hover,
QTableWidget::item:hover, QTableView::item:hover,
QTreeWidget::item:hover, QTreeView::item:hover {{
    background: {surface_hover};
}}
QListWidget::item:selected, QListView::item:selected,
QTableWidget::item:selected, QTableView::item:selected,
QTreeWidget::item:selected, QTreeView::item:selected {{
    background: {accent_soft}; color: {text};
}}
QListWidget::item, QListView::item, QTreeWidget::item {{
    padding: 3px 4px; border-radius: {radius_control};
}}
/* The native focus rectangle is a black dotted box round the row's text only, and
   looked like a fault beside the rounded selection (Reports, the category lists).
   The selected row gets the theme's ring while the list has the keyboard; the
   transparent border keeps a row the same size with and without it, and the
   padding gives back the pixel the 2px ring takes (DS-4), so a row is the height
   it was with the old 1px one. Trees and tables lose the dotted box too: each one
   draws the same ring round its whole current row (`widgets/row_ring.py`), and the
   dotted box round one cell inside it would be a second, smaller mark. */
QListWidget, QTreeWidget, QTreeView, QTableWidget, QTableView {{ outline: 0; }}
QListWidget::item {{ border: {focus_width} solid transparent; padding: 2px 3px; }}
QListWidget::item:selected:focus {{ border: {focus_width} solid {focus_ring}; }}
/* A header that reads as a label rather than as a button: no border box, one
   hairline under it, and the small-caps weight tables use to say "this names
   the column, it is not content". */
QHeaderView {{ background: transparent; }}
QHeaderView::section {{
    background: {surface}; color: {text_faint};
    font-size: {small}; font-weight: {weight_semibold};
    border: none; border-bottom: 1px solid {border}; padding: 5px 6px;
}}
QHeaderView::section:hover {{ color: {text_dim}; background: {surface_alt}; }}
QTableWidget, QTableView {{ selection-background-color: {accent_soft}; }}
/* 2026-10-05, the UI review: a table's rows are ruled, its columns are not.
   `ResultTable` and the model lists turn Qt's grid off; this is the one
   hairline under each row that replaces it, as the lists and trees have. */
QTableView::item, QTableWidget::item {{ border-bottom: 1px solid {divider}; }}

QPushButton {{
    background: {surface_alt}; border: 1px solid {border};
    border-radius: {radius_control}; padding: 5px 11px; color: {text};
}}
/* (The filled "Open" button's rule, `primary="true"`, became the button
   system's `buttonRole="primary"` below, 2026-09-27.) */
QPushButton:hover {{ background: {surface_hover}; border-color: {border_strong}; }}
QPushButton:pressed {{ background: {surface}; }}
QPushButton:focus {{ border: {focus_width} solid {focus_ring}; padding: 4px 10px; }}
QPushButton:checked {{
    background: {accent_soft}; border-color: {accent}; color: {accent_text};
}}
QPushButton:disabled {{
    color: {text_faint}; background: {surface}; border-color: {divider};
}}

/* **The button system** (`widgets/buttons.py`, owner 2026-09-27: "all buttons
   should be consistent throughout the app"). Every action button carries a
   `buttonRole` of primary, secondary or danger, and these rules give all of
   them one height and one padding. The height is a floor on the space inside
   the padding, big enough for the 16px icon every one of them carries, so a
   button with a taller font still grows with it.
   Written after the plain QPushButton rules on purpose: a rule of equal weight
   that comes later wins, which is also why the primary and danger kinds say
   what they look like when disabled - otherwise a greyed-out primary would
   still look filled and pressable. */
QPushButton[buttonRole="primary"], QPushButton[buttonRole="secondary"],
QPushButton[buttonRole="danger"] {{
    padding: {button_pad_y} {button_pad_right} {button_pad_y} {button_pad_left};
    min-height: {button_min_h}; border-radius: {radius_control};
}}
QPushButton[buttonRole="primary"]:focus, QPushButton[buttonRole="secondary"]:focus,
QPushButton[buttonRole="danger"]:focus {{
    padding: {button_pad_y_focus} {button_pad_right_focus} {button_pad_y_focus} {button_pad_left_focus};
}}
/* 2026-10-02: a system button with its icon and no words, for a line of a list
   (`buttons.icon_button`). The icon's picture carries 3px of empty space on its
   right for the words that are not there, so the padding is uneven by that much
   to put the drawn part in the middle: 8px either side of it. */
QPushButton[iconOnly="true"] {{ padding-left: 8px; padding-right: 5px; }}
QPushButton[iconOnly="true"]:focus {{ padding-left: 7px; padding-right: 4px; }}
/* The cell `buttons.put_on_row` sets on a row: the row shows through it. */
QWidget#rowCell {{ background: transparent; }}
QPushButton[buttonRole="primary"] {{
    background: {accent}; border: 1px solid {accent}; color: {accent_on};
    font-weight: {weight_semibold};
}}
QPushButton[buttonRole="primary"]:hover {{ background: {focus_ring}; border-color: {focus_ring}; }}
/* DS-12: a press darkens the fill, so the click is seen; it used to be the rest colour. */
QPushButton[buttonRole="primary"]:pressed {{
    background: {accent_pressed}; border-color: {accent_pressed};
}}
QPushButton[buttonRole="primary"]:focus {{ border-color: {text}; }}
QPushButton[buttonRole="danger"] {{ color: {danger}; }}
QPushButton[buttonRole="danger"]:hover {{ border-color: {danger}; }}
/* DS-12: the danger button had no pressed or focus state of its own - its hover
   border hid the ring. The press drops to the surface, as a plain button's does,
   keeping the danger edge; focus is the one ring, written after the hover. */
QPushButton[buttonRole="danger"]:pressed {{ background: {surface}; border-color: {danger}; }}
QPushButton[buttonRole="danger"]:focus {{ border-color: {focus_ring}; }}
QPushButton[buttonRole="primary"]:disabled, QPushButton[buttonRole="danger"]:disabled {{
    color: {text_faint}; background: {surface}; border-color: {divider};
    font-weight: {weight_regular};
}}
/* **Focus that is seen only when the keyboard put it there** (DS-4). Qt's sheets
   have no `:focus-visible`, so `widgets/focus_visible.py` sets `pointerFocus` on a
   button or a tab bar that took focus from a click, and these rules put the ring
   back in the resting edge colour. The width and padding stay, so nothing moves;
   only the colour of a ring nobody asked for goes. */
QPushButton[pointerFocus="true"]:focus {{ border-color: {border}; }}
QPushButton[buttonRole="primary"][pointerFocus="true"]:focus {{ border-color: {accent}; }}
QPushButton[buttonRole="danger"][pointerFocus="true"]:focus {{ border-color: {border}; }}
QPushButton:checked[pointerFocus="true"]:focus {{ border-color: {accent}; }}

/* **The scrollbars were never styled**, so every pane carried the chunky
   native ones with their stepper arrows - the single most dated element on
   screen and the one nobody mentions because it is everywhere. Thin, no
   steppers, and the handle only gains contrast under the pointer. */
QScrollBar:vertical {{
    background: transparent; width: 10px; margin: 0;
}}
QScrollBar:horizontal {{
    background: transparent; height: 10px; margin: 0;
}}
/* **As close to an overlay scrollbar as a stylesheet gets** (202626160950
   §1b): the bar keeps a 10px lane so nothing under it reflows, but the handle
   paints 4px wide inside it and fills the lane only under the pointer. It is
   not a true overlay - Qt Widgets would need a custom widget for that - and
   the order says so rather than claiming otherwise. */
QScrollBar::handle:vertical {{
    background: {scroll}; border-radius: 2px; min-height: 28px;
    margin: 2px 3px 2px 3px;
}}
QScrollBar::handle:horizontal {{
    background: {scroll}; border-radius: 2px; min-width: 28px;
    margin: 3px 2px 3px 2px;
}}
QScrollBar::handle:vertical:hover {{ margin: 2px 1px 2px 1px; border-radius: 4px; }}
QScrollBar::handle:horizontal:hover {{ margin: 1px 2px 1px 2px; border-radius: 4px; }}
QScrollBar::handle:hover {{ background: {scroll_hover}; }}
QScrollBar::add-line, QScrollBar::sub-line {{
    height: 0; width: 0; border: none; background: none;
}}
QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}

/* Menus and tooltips were unstyled too, so both arrived in the platform's own
   colours - a light context menu over a dark window, which reads as a bug. */
QMenu {{
    background: {surface}; border: 1px solid {border_strong};
    border-radius: {radius_menu}; padding: 4px;
}}
QMenu::item {{ padding: 5px 22px 5px 12px; border-radius: {radius_small}; }}
QMenu::item:selected {{ background: {accent_soft}; color: {text}; }}
QMenu::item:disabled {{ color: {text_faint}; }}
QMenu::separator {{ height: 1px; background: {divider}; margin: 4px 8px; }}

/* **One tooltip look** (`TOOLTIP` below): the only QToolTip rule in the app, so
   every tooltip - a button's, a list line's, one shown by `QToolTip.showText` -
   is drawn alike in both themes. */
QToolTip {{
    background: {tooltip_bg}; color: {tooltip_text};
    border: 1px solid {tooltip_border}; border-radius: {tooltip_radius};
    padding: {tooltip_pad_y} {tooltip_pad_x}; font-size: {small};
}}

QToolButton {{
    background: transparent; border: 1px solid transparent;
    border-radius: {radius_control}; padding: 4px 8px; color: {text_dim};
}}
QToolButton:hover {{ background: {surface_hover}; color: {text}; }}
QToolButton:pressed, QToolButton:checked {{
    background: {accent_soft}; color: {accent_text};
}}
QToolButton:focus {{ border: {focus_width} solid {focus_ring}; padding: 3px 7px; }}
QToolButton[pointerFocus="true"]:focus {{ border-color: transparent; }}
/* The "Default" marker on an email or phone row: an icon alone (the value needs the room), filled solid when
   this is the default, so it reads at a glance; its words are the tooltip and the accessible name. */
QToolButton[defaultMarker="true"] {{ border: 1px solid {border}; padding: 3px; }}
QToolButton[defaultMarker="true"]:checked {{ background: {accent}; color: {accent_on}; border-color: {accent}; font-weight: {weight_semibold}; }}
QToolButton[defaultMarker="true"]:focus {{ border: {focus_width} solid {focus_ring}; padding: 2px; }}
QToolButton[defaultMarker="true"][pointerFocus="true"]:focus {{ border-color: {border}; }}
QToolButton[defaultMarker="true"][pointerFocus="true"]:checked:focus {{ border-color: {accent}; }}
/* Icon-only toggles on the Search toolbar (202626160950 §3e): a 28px square
   that fills when on. The label lives in the tooltip and accessible name. */
QToolButton[iconToggle="true"] {{ padding: 5px; min-width: 18px; min-height: 18px; }}
QToolButton[iconToggle="true"]:focus {{ padding: 4px; }}
/* The back-to-default button inside every number field, where the arrows
   were (widgets/number_field.py, owner 2026-09-29). Sized by the field, so no
   padding of its own. */
QToolButton#numberReset {{ padding: 0px; border: none; }}

/* **The segmented control** (§3c): one flat strip, the chosen segment lifted
   to the surface colour. A QButtonGroup of checkable QToolButtons, so keyboard
   and screen readers get the radio semantics without a custom class. */
#segmented {{ background: {surface_alt}; border-radius: {radius_control}; }}
#segmented QToolButton {{
    border: none; border-radius: {radius_menu}; padding: 4px 11px; margin: 2px 1px;
    color: {text_dim}; font-size: {small};
}}
/* DS-12: a segment under the pointer lifts a little, so it reads as a target. */
#segmented QToolButton:hover:!checked {{ background: {surface_hover}; color: {text}; }}
#segmented QToolButton:checked {{
    background: {surface}; color: {text}; font-weight: {weight_semibold};
}}
#segmented QToolButton:focus {{ border: {focus_width} solid {focus_ring}; padding: 2px 9px; }}
#segmented QToolButton[pointerFocus="true"]:focus {{ border-color: transparent; }}

/* **Chips** (§3d): each typed operator drawn as a removable pill. The remove
   button is part of the chip, not a separate control, so one tab stop per
   filter. */
#chip {{
    background: {chip_bg}; color: {chip_text};
    border: none; border-radius: {radius_pill};
    padding: 3px 4px 3px 10px; font-size: {small};
}}
#chip:hover {{ background: {accent_soft}; }}
#chip:focus {{ border: {focus_width} solid {focus_ring}; padding: 1px 2px 1px 8px; }}
#chipRemove {{
    background: transparent; border: none; border-radius: {radius_pill};
    color: {chip_text}; padding: 0 5px; font-weight: {weight_semibold};
}}
#chipRemove:hover {{ background: {accent}; color: {accent_on}; }}

/* **The rail** (§2): navy down the left, one entry per page. Selection is a
   filled pill AND a heavier label, so it survives greyscale. */
#rail {{ background: {rail}; border: none; }}
#rail QToolButton {{
    color: {rail_text}; background: transparent; border: {focus_width} solid transparent;
    border-radius: {radius_control}; padding: 6px 0 4px 0; font-size: {small};
}}
#rail QToolButton:hover {{ background: {rail_hover}; color: {rail_on_text}; }}
/* DS-12: the press fills the pill before the page has even changed. */
#rail QToolButton:pressed {{ background: {rail_on_bg}; color: {rail_on_text}; }}
#rail QToolButton:checked {{
    background: {rail_on_bg}; color: {rail_on_text}; font-weight: {weight_semibold};
}}
/* DS-4: the rail takes the one ring too; it was the label ink, which on the
   rail's grey said "focus" no louder than an unchosen word. */
#rail QToolButton:focus {{ border-color: {focus_ring}; }}
#rail QToolButton[pointerFocus="true"]:focus {{ border-color: transparent; }}
/* **The indexing pill looks like the rail buttons around it** (owner,
   2026-09-27: "the indexing pill looks big and out of place"). It was a filled
   card with a bold headline; now it has no fill until the pointer is on it or
   its page is open, and its word is the same size, weight and colour as a
   button's label - chosen, it turns heavier, as a button's does. */
#railPill {{
    background: transparent; color: {rail_text}; border: {focus_width} solid transparent;
    border-radius: {radius_control}; padding: 5px 0; font-size: {small};
}}
#railPill:hover {{ background: {rail_hover}; }}
#railPill[selected="true"] {{ background: {rail_on_bg}; }}
#railPill:focus {{ border-color: {focus_ring}; }}
#railPillHeadline {{ color: {rail_text}; font-size: {small}; }}
#railPillHeadline[chosen="true"] {{ color: {rail_on_text}; font-weight: {weight_semibold}; }}
#railPillDetail {{ color: {rail_text}; font-size: {small}; }}
#railPill QProgressBar {{
    background: {rail_hover}; border: none; border-radius: 1px;
    max-height: 2px; min-height: 2px;
}}
#railPill QProgressBar::chunk {{
    background: {accent}; border-radius: 1px; width: 6px; margin: 0;
}}

/* **The empty Search page** (§3a): the headline is the one use of the
   display size; everything under it is quiet. */
#emptyHeadline {{ font-size: {display}; font-weight: {weight_semibold}; color: {text}; }}
#emptyGreeting {{ color: {text_dim}; font-size: {body}; }}
#suggestion {{
    background: {surface}; color: {text_dim}; border: 1px solid {border};
    border-radius: {radius_pill}; padding: 5px 12px; font-size: {small};
}}
#suggestion:hover {{ color: {text}; border-color: {border_strong}; }}
#suggestion:focus {{ border: {focus_width} solid {focus_ring}; padding: 4px 11px; }}
#recentHeading {{
    color: {text_faint}; font-size: {small}; font-weight: {weight_semibold};
    letter-spacing: 1px;
}}

/* **The inspector** (§5): the preview pane's facts header. Labels faint,
   values plain; a hairline under the block. */
#inspectorFacts {{ border-bottom: 1px solid {divider}; }}
#factLabel {{ color: {text_faint}; font-size: {small}; }}
#factValue {{ color: {text}; font-size: {small}; }}

/* **The mail header card** (order 0y section 4a): a message's subject as a
   heading, its sender large, each attachment a chip; a hairline under the
   block, as the facts header has. */
/* (`#mailCard` was a hairline under the block; it is a `Card` now, DS-7.) */
#mailSubject {{ color: {text}; font-size: {large}; font-weight: {weight_semibold}; }}
#mailSender {{ color: {text}; font-size: {large}; }}
#mailConversationHeading {{ color: {text_dim}; font-size: {small}; font-weight: {weight_semibold}; }}
#mailConversation {{ font-size: {small}; }}
#mailChip {{
    background: {chip_bg}; color: {chip_text};
    border-radius: {radius_pill}; padding: 4px 10px; font-size: {small};
}}

/* **Toasts** (§6): inverted ground, one line, bottom-centre. The dot carries
   the level alongside the text, never instead of it. */
#toast {{
    background: {toast_bg}; color: {toast_text};
    border: none; border-radius: {radius_control}; padding: 8px 14px;
    font-size: {small};
}}
/* The label is a child of the toast, so it needs the toast's text colour said
   outright: the `QWidget` rule at the top gives it the page's, which on an
   inverted ground is dark on dark in one theme and light on light in the other. */
#toastText {{ color: {toast_text}; background: transparent; font-size: {small}; }}
#toastDot {{ border-radius: 4px; min-width: 8px; max-width: 8px; min-height: 8px; max-height: 8px; }}
/* Info uses the text colour, not the accent: the accent is navy in the light
   theme and the toast is navy, so the dot vanished. */
#toastDot[level="info"] {{ background: {toast_text}; }}
#toastDot[level="warning"] {{ background: {warning}; }}
#toastDot[level="danger"] {{ background: {danger}; }}

/* The menu bar (§7a): flat, in the window colour, so on Windows it reads as
   part of the title area rather than as a grey strip from 2009. On macOS Qt
   moves it to the system bar and this rule never paints. */
QMenuBar {{ background: {window}; color: {text_dim}; border: none; padding: 2px 6px; }}
QMenuBar::item {{ padding: 4px 8px; border-radius: {radius_menu}; }}
QMenuBar::item:selected {{ background: {surface_hover}; color: {text}; }}

/* **Colour only: a geometry property here stops the height following the font.**

   This said `spacing: 7px; color: {text};`, and "some of the check boxes are
   cut" was reported against it. What is measured, and what is only suspected,
   are worth separating.

   Measured: with `spacing` present a QCheckBox's size hint is a flat **16
   pixels** high whatever font it is given, because a geometry property moves
   the widget onto QStyleSheetStyle's own sizing, which derives the height from
   the check indicator and never looks at the text. Without it the hint is 21
   and tracks the font. On this machine the label needs 15, so the old rule left
   exactly one pixel of slack - and `color` on its own was checked the same way
   and leaves the size hint identical to the unstyled one, so the colour is free
   and only the geometry costs anything.

   Not measured, and not claimed: that this is what the owner saw. Reproducing
   it needs Windows - Segoe UI's metrics at the same 13px are taller than the
   fallback here, and a scaled display is taller again, which would put that one
   pixel of slack under water and would explain why only *some* boxes looked
   wrong. It could not be confirmed on Linux, where the page renders correctly
   either way.

   The rule goes regardless. It buys nothing that colour does not, and a height
   that ignores its own font is wrong whether or not it is today's bug.
   `test_theme.test_a_checkbox_is_tall_enough_for_its_own_label` asserts that
   rule rather than the number, so the next declaration added here cannot
   quietly pin the height again. */
QCheckBox, QRadioButton {{ color: {text}; }}
QCheckBox:disabled, QRadioButton:disabled {{ color: {text_faint}; }}
/* **A tick box is a box, ticked or not** (2026-10-05, the UI review). The
   platform style drew an empty one as a box and a ticked one as a bare tick
   with no box round it, so a column of ticked settings read as a list of
   facts rather than as switches. One shape now: the box, filled with the
   accent when on. The same in a list or a tree that carries ticks.
   Only the indicator is styled - see the note above about why the check box
   itself takes no geometry - and the height test still holds. */
QCheckBox::indicator, QGroupBox::indicator, QListView::indicator, QTreeView::indicator,
QTableView::indicator {{
    /* 16 and its border is 18, the platform's own size: a narrower box makes
       the whole check box narrower, and `test_settings_layout` holds the room. */
    width: 16px; height: 16px; border: 1px solid {border_strong};
    border-radius: {radius_small}; background: {surface};
}}
QCheckBox::indicator:hover, QGroupBox::indicator:hover, QListView::indicator:hover,
QTreeView::indicator:hover, QTableView::indicator:hover {{ border-color: {focus_ring}; }}
QCheckBox::indicator:checked, QGroupBox::indicator:checked, QListView::indicator:checked,
QTreeView::indicator:checked, QTableView::indicator:checked {{
    background: {accent}; border-color: {accent}; image: url({tick});
}}
QCheckBox::indicator:indeterminate, QListView::indicator:indeterminate,
QTreeView::indicator:indeterminate {{
    background: {accent_soft}; border-color: {accent};
}}
QCheckBox::indicator:disabled, QGroupBox::indicator:disabled, QListView::indicator:disabled,
QTreeView::indicator:disabled, QTableView::indicator:disabled {{
    border-color: {border}; background: {surface_alt};
}}
QCheckBox::indicator:checked:disabled, QGroupBox::indicator:checked:disabled,
QListView::indicator:checked:disabled, QTreeView::indicator:checked:disabled,
QTableView::indicator:checked:disabled {{
    background: {border_strong}; border-color: {border_strong};
}}

/* **A chosen radio button is seen to be chosen** (2026-10-11, the owner, on Add account:
   the picked kind of account showed no mark at all). The platform style draws the dot in a
   colour the dark theme's surface swallows, so the picked row read as a row of plain text.
   Same family as the tick box above: a round box, and a dot in the accent colour inside it
   when on. Only the indicator is styled, so the height test above still holds. */
QRadioButton::indicator {{
    width: 16px; height: 16px; border: 1px solid {border_strong};
    border-radius: 9px; background: {surface};
}}
QRadioButton::indicator:hover {{ border-color: {focus_ring}; }}
QRadioButton::indicator:checked {{
    border: 1px solid {accent};
    background: qradialgradient(cx:0.5, cy:0.5, radius:0.5, fx:0.5, fy:0.5,
        stop:0 {accent}, stop:0.45 {accent}, stop:0.55 {surface}, stop:1 {surface});
}}
QRadioButton::indicator:disabled {{ border-color: {border}; background: {surface_alt}; }}

/* One button order in every dialog (`widgets/dialog_frame.py`, UI phase B): the other
   buttons, then Cancel, then the primary on the right - Qt's GnomeLayout, 3. */
QDialogButtonBox, QMessageBox {{ button-layout: 3; }}

/* An empty list or page (`widgets/page_states.py`): one quiet sentence under its icon. */
#emptyStateText {{ color: {text_dim}; }}

QSplitter::handle {{ background: {divider}; }}
QSplitter::handle:horizontal {{ width: 1px; }}
QSplitter::handle:vertical {{ height: 1px; }}
QSplitter::handle:hover {{ background: {accent}; }}

QProgressBar {{
    background: {surface_alt}; border: 1px solid {border};
    border-radius: {radius_input}; text-align: center; color: {text};
}}
/* **A styled chunk with no width renders busy mode as a dead full bar.**
   `setRange(0, 0)` is Qt's indeterminate mode, and it is what an index run
   shows for most of its length - the size of the job is genuinely unknown
   until the walk finishes. Under QStyleSheetStyle a chunk with no `width`
   commonly paints across the whole groove and does not animate, so "we do not
   know yet" looked exactly like "finished, and stuck". Giving the chunk a
   width and a margin restores the moving block, which is the only thing on
   screen saying the run is alive. */
QProgressBar::chunk {{
    background: {accent_bar}; border-radius: {radius_small};
    width: 18px; margin: 1px;
}}

/* **A group is a card** (202626160950 §1b, §8a). The title sits inside the
   card's top edge rather than breaking its border, which is what turns a
   "section" into a "card" without moving a single control - the whole of
   the Settings and Indexing restyle is this rule and the tokens. */
QGroupBox {{
    border: 1px solid {border}; border-radius: {radius_box};
    margin-top: 6px; padding-top: 22px; background: {surface};
}}
/* **One card** (review 2026-10-14, DS-7). The answer above the results, a
   contact card, the mail header and This machine were four frames drawn four
   ways - one with no rule, one a hairline, one an inline sheet with its own 8px,
   one a group box. `widgets/card.py` sets `card="true"` on each, and this is the
   look they share: the surface, the hairline edge, the box radius. The SPACE_M
   inset is the card's layout margin, set in `Card`, so the sheet and the code
   cannot both add one. Plain containers inside take the card's ground rather than
   painting the window colour over it (`.QWidget` matches that class only, so a
   button or a list inside keeps its own rules). */
*[card="true"] {{
    background: {surface}; border: 1px solid {border}; border-radius: {radius_box};
}}
*[card="true"] .QWidget {{ background: transparent; }}
#cardTitle {{ color: {text_dim}; font-size: {small}; font-weight: {weight_semibold}; }}
QGroupBox::title {{
    subcontrol-origin: margin; subcontrol-position: top left;
    left: 12px; top: 12px; padding: 0 2px;
    color: {text_dim}; font-size: {small}; font-weight: {weight_semibold};
    background: {surface};
}}

/* Tabs drawn as tabs.

   The first version was an underline: transparent tabs with a coloured bar
   under the selected one. It is a clean look and it was the wrong one here,
   because these are not sections of one page - Search, Files, Mail and Code are
   four different tools that happen to share a window, and an underline reads as
   emphasis rather than as separation. A tab with an edge says "this is a
   surface, and behind it are others".

   The pane's `top: -1px` is what joins the two: it pulls the page up under the
   tab bar so the selected tab's bottom edge and the page's top edge are the
   same line. The selected tab then paints that line in the page colour and
   appears to open into it, which is the whole trick. Without the negative
   offset the tab floats a pixel above its own page and every tab looks
   unselected.

   **Every brace in this template is doubled**, comments included - the sheet
   goes through `str.format` to substitute the palette, and a single brace in
   prose is a KeyError at startup rather than a styling problem. Which is what
   happened while this block was being written.

   **The accent is on top, not underneath.** Shape and colour both change when a
   tab is selected, and the accent bar survives at the top edge - so the state
   is not carried by hue alone. Same reasoning as `#statWarn` further down. */
QTabWidget::pane {{
    border: 1px solid {border};
    border-top-left-radius: 0; border-top-right-radius: 0;
    border-bottom-left-radius: {radius_menu}; border-bottom-right-radius: {radius_menu};
    top: -1px;
}}
QTabBar {{ background: transparent; }}
QTabBar::tab {{
    background: {surface_alt}; color: {text_dim};
    border: 1px solid {border};
    border-top: 2px solid transparent;
    border-top-left-radius: {radius_input}; border-top-right-radius: {radius_input};
    /* Tighter than it was, and the label carries the weight instead. Four
       tools in a row of chunky tabs reads as a website's navigation; four
       compact ones read as panes of one application. */
    padding: 5px 14px; margin-right: 2px; margin-top: 3px;
    font-size: {small}; font-weight: {weight_semibold};
}}
QTabBar::tab:hover:!selected {{ color: {text}; background: {surface}; }}
QTabBar::tab:selected {{
    background: {window}; color: {text};
    border-top-color: {accent};
    /* Painted in the page colour, which is what erases the line between the
       tab and the page below it. */
    border-bottom-color: {window};
    margin-top: 0px;
}}
QTabBar::tab:disabled {{ color: {text_faint}; }}
/* Keyboard focus must be visible on its own. Ctrl+Tab moves between these and
   the selection colour alone is not enough to say where the focus went. */
QTabBar::tab:focus {{
    border: {focus_width} solid {focus_ring}; padding: 5px 13px 4px 13px;
}}
/* DS-4: the ring is `focus_ring` at `focus_width`, as everywhere else (it was the
   accent at 1px, the same colour as the selected tab's own top edge). A tab
   clicked rather than reached by Ctrl+Tab keeps its resting edges. */
QTabBar[pointerFocus="true"]::tab:focus {{
    border-color: {border}; border-top-color: {accent}; border-bottom-color: {window};
}}

QComboBox, QSpinBox, QTimeEdit {{
    background: {surface}; border: 1px solid {border};
    border-radius: {radius_control}; padding: 4px 8px; color: {text};
}}
QComboBox:hover, QSpinBox:hover, QTimeEdit:hover {{ border-color: {border_strong}; }}
QComboBox:focus, QSpinBox:focus, QTimeEdit:focus {{
    border: {focus_width} solid {focus_ring}; padding: 3px 7px;
}}
QComboBox:disabled, QSpinBox:disabled, QTimeEdit:disabled {{
    color: {text_faint}; background: {surface_alt};
}}
/* The arrow. Taking the native drop-down's border away took its arrow with it, so every combo box in the
   app looked like a plain text box (the owner, 2026-10-12: "there is no drop down"). Drawn here, once. */
QComboBox::drop-down {{ border: none; width: 24px; subcontrol-origin: padding; subcontrol-position: center right; }}
QComboBox::down-arrow {{ image: url({chevron}); width: 12px; height: 12px; }}
QComboBox QAbstractItemView {{
    background: {surface}; border: 1px solid {border_strong};
    border-radius: {radius_input}; padding: 3px;
    selection-background-color: {accent_soft}; selection-color: {text};
}}

#resultPath {{ font-weight: {weight_semibold}; color: {accent}; }}
/* The name is the headline now - a browser result, not a printed report. It
   reads as primary text rather than as a link, because it is the thing being
   named and not the thing being navigated to. */
#resultName {{ font-weight: {weight_semibold}; color: {text}; font-size: {large}; }}
/* A short text tag rather than an icon font: text survives dark mode, high-DPI
   and a missing font file, none of which is worth paying for yet. */
/* A chip rather than an outline: a filled shape at 12px reads as a label at a
   glance, where a 10px outlined one reads as a smudge until you look at it. */
#resultKind {{
    color: {text_dim}; font-size: {small}; font-weight: {weight_semibold};
    background: {surface_alt}; border: none; border-radius: {radius_small};
    padding: 1px 6px; margin-right: 6px;
}}
#resultMeta {{ color: {text_faint}; font-size: {small}; }}
#resultMissing {{ color: {warning}; font-size: {small}; }}
#resultSnippet {{ color: {text}; }}
/* The snippet is painted by `result_delegate`, not laid out by Qt, so no
   stylesheet rule can reach the matched words - `#resultSnippet b` never
   applied to a single one. Matches were signalled by weight alone, which is
   the one cue somebody who cannot distinguish them has no substitute for.
   The delegate reads `highlight` from `theme_colours()` and draws it. */
#resultSnippet b {{ color: {highlight}; font-weight: {weight_bold}; }}
#searchStatus, #resultsSummary, #indexDetail {{ color: {text_faint}; font-size: {small}; }}
#indexHeadline, #graphHeadline {{ font-size: {large}; font-weight: {weight_semibold}; }}
/* The "Advanced" heading on Settings (`widgets/advanced_fold.py`): a quiet
   line of text with a chevron, not a button competing with the settings. */
#advancedToggle {{
    border: 1px solid transparent; background: transparent;
    color: {text_dim}; font-weight: {weight_semibold}; padding: 6px 8px;
}}
#advancedToggle:hover {{ background: {surface_hover}; color: {text}; }}
#advancedToggle:checked {{ background: transparent; color: {text}; }}
#advancedToggle:focus {{ border: {focus_width} solid {focus_ring}; padding: 5px 7px; }}
/* 2026-10-05, the UI review: the People window's title had a name and no rule. */
#photoTaggerTitle {{ font-size: {large}; font-weight: {weight_semibold}; }}
#indexTotals {{ color: {text_dim}; font-size: {small}; }}
/* The Indexing cockpit (2026-10-14, `widgets/cockpit_parts.py`,
   `widgets/indexing_workers.py`). Every box here is coloured by a property its
   widget sets - `state`, `step`, `on` - so the words decide, and the colour
   only repeats them. Sizes come from the font, never from what a box holds. */
#cockpitPill {{
    background: {surface_alt}; border: 1px solid {border};
    border-radius: {radius_control};
}}
#cockpitPill[state="running"] {{ background: {accent_soft}; border-color: {accent}; }}
#cockpitPill[state="paused"], #cockpitPill[state="stopping"] {{ border-color: {warning}; }}
#cockpitPill[state="failed"] {{ border-color: {danger}; }}
#cockpitPillWord {{ font-weight: {weight_semibold}; color: {text}; }}
#cockpitPill[state="running"] #cockpitPillWord {{ color: {accent_text}; }}
#cockpitStep {{
    background: {surface}; border: 1px solid {divider};
    border-radius: {radius_control}; min-height: 22px;
}}
#cockpitStepWord {{ color: {text_faint}; font-size: {small}; }}
#cockpitStep[step="done"] {{ border-color: {border}; }}
#cockpitStep[step="done"] #cockpitStepWord {{ color: {text_dim}; }}
#cockpitStep[step="current"] {{ background: {accent_soft}; border-color: {accent}; }}
#cockpitStep[step="current"] #cockpitStepWord {{ color: {accent_text}; font-weight: {weight_semibold}; }}
#cockpitTile, #cockpitResource {{
    background: {surface}; border: 1px solid {border};
    border-radius: {radius_control};
}}
#cockpitTileCaption, #cockpitResourceCaption {{ color: {text_faint}; font-size: {small}; }}
#cockpitTileValue {{ color: {text}; font-size: {large}; font-weight: {weight_semibold}; }}
#cockpitResourceValue {{ color: {text}; font-size: {small}; font-weight: {weight_semibold}; }}
#indexWorkers {{ background: {surface}; border: 1px solid {border}; border-radius: {radius_control}; }}
#laneTable, #laneBody {{ background: transparent; }}
#laneHeader {{ border-bottom: 1px solid {border}; }}
#laneHeader QLabel {{ color: {text_faint}; font-size: {small}; font-weight: {weight_semibold}; }}
#laneRow {{ border-bottom: 1px solid {divider}; }}
#laneRow[state="working"] {{ background: {surface_alt}; }}
#laneRow QLabel {{ color: {text_dim}; }}
#laneRow[state="working"] QLabel {{ color: {text}; }}
#laneDot {{ border-radius: 4px; background: {text_faint}; }}
#laneDot[state="none"] {{ background: transparent; }}
#laneDot[state="working"] {{ background: {accent}; }}
#laneDot[state="waiting"], #laneDot[state="paused"] {{ background: {warning}; }}
#laneDot[state="done"] {{ background: {success}; }}
#laneDevice {{ font-size: {small}; }}
#laneDevice[on="true"] {{
    color: {accent_text}; background: {accent_soft};
    border-radius: {radius_input}; padding: 0px 4px;
}}
#indexHeartbeat, #indexWriter {{ color: {text_faint}; font-size: {small}; }}
#indexHeartbeat[quiet="true"] {{ color: {warning}; }}
/* A reader row's skip button: icon only, short enough for a 24px row. */
QPushButton[iconOnly="true"][compact="true"] {{
    padding: 1px 4px 1px 6px; min-height: 16px;
}}
#skipHeading {{ font-weight: {weight_semibold}; }}
#skipFix {{ color: {text_dim}; }}
#skipExamples {{ color: {text_faint}; font-size: {small}; }}
/* The hint under a setting, and the tree's `N of M` line. One rule, because
   they are the same thing: a quiet sentence explaining the control above it. */
#settingsHint {{ color: {text_faint}; font-size: {small}; }}
/* Search all settings (UI phase B, 2026-10-13): the row it took you to, lit for a moment
   (`widgets/settings_search.py`), on the same soft accent ground a selection uses. */
*[settingsFound="true"] {{ background: {accent_soft}; border-radius: {radius_control}; }}
/* A notice is not an error. It sits on the accent's soft ground so it reads as
   information the application is volunteering, rather than as a failure. */
#noticeBar {{
    background: {accent_soft}; color: {text};
    border: 1px solid {border}; border-radius: {radius_control};
    padding: 6px 10px; font-size: {small};
}}

/* **CategoryNav** (§8b) takes the rail's selection language - a filled pill
   and a heavier label - so the two navigations read as one family. */
/* `outline: 0` drops the native black focus rectangle, which was drawn round the
   text alone with the icon outside it. The row gets the theme's own ring when
   the list has the keyboard instead, so where focus is stays visible. */
#categorySidebar {{ border: none; background: transparent; outline: 0; }}
#categorySidebar::item {{
    padding: 6px 10px; border: {focus_width} solid transparent; border-radius: {radius_control};
}}
#categorySidebar::item:selected:focus {{ border: {focus_width} solid {focus_ring}; }}
#categorySidebar::item:selected {{
    background: {accent_soft}; color: {accent_text}; font-weight: {weight_semibold};
}}

/* `index_stats` sets one of these two on every value it shows, and only
   `statValue` had a rule - so a figure the code had decided was worth warning
   about rendered identically to one that was fine. The warning was computed,
   assigned, and invisible. Weight as well as colour, because colour alone is
   not a signal everybody receives. */
#statValue {{ color: {text}; font-weight: {weight_semibold}; }}
#statWarn {{ color: {warning}; font-weight: {weight_bold}; }}
#statLabel {{ color: {text_faint}; font-size: {small}; }}

/* **Chat** (order 202626270611 section 3). Bubbles are surfaces, not badges:
   the person's own question sits on the accent's soft ground, the answer on
   the ordinary surface, and nothing in either warns about itself. */
#chatBubbleUser {{
    background: {accent_soft}; color: {text};
    border: 1px solid {border}; border-radius: {radius_box};
}}
/* The assistant's words sit on the page itself, as they do in any chat: no box round
   them (2026-09-20). Its quiet row of actions sits underneath. */
#chatBubbleAnswer {{
    background: transparent; color: {text};
    border: none;
}}
/* Order 1o (2026-10-11), the owner: Chat "like claude". The question box is one
   rounded box - the Search box's own corners - with its own controls along the bottom; the text inside it has no
   frame of its own; Send looks like every primary button. */
#chatComposer {{
    background: {surface}; border: 1px solid {border}; border-radius: {radius_input};
}}
#chatComposer QPlainTextEdit#chatMessage {{
    background: transparent; border: none; padding: 4px 2px;
}}
#chatSend, #chatStop {{ border-radius: {radius_pill}; padding: 4px 14px; }}
#chatSend {{ background: {accent_soft}; color: {accent_text}; border: 1px solid {accent}; }}
#chatSend:disabled {{ background: {surface}; color: {text_faint}; border-color: {divider}; }}
#chatAction {{
    background: transparent; color: {text_faint}; border: none;
    padding: 2px 8px; border-radius: {radius_control}; font-size: {small};
}}
#chatAction:hover {{ background: {surface_alt}; color: {text}; }}
#chatWebPrompt {{
    background: {accent_soft}; color: {text};
    border: 1px solid {border}; border-radius: {radius_control};
}}
#chatWebChip {{
    border: 1px solid {border}; border-radius: {radius_pill};
    padding: 2px 10px; color: {text_faint}; background: transparent;
}}
#chatWebChip:checked {{ background: {accent_soft}; color: {text}; border-color: {text_faint}; }}
#chatNarration, #chatFooter, #chatMeta, #chatWorkDetail {{ color: {text_faint}; font-size: {small}; }}
/* UI phase B (2026-10-13): the folded "Searched your files" line under an answer, and
   the empty conversation's starter questions as quiet cards. */
#chatWork {{
    background: transparent; color: {text_faint}; border: none; text-align: left;
    padding: 2px 6px; border-radius: {radius_control}; font-size: {small};
}}
#chatWork:hover {{ background: {surface_alt}; color: {text}; }}
#chatStarter {{
    background: {surface}; color: {text}; border: 1px solid {border};
    border-radius: {radius_input}; padding: 10px 12px; text-align: left;
}}
#chatStarter:hover {{ background: {surface_alt}; border-color: {border_strong}; }}
#chatEmpty, #chatShelfEmpty, #chatSourcesEmpty {{ color: {text_faint}; }}
#chatSourcesHeading {{ font-weight: {weight_semibold}; }}
#chatNotice {{
    background: {accent_soft}; color: {text};
    border: 1px solid {border}; border-radius: {radius_control};
    padding: 6px 10px;
}}
#chatPassage {{
    background: {surface_alt}; color: {text};
    border: 1px solid {border}; border-radius: {radius_control};
    padding: 6px 10px;
}}
#chatChip {{
    background: {chip_bg}; color: {chip_text};
    border-radius: {radius_pill};
}}
#chatChip QToolButton {{ color: {chip_text}; }}
"""


def detect_scheme(app: Optional[object] = None) -> str:
    """The operating system's preference, or dark if it cannot be read.

    `QStyleHints.colorScheme()` arrived in Qt 6.5. Older builds, and any future
    change to the enum, fall through to a working default rather than raising -
    a theme is not worth failing to start over.
    """
    try:
        from PySide6.QtCore import Qt  # noqa: PLC0415
        from PySide6.QtGui import QGuiApplication  # noqa: PLC0415

        instance = app or QGuiApplication.instance()
        if instance is None:
            return Theme.DARK
        scheme = instance.styleHints().colorScheme()
        if scheme == Qt.ColorScheme.Light:
            return Theme.LIGHT
        if scheme == Qt.ColorScheme.Dark:
            return Theme.DARK
    except Exception:                       # noqa: BLE001 - see the docstring
        pass
    return Theme.DARK


def palette_for(preference: str, *, detected: Optional[str] = None) -> dict[str, str]:
    """Resolve a preference ("system" / "light" / "dark") to actual colours."""
    if preference in PALETTES:
        return PALETTES[preference]
    return PALETTES.get(detected or Theme.DARK, PALETTES[Theme.DARK])


#: The palette the sheet was last built from.
#:
#: **Anything that paints itself must read this.** A `QStyledItemDelegate` draws
#: with a `QPainter` and never sees the stylesheet, so it has no way to know what
#: the rest of the window looks like. The obvious substitute - the widget's
#: `QPalette` - is the operating system's, because nothing here sets one; on a
#: light-mode machine with the theme forced to dark that painted near-black text
#: onto a near-black background, and the results list alone was unreadable while
#: every styled widget looked right.
_current: dict[str, str] = dict(PALETTES[Theme.DARK])


def theme_colours() -> dict[str, str]:
    """The tokens the current sheet was built from. Never empty."""
    return dict(_current)


#: The type scale, as multiples of the system font rather than as pixels.
#:
#: **§6b: text has to follow "Make text bigger".** The seventeen rules in the
#: template were pixel sizes, which Qt scales for DPI and does *not* scale for
#: the accessibility setting - so somebody who had turned their text up got a
#: window that ignored them. That matters for every older relative this
#: product now targets, and it was the one accessibility item the 25 August
#: review left partial.
#:
#: **The multipliers are derived, not chosen.** At 96 DPI one point is 4/3 of
#: a pixel and the Windows default font is 9pt, which is 12px - so the body text
#: size a person chooses, in pixels, is a multiple of the system font: 12px is
#: 1.0 times it. On a machine with larger text everything grows with it.
#:
#: **Body is the one size that is chosen** (2026-10-10, owner: body text 12px,
#: configurable, no restart). The other steps are fixed multiples of it, so
#: changing it moves the whole scale together: at the default of 12px that is
#: small 11.1px, body 12px, large 13.8px (the search box) and display 24px.
#: It used to be 12/13/15/26 with body at 13.
SCALE: dict = {"small": 12.0 / 13.0, "body": 1.0, "large": 15.0 / 13.0,
               # One more step (202626160950 §1e), for the single headline
               # on the empty Search page and nothing else. It follows the
               # text size and "Make text bigger" like the rest.
               "display": 26.0 / 13.0,
               # **A page's title** (review 2026-10-14, DS-8): a quarter larger
               # than body, which `page_frame.TITLE_SCALE` already was - now a
               # step of the scale, so the painters and the sheet can name it
               # (`paint_kit.scaled_font(base, "title")`, `{title}` in a sheet)
               # instead of each multiplying by a number of its own.
               "title": 1.25}

#: The body text size in pixels, and the range a person may choose. 12 is the
#: default; below 10 the small step is unreadable, above 20 the rows no longer
#: fit the panes they were laid out for.
DEFAULT_TEXT_PX = 12
TEXT_PX_RANGE = (10, 20)
_text_px = DEFAULT_TEXT_PX


def text_size() -> int:
    """The body text size in pixels the next stylesheet will use."""
    return _text_px


def set_text_size(px: object) -> int:
    """Choose the body text size (pixels). Clamped to `TEXT_PX_RANGE`; anything that is
    not a number is the default. Returns the size now in force. **Does not restyle** -
    the caller builds a new stylesheet and sets it, which is what makes the change live."""
    global _text_px
    try:
        value = int(px)
    except (TypeError, ValueError):
        value = DEFAULT_TEXT_PX
    _text_px = max(TEXT_PX_RANGE[0], min(TEXT_PX_RANGE[1], value))
    return _text_px


#: **Corner radii, as a scale rather than a number per rule.** The redesign
#: (202626160950 §1a) uses four: inputs keep the 5px they had, controls and
#: rows take 8, the search box and cards take 10, chips are pills. Named so
#: the sheet says which it means; kept out of `PALETTES` because those are
#: colours and a test says so.
RADIUS: dict[str, str] = {
    # **Two more steps, and one below** (review 2026-10-14, DS-10): menus,
    # the menu bar's items, a segment and the tab pane's foot took a literal
    # 6px; the quick search card a literal 14px, in two files; menu lines,
    # tick boxes and the progress chunk a literal 4px. Painters read these too
    # (`radius_px`), so a painted row and a styled one share one corner. Radii
    # still written as numbers in the sheet are half of a size fixed beside
    # them - a 4px scroll handle, an 8px dot, a 2px progress line - not steps.
    "radius_small": "4px",
    "radius_input": "5px",
    "radius_menu": "6px",
    "radius_control": "8px",
    "radius_box": "10px",
    "radius_window": "14px",
    # **Not 999px: Qt draws no rounding at all when the radius is more than
    # half the widget's height** - it does not clamp the way a browser does.
    # 999px therefore gave every "pill" square corners: the suggested
    # searches, the filter chips, the chat chips (seen in the 2026-09-27
    # review, order 0x section 9, and checked on plain buttons: 13px rounds a
    # 26px button, 14px leaves it square). The smallest pill measured is 22px
    # tall, so 11px is the most that rounds every one of them; taller ones get
    # softly rounded ends rather than full semicircles, which is still a pill
    # to the eye. Qt stylesheets cannot say "half the height".
    #
    # **This is the radius at the size it was measured, not the one the sheet
    # uses** (2026-10-10). 11px was measured when body text was 13px and the
    # chip's small text 12px. Body text became 12px by default and a person may
    # choose 10 to 20 (Settings > Appearance > Text size); at 12px the filter
    # chip is 21px tall, half of that is 10.5, and 11px left every chip square
    # again - test_ui_review_0x9's round-not-square test caught it. The sheet
    # now takes `pill_radius()`, which shrinks this number with the text so a
    # smaller font still gets round ends.
    "radius_pill": "11px",
}

#: The text the 11px pill radius was measured against: the chip's small text
#: was 12px (9pt at 96 DPI), with body at 13px. See `pill_radius`.
_PILL_MEASURED_SMALL_PT = 9.0
_PILL_MEASURED_RADIUS = 11


def pill_radius(base: Optional[float] = None) -> str:
    """The pill radius for the text size now in force, as a `px` string.

    **Why it moves with the text (2026-10-10).** Qt draws no rounding at all when a
    radius is more than half the widget's height (see `RADIUS`), and a pill's height
    is its small-text line plus a fixed few pixels of padding. When the text gets
    smaller the pill gets shorter, so a fixed radius goes from round to square: at
    the 12px default body the filter chip is 21px tall and 11px is too much.

    Scaling the measured 11px by the small text's size against the size it was
    measured at is safe in that direction - the padding does not shrink, so the
    pill shrinks *less* than the text, and the scaled radius stays under half its
    height. It is never scaled *up*: a taller pill keeps 11px, the softly rounded
    ends the comment on `RADIUS` already accepts, because padding that does not
    grow means a proportionally larger radius would pass half the height and the
    corners would go square at large text sizes instead.
    """
    small_pt = float(font_sizes(base)["small"].rstrip("pt"))
    factor = min(1.0, small_pt / _PILL_MEASURED_SMALL_PT)
    return f"{max(2, int(_PILL_MEASURED_RADIUS * factor))}px"



def radius_px(name: str) -> float:
    """A `RADIUS` step as a number, for a painter: `radius_px("radius_control")` is 8.0."""
    return float(RADIUS[name].rstrip("px"))


#: **One focus width** (review 2026-10-14, DS-4): every `:focus` rule in the
#: sheet and the ring `paint_kit.paint_row_state` paints. Two pixels, because a
#: ring that changes only hue is invisible to somebody who cannot tell the hues
#: apart (the reasoning at `QLineEdit:focus`).
FOCUS_WIDTH = 2
FOCUS: dict[str, str] = {"focus_width": f"{FOCUS_WIDTH}px"}

#: **Three weights** (review 2026-10-14, DS-9). 600, 700 and 800 were all in
#: use for "this matters"; now a word is regular, semibold (a heading, a chosen
#: tab, a result's name) or bold (the stronger of two marks - a matched word, a
#: warning figure, the selected result's name). CSS numbers, which is also
#: what `QFont.Weight`'s values are. In the sheet as `{weight_semibold}`.
WEIGHT: dict[str, int] = {"regular": 400, "semibold": 600, "bold": 700}


def weight(name: str) -> int:
    """A `WEIGHT` step by name. Unknown names are a mistake, so they raise."""
    return WEIGHT[name]


#: **Every action button's size, in one place** (the button system,
#: `widgets/buttons.py`). 4px above and below, and a floor of 18px inside that
#: - room for the 16px icon - makes a 28px button with its 1px border, the
#: height the old plain buttons were at the Windows default font. 10px before
#: the icon and 12px after the words: the icon's own transparent margin makes
#: the two sides look equal. Sizes, not colours, so kept out of `PALETTES`.
BUTTON: dict[str, str] = {
    "button_pad_y": "4px",
    "button_pad_left": "10px",
    "button_pad_right": "12px",
    "button_min_h": "18px",
}

#: **The one tooltip look** (UI phase B, 2026-10-13). Colours are names of
#: palette tokens, resolved per theme by `stylesheet`, so a tooltip is the
#: raised surface, body ink and the strong border in both themes; sizes are
#: the ones the rule has always had (5px 8px, rounded 5px), now named. The
#: wording rule that goes with it is in `docs/UI_STYLE_GUIDE.md` and
#: `tests/unit/test_ui_style_rules.py`.
TOOLTIP: dict[str, str] = {
    "tooltip_bg": "surface_alt",
    "tooltip_text": "text",
    "tooltip_border": "border_strong",
}
TOOLTIP_SIZES: dict[str, str] = {
    "tooltip_pad_y": "5px",
    "tooltip_pad_x": "8px",
    "tooltip_radius": "5px",
}


def tooltip_tokens(colours: dict[str, str]) -> dict[str, str]:
    """`TOOLTIP`'s colours for one palette, and its sizes, as sheet values."""
    return {**{name: colours[token] for name, token in TOOLTIP.items()}, **TOOLTIP_SIZES}


#: **The spacing scale: the 8px rhythm** (UI phase B, 2026-10-13). Every gap
#: between controls and every margin round a group is one of these, or 0 for
#: flush. Named by size so a layout reads as a step on the scale rather than a
#: number somebody measured once. Literals off the scale (2, 3, 6, 10 and 14 are
#: still in use) are older than the scale; moving one changes the picture, so it
#: waits for a pass that looks at the window. `docs/UI_STYLE_GUIDE.md` says
#: which files are already on it; `tests/unit/test_ui_style_rules.py` holds them.
SPACE_XS = 4
SPACE_S = 8
SPACE_M = 12
SPACE_L = 16
SPACE_XL = 24
SPACING: tuple[int, ...] = (SPACE_XS, SPACE_S, SPACE_M, SPACE_L, SPACE_XL)

#: Used when there is no `QApplication` to ask - a test, or a stylesheet built
#: before the app exists. 9pt is the Windows default.
DEFAULT_POINT_SIZE = 9.0


def base_point_size() -> float:
    """The system font size in points. **Never raises.**

    A pixel-sized font reports `pointSizeF() == -1`, which is a real state on
    some Linux themes; the fallback covers it rather than propagating a
    negative into every rule in the sheet.
    """
    try:
        from PySide6.QtWidgets import QApplication

        app = QApplication.instance()
        if app is not None:
            size = float(app.font().pointSizeF())
            if size > 0:
                return size
    except Exception:                              # noqa: BLE001 - a lookup
        pass
    return DEFAULT_POINT_SIZE


def font_sizes(base: Optional[float] = None) -> dict:
    """`{small, body, large, display}` as `pt` strings for the sheet: the system font,
    times the chosen body size over 12, times each step's multiple of body."""
    point = float(base if base and base > 0 else base_point_size())
    body = point * (_text_px / DEFAULT_TEXT_PX)
    return {name: f"{round(body * factor, 1)}pt"
            for name, factor in SCALE.items()}


def _chevron_file(colours: dict[str, str]) -> str:
    """The drop-down arrow, as a path a stylesheet can load (see `_tick_file`: a stylesheet cannot tint)."""
    return _tick_file(colours).rsplit("/", 1)[0] + ("/chevron-dark.svg" if colours.get("accent_on", "").lower() != "#ffffff"
                                                   else "/chevron-light.svg")


def _tick_file(colours: dict[str, str]) -> str:
    """The tick drawn inside a ticked box, as a path a stylesheet can load.

    Two files, one per colour the tick is drawn in (`accent_on`: white on the
    light theme's indigo, near-black on the dark theme's lavender). A
    stylesheet cannot tint a picture, so the colour is in the file.
    """
    from pathlib import Path

    name = "tick-light.svg" if colours.get("accent_on", "").lower() == "#ffffff" else "tick-dark.svg"
    folder = Path(__file__).resolve().parents[2] / "assets"
    try:
        from app.ui.tray import assets_dir

        folder = assets_dir()
    except Exception:                       # noqa: BLE001 - no Qt, or no tray: the source tree
        pass
    return (folder / "ui" / name).as_posix()


def stylesheet(preference: str = "system", *, detected: Optional[str] = None,
               base_pt: Optional[float] = None) -> str:
    """The full Qt stylesheet for a preference.

    Records the palette it used, so `theme_colours()` and the sheet can never
    describe different themes.

    `base_pt` is for tests and for a caller that already knows the size; left
    out, the system font is asked.
    """
    global _current

    colours = palette_for(preference, detected=detected)
    _current = dict(colours)
    # `radius_pill` follows the text size (2026-10-10) - see `pill_radius`.
    radii = {**RADIUS, "radius_pill": pill_radius(base_pt)}
    weights = {f"weight_{name}": str(value) for name, value in WEIGHT.items()}
    return _TEMPLATE.format(**colours, **font_sizes(base_pt), **radii, **BUTTON, **_button_focus(),
                            **FOCUS, **weights,
                            **tooltip_tokens(colours), tick=_tick_file(colours), chevron=_chevron_file(colours))


def _button_focus() -> dict[str, str]:
    """`BUTTON`'s padding less what the wider focus border takes, so a focused button
    is the size it was at rest (DS-4: the 1px resting edge becomes `FOCUS_WIDTH`)."""
    give = FOCUS_WIDTH - 1
    return {f"{name}_focus": f"{max(0, int(BUTTON[name].rstrip('px')) - give)}px"
            for name in ("button_pad_y", "button_pad_left", "button_pad_right")}
