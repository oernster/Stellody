"""The stylesheet built from Stellody's colours, plus the metrics it needs.

The colours themselves live in `stellody.ui.palette`; this module is how they
reach a widget. Both names are re-exported here because every caller asks the
appearance for both at once, so the split below is an arrangement of this
module's own insides rather than a second thing for anybody to learn.
"""

from __future__ import annotations

from stellody.ui.button_pulse import PULSE_ON, PULSE_PROPERTY
from stellody.ui.expanding import HEADING_PAD_PX
from stellody.ui.palette import Mode, Palette, palette_for
from stellody.ui.theme_metrics import (
    FOCUS_WIDTH_PX,
    HAIRLINE_PX,
    LABEL_PAD_PX,
    RADIUS_PX,
)
from stellody.ui.theme_panels import panel_rules

__all__ = [
    "FOCUS_WIDTH_PX",
    "HALF",
    "LABEL_PAD_PX",
    "RADIUS_PX",
    "ROW_HEIGHT_PX",
    "Mode",
    "Palette",
    "palette_for",
    "stylesheet",
]

LICENCE_FONT_PX = 13
# A dialog's own heading, drawn inside it rather than in the title bar a
# maximised window can push off the top of a screen. Larger than the search
# box, which is the biggest text this application otherwise sets, so it reads
# as the name of the thing rather than as another control in it.
DIALOG_TITLE_FONT_PX = 24
# The search box sits among the tray's buttons, so it is sized against them
# rather than against a dialog's default field.
SEARCH_FONT_PX = 20
ROW_HEIGHT_PX = 24
# Halving, for centring one thing in another. Its one home: the trays, the
# stars and the volume slider all divide by it, so it is said once here.
HALF = 2

# The volume slider. The handle carries an outline in the window colour, so it
# reads against the accent below it and against the empty groove above it in
# both appearances without either being named per mode. The overhang is
# negative so the handle sits wider than the channel it runs in.
SLIDER_GROOVE_PX = 6
SLIDER_HANDLE_PX = 18
SLIDER_HANDLE_RADIUS_PX = SLIDER_HANDLE_PX // HALF
SLIDER_HANDLE_OVERHANG_PX = -(SLIDER_HANDLE_PX - SLIDER_GROOVE_PX) // HALF


def stylesheet(mode: Mode) -> str:
    """The whole application stylesheet for one appearance.

    Three ring states and no others: an enabled control shows no ring at rest,
    a green one while hovered or focused; a disabled one shows a permanent red
    ring. The brand accent is never a ring; it carries meaning of its own.
    Every rule is gated on :enabled; the default border is transparent at the
    ring's own width, so gaining a ring never reflows the layout.

    Rings belong to CONTROLS. An item view is pointed into rather than at; its
    current row already says where the reader is, so it takes no ring in
    any state.
    """
    colour = palette_for(mode)
    return f"""
    QWidget {{
        background-color: {colour.window};
        color: {colour.text};
        outline: none;
    }}
    QMainWindow::separator {{
        background-color: {colour.border};
        width: 1px;
        height: 1px;
    }}
    /* Each TITLE is a stop, so the ring goes round the one the keyboard is
       on rather than across the whole bar: a bar-wide rule draws a line
       through the empty space past the last menu and says which bar has
       focus rather than which menu a press would open. The bar paints that
       ring itself, on the rectangle Qt reports for the title, taking the
       colour from here so the palette stays its one home. */
    QMenuBar {{
        background-color: {colour.surface};
        border-bottom: 1px solid {colour.border};
    }}
    QMenuBar#RingedMenuBar {{
        qproperty-ringColour: {colour.ring};
    }}
    QMenuBar::item {{
        padding: 4px 10px;
        background: transparent;
    }}
    QMenuBar::item:selected {{
        background-color: {colour.selection};
        color: {colour.on_selection};
    }}
    QMenu {{
        background-color: {colour.surface};
        border: 1px solid {colour.border};
        padding: 4px;
    }}
    QMenu::item {{
        padding: 5px 22px 5px 22px;
    }}
    QMenu::item:selected {{
        background-color: {colour.selection};
        color: {colour.on_selection};
    }}
    QMenu::item:disabled {{
        color: {colour.disabled_text};
    }}
    QTreeView, QListView, QTextBrowser, QLineEdit {{
        background-color: {colour.surface};
        alternate-background-color: {colour.surface_alt};
        border: {FOCUS_WIDTH_PX}px solid transparent;
        border-radius: {RADIUS_PX}px;
        selection-background-color: {colour.selection};
        selection-color: {colour.on_selection};
    }}
    /* An item view rings in NO state. Its current row is the indicator, so a
       rectangle round the whole view outlines everything while selecting
       nothing, which is what a click on the empty space below the last row
       used to do. QTreeView and QListView deliberately gain no rule here.
       A text view rings in no state either, focus included: it is a pane of
       words, so Tab reaching a licence must not outline the whole page. */
    QLineEdit#SearchBox {{
        font-size: {SEARCH_FONT_PX}px;
        padding-left: {RADIUS_PX}px;
    }}
    /* A dialog says its own name at the top of itself. The bold is what keeps
       it a heading rather than a large sentence, since the size alone reads
       as emphasis on whatever the first line happens to be. */
    QLabel#DialogTitle {{
        font-size: {DIALOG_TITLE_FONT_PX}px;
        font-weight: bold;
    }}
    QLineEdit:enabled:hover, QLineEdit:enabled:focus {{
        border: {FOCUS_WIDTH_PX}px solid {colour.ring};
    }}
    QLineEdit:disabled {{
        border: {FOCUS_WIDTH_PX}px solid {colour.danger};
    }}
    /* A licence is hard wrapped for a fixed pitch font, so it is drawn in
       one. In a proportional face every line falls short of the widest by a
       different amount, which reads as a dialog wider than its own text. */
    QTextBrowser#LicenceView {{
        font-family: 'Consolas', 'Courier New', monospace;
        font-size: {LICENCE_FONT_PX}px;
    }}
    QTreeView::item {{
        padding: 2px 4px;
    }}
    /* The discovery results' current row, ringed while its list has focus:
       a tick box has no other sign of it. Ruled by Oliver on 2026-09-17. */
    QTreeWidget#ResultsList::item {{ border: {FOCUS_WIDTH_PX}px solid transparent; }}
    QTreeWidget#ResultsList::item:focus {{
        border: {FOCUS_WIDTH_PX}px solid {colour.ring};
    }}
    /* The cover chooser's tiles. A picture is picked rather than merely
       highlighted, so the one picked wears the ring the rest of the
       application wears when something is chosen; the tint alone was too
       quiet to read against a wall of sleeves. Scoped by name, since the
       library's own views are not choosing anything. */
    QListWidget#CoverGrid::item {{
        border: {FOCUS_WIDTH_PX}px solid transparent;
        border-radius: {RADIUS_PX}px;
    }}
    QListWidget#CoverGrid::item:selected {{
        border: {FOCUS_WIDTH_PX}px solid {colour.ring};
        background-color: {colour.selection};
        color: {colour.on_selection};
    }}
    /* Radio mode's flags and stations wear the ring a hovered control wears,
       on a transparent border of the same width so nothing shifts as the
       pointer moves (Oliver's ruling, RADIO.md item 38). */
    QListView#FlagGrid::item, QListView#StationGrid::item {{
        border: {FOCUS_WIDTH_PX}px solid transparent;
        border-radius: {RADIUS_PX}px;
    }}
    QListView#FlagGrid::item:hover, QListView#StationGrid::item:hover {{
        border: {FOCUS_WIDTH_PX}px solid {colour.ring};
    }}
    /* The station in hand keeps it once the pointer leaves, in the grid or
       the sidebar, so it stays plain which one Play at the top will start
       (Oliver's ruling, item 38). A flag is chosen by its click, so there is
       none in hand to mark. */
    QListView#StationList::item {{
        border: {FOCUS_WIDTH_PX}px solid transparent;
        border-radius: {RADIUS_PX}px;
    }}
    QListView#StationGrid::item:selected, QListView#StationList::item:selected {{
        border: {FOCUS_WIDTH_PX}px solid {colour.ring};
    }}
    QHeaderView::section {{
        background-color: {colour.surface_alt};
        color: {colour.text_muted};
        border: 0px;
        border-bottom: 1px solid {colour.border};
        padding: 5px 6px;
    }}
    /* Room at the left of the first heading for the open-everything arrow,
       which `expanding.py` draws into it. The width is stated there rather
       than here, so the space kept and the thing drawn in it are one number. */
    QHeaderView::section:first {{
        padding-left: {HEADING_PAD_PX}px;
    }}
    QPushButton {{
        background-color: {colour.surface_alt};
        color: {colour.text};
        border: {FOCUS_WIDTH_PX}px solid transparent;
        border-radius: {RADIUS_PX}px;
        padding: 5px 14px;
    }}
    QPushButton:enabled:hover, QPushButton:enabled:focus {{
        border: {FOCUS_WIDTH_PX}px solid {colour.ring};
    }}
    QPushButton:enabled:pressed {{
        background-color: {colour.selection};
    }}
    /* A checkbox is a control and wears the same three states as one. It had
       no rule at all, so Tab stopped on it and nothing on screen said so: the
       one stop in the application a reader could land on and not find.
       The ring goes on the SQUARE rather than round the control, since the
       square is what a checkbox is read as. It cannot be drawn from here:
       naming ::indicator makes Qt take the whole subcontrol over and the tick
       goes with it, measured, while a rule scoped to :focus alone changes
       nothing. So `ringed_check.py` paints it and reads its two colours from
       the two properties below; the padding is what leaves room for it. */
    QCheckBox {{
        border: {FOCUS_WIDTH_PX}px solid transparent;
        border-radius: {RADIUS_PX}px;
        padding: 3px 6px;
        qproperty-ringColour: {colour.ring};
        qproperty-dangerColour: {colour.danger};
    }}
    QCheckBox:disabled {{
        color: {colour.disabled_text};
    }}
    /* Disabled is a permanent red ring, not a hover reaction: the border IS
       the state, readable at a glance as present but inert. */
    QPushButton:disabled {{
        background-color: {colour.disabled_surface};
        color: {colour.disabled_text};
        border: {FOCUS_WIDTH_PX}px solid {colour.danger};
    }}
    QWidget#Tray {{
        background-color: {colour.surface};
        border-bottom: 1px solid {colour.border};
    }}
    /* The strip along the bottom is ruled off at BOTH edges, where the tray
       above needs only one: the tray has the window's own edge above it, while
       this has the library over it and the window's edge under it. Two lines
       rather than one is what makes it read as a strip rather than as the
       bottom of the library. */
    QWidget#BottomTray {{
        background-color: {colour.surface};
        border-top: 1px solid {colour.border};
        border-bottom: 1px solid {colour.border};
    }}
    QPushButton#TrayButton {{
        background-color: transparent;
        border: {FOCUS_WIDTH_PX}px solid transparent;
        border-radius: {RADIUS_PX}px;
        padding: 0px;
    }}
    QPushButton#TrayButton:enabled:hover, QPushButton#TrayButton:enabled:focus {{
        border: {FOCUS_WIDTH_PX}px solid {colour.ring};
    }}
    /* A picture button that stays down while what it opened is still acting
       on the library: the filter is the one of these there is. The selection
       colour rather than a border, since the ring belongs to the keyboard and
       two rectangles round one button say nothing about which is which. */
    QPushButton#TrayButton:enabled:checked {{
        background-color: {colour.selection};
    }}
    QPushButton#TrayButton:disabled {{
        border: {FOCUS_WIDTH_PX}px solid {colour.danger};
    }}
    /* A pulse rather than a state: `button_pulse.py` sets the property for
       a few turns, then clears it. As specific as the hover rule and after
       it, so the tie goes to the pulse on a button the pointer rests on. */
    QPushButton#TrayButton:enabled[{PULSE_PROPERTY}="{PULSE_ON}"] {{
        border: {FOCUS_WIDTH_PX}px solid {colour.warning};
    }}
    QFrame#TraySeparator {{
        color: {colour.border};
        background-color: transparent;
        border: 0px;
    }}
    QFrame#VolumePopup {{
        background-color: {colour.surface};
        border: {HAIRLINE_PX}px solid {colour.border};
        border-radius: {RADIUS_PX}px;
    }}
    QSlider#Volume {{
        background-color: transparent;
        border: {FOCUS_WIDTH_PX}px solid transparent;
        border-radius: {RADIUS_PX}px;
    }}
    QSlider#Volume:enabled:focus {{
        border: {FOCUS_WIDTH_PX}px solid {colour.ring};
    }}
    QSlider#Volume::groove:vertical {{
        background-color: {colour.window};
        border: {HAIRLINE_PX}px solid {colour.border};
        border-radius: {RADIUS_PX}px;
        width: {SLIDER_GROOVE_PX}px;
    }}
    QSlider#Volume::add-page:vertical {{
        background-color: {colour.accent};
        border-radius: {RADIUS_PX}px;
    }}
    QSlider#Volume::sub-page:vertical {{
        background-color: transparent;
    }}
    QSlider#Volume::handle:vertical {{
        background-color: {colour.text};
        border: {FOCUS_WIDTH_PX}px solid {colour.window};
        border-radius: {SLIDER_HANDLE_RADIUS_PX}px;
        height: {SLIDER_HANDLE_PX}px;
        margin: 0px {SLIDER_HANDLE_OVERHANG_PX}px;
    }}
    """ + panel_rules(colour)
