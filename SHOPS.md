# Reaching the shops that sell what the library is missing

The second stage of discovery: from an album the library lacks to a shop's own
search results for it, with the shop list edited inside Stellody. EARS
requirements, each naming its test; all are Must.

## 1. Scope

**In:** ticking albums in the results dialog; a shops dialog; opening a shop's
search for the ticked albums in the browser; copying them as text; a shop list
held as data; adding, editing, deleting, moving and putting back shops.

**Out:** payments, baskets, accounts, prices or stock; shop APIs, credentials,
scraping or affiliate links; physical media (Oliver's ruling) and streaming;
remembering what was bought; reaching a shop for an album already held
(Oliver's ruling, OQ-S03); editing shops anywhere but the shops dialog;
importing, exporting or sharing a shop list; a picture per shop; checking
that a shop's search finds anything. Hand-editing `shops.json` stays possible
but is not the intended route (FR-S42).

## 2. Background

Opening a browser is not a connection Stellody makes, so the shops add no
module to invariant 12's list; an address carrying an artist and an album is
all that goes out. The list is data, so a shop that moves its search is an
edit rather than a release.

| Term | Meaning |
|---|---|
| Template | A shop's search address holding `{artist}`, `{album}` or both. |
| Artist | What a ticked album carries to a shop and to Copy: its heading's artist; an entry under a series heading (FR-D74) carries "Various Artists" (`tests/ui/test_results_series.py::test_a_series_entry_goes_to_the_shops_under_various_artists`). |
| Title | The bare title. The row reads "Title (year)" (FR-D68) but shops and Copy read the row's data (`tests/ui/test_discovery_years.py::TestAnAlbumRowSaysItsYear::test_a_shop_is_asked_for_the_title_alone`). |
| Shipped shop | One named in the list this Stellody ships; names compare ignoring case and surrounding space. |
| Own shop | One the listener added whose name no shipped list carries. |
| Edited | A shipped shop whose name, address or note differs from its recorded shipped copy; moving is not editing. |
| Deleted record | Names of shipped shops the listener deleted, kept in the shop file. |
| Retired record | Shops removed because a release stopped shipping them, kept until the dialog has said so. |
| Shop form | What Add and Edit open: Name, Search address, Note; Cancel, Try and Save. |

| # | Settled | |
|---|---|---|
| A-01 | 7digital's search takes `q`; the shipped row carries the UK host and `fallback=true`. Whether artist plus album answers is left to the page. | Oliver |
| A-02 | `assets/copy.png` is supplied, matching `shop.png`. | Oliver |
| A-03 | Shipped shops are not re-checked each release (Oliver's ruling); FR-S09 makes a rotten shop an edit. | Oliver |
| A-04 | `assets/drag-up-down.png` is supplied for the handle. | Oliver |
| A-05 | Dragging a row is feasible in PySide6 (`tests/ui/test_shop_dragging.py`). | Oliver |
| OQ-S01 | HDtracks is not shipped (Oliver's ruling); it stays addable. | Answered |
| OQ-S02 | The list is edited on the shops dialog (FR-S17 to FR-S43). | Answered |
| OQ-S03 | No shop is reached for an album already held (Oliver's ruling). | Answered |
| OQ-S04 | A hand-broken row is listed greyed with its reason, plus edit and delete (FR-S42). | Answered |

## 3. Requirements

### 3.1 Functional

**Ticking and opening**

- **FR-S01** The results dialog shall show an unticked tick box against every
  album row (Oliver's ruling).
  `tests/ui/test_shop_choosing.py::test_every_album_row_can_be_ticked`
- **FR-S02** No artist row of either kind carries a tick box.
  `tests/ui/test_shop_choosing.py::test_an_artist_row_carries_no_tick_box`
- **FR-S03** When a candidate artist's albums arrive, each is drawn with an
  unticked box.
  `tests/ui/test_shop_choosing.py::test_fetched_albums_can_be_ticked_too`,
  `tests/ui/test_shop_choosing.py::test_every_fetched_album_arrives_unticked`
- **FR-S04** While no album is ticked, the shops and copy controls are
  disabled. `tests/ui/test_shop_choosing.py::test_the_shops_control_waits_for_a_tick`
- **FR-S05** When the shops control is pressed, the results dialog shall show
  its one shops dialog (FR-S44), listing every shop and the number of ticked
  albums (Oliver's ruling).
  `tests/ui/test_shop_dialog.py::test_it_lists_the_shops_and_counts_the_albums`
- **FR-S06** When a shop is chosen, its search address is opened once per
  ticked album in the default browser; the dialog then says how many searches
  it opened there.
  `tests/ui/test_shop_dialog.py::test_choosing_a_shop_opens_one_search_an_album`,
  `tests/ui/test_shop_dialog.py::test_it_says_what_it_just_opened`
- **FR-S07** The shops dialog stays open until closed, so prices can be
  compared (Oliver's ruling).
  `tests/ui/test_shop_dialog.py::test_it_stays_open_so_prices_can_be_compared`
- **FR-S08** If more than `MOST_WITHOUT_ASKING` (`application/shopping.py`;
  Oliver's ruling) albums are ticked when a shop is chosen, then the dialog first
  asks, naming the number of tabs; it opens none unless confirmed.
  `tests/ui/test_shop_dialog.py::test_a_large_number_of_tabs_is_asked_about_first`,
  `tests/ui/test_shop_dialog.py::test_a_refused_confirmation_opens_nothing`,
  `tests/ui/test_shop_dialog.py::test_a_handful_is_not_asked_about`
- **FR-S13** If the system cannot open an address, then the dialog says so
  naming the shop and stays open.
  `tests/ui/test_shop_dialog.py::test_a_browser_that_will_not_open_says_so`,
  `tests/ui/test_shop_dialog.py::test_a_refusal_leaves_the_dialog_standing`
- **FR-S14** When the copy control is pressed, one line per ticked album
  (artist and title) goes on the clipboard (Oliver's ruling).
  `tests/ui/test_shop_choosing.py::test_copy_puts_the_ticked_albums_on_the_clipboard`
- **FR-S15** The results dialog opens focused on its first list with its first
  row current. The ring takes each list then the controls in drawn order: Close
  on the left; the pager's two directions in the middle; Filter, Copy and Find
  in shops on the right. In a list Up and Down walk the rows, Right opens an
  artist and Left shuts it; Enter and Space tick an album or open and shut an
  artist. The current row wears the ring while its list has focus. A list
  reached by Tab or Shift+Tab with no current row makes its first row current;
  one reached by a click keeps its row and scroll position (the house keyboard
  model; Oliver's ruling).
  `tests/ui/test_shop_choosing.py::test_the_ticks_and_the_controls_are_stops_on_the_ring`,
  `tests/ui/test_shop_choosing.py::test_a_tick_box_is_reached_and_ticked_from_the_keyboard`,
  `tests/ui/test_space_chooses.py::TestADialogOverTheWindow::test_space_still_ticks_an_album_in_the_results`,
  `tests/ui/test_results_keyboard.py`, `tests/ui/test_ticking_a_scrolled_row.py`
- **FR-S44** While open, the shops dialog takes the albums ticked at that
  moment, stating their number and excluding any tick a filter withholds
  (FR-D56). The shops control brings back the one dialog rather than opening
  another. While nothing is ticked, no shop is choosable.
  `tests/ui/test_shop_following.py`
- **FR-S45** When the shops dialog is closed (Close, Escape or the window's
  close), every album is unticked: on screen, under a rolled-up artist and held
  back by a filter. This narrows FR-D56: a tick outlives a filter, not this
  close. `tests/ui/test_shop_closing.py`

**The list and its addresses**

- **FR-S09** The shop service reads the list from a file in Stellody's own
  directory, writing the shipped defaults there where none exists.
  `tests/infrastructure/test_shop_file.py::TestTheFirstTime::test_a_missing_file_is_written_with_the_defaults`
- **FR-S10** An address is built by replacing `{artist}` and `{album}` with the
  album's artist and title, each percent encoded with a space as `%20` (some
  shops search badly on two terms; some show `+` literally).
  `tests/domain/test_shop_address.py::TestTheAddress::test_both_placeholders_are_filled_and_encoded`
- **FR-S11** If a template holds neither placeholder, then that row is not
  searchable and stays listed with its reason (FR-S42).
  `tests/infrastructure/test_shop_file.py::TestWhatIsRefused::test_a_template_with_no_placeholder_is_refused`
- **FR-S12** If the file cannot be parsed, its top level is not an object or its
  `shops` is not a list, then the shipped defaults are offered and the file
  written as a first run does (Oliver's ruling). Broken rows (FR-S42) and an
  empty list do not make a file unusable.
  `tests/infrastructure/test_shop_file.py::TestWhatCannotBeRead::test_it_falls_back_to_the_installed_list`,
  `tests/infrastructure/test_shop_file.py::TestWhatCannotBeRead::test_a_directory_that_cannot_be_written_still_offers_the_shops`

**Editing the list**

- **FR-S17** Add opens the shop form empty.
  `tests/ui/test_shop_editing.py::test_add_opens_an_empty_form`
- **FR-S18** A shop's edit control opens the form holding its name, address and
  note. `tests/ui/test_shop_editing.py::test_edit_opens_the_form_holding_the_shop`
- **FR-S19** When Save is pressed on a form passing FR-S20 and FR-S21, the list
  is written with an added shop last or an edited shop in its place, then shown
  as written.
  `tests/application/test_editing_the_shop_list.py::test_an_added_shop_goes_last`,
  `tests/application/test_editing_the_shop_list.py::test_an_edited_shop_keeps_its_place`,
  `tests/ui/test_shop_editing.py::test_a_saved_form_puts_the_shop_last`
- **FR-S20** If the name or address is empty, the address does not begin with
  `https://` or it names neither placeholder, then the form refuses to save and
  says which beside the field.
  `tests/ui/test_shop_editing.py::test_a_shop_that_cannot_search_is_not_saved`
- **FR-S21** If the name matches another shop's (ignoring case and surrounding
  space), then the form refuses to save and says the name is taken.
  `tests/domain/test_shop_list.py::TestTheForm::test_a_name_already_used_is_refused`,
  `tests/ui/test_shop_editing.py::test_a_shop_that_cannot_search_is_not_saved`
- **FR-S22** Try opens the form's current address for the first ticked album in
  drawn order, saving nothing; the name may be empty (Oliver's ruling). An
  address breaking an FR-S20 address rule opens nothing and says which. A form
  opened with nothing ticked (possible under FR-S44) disables Try.
  `tests/ui/test_shop_editing.py::test_try_opens_the_first_ticked_album`,
  `tests/ui/test_shop_editing.py::test_a_try_with_a_broken_address_opens_nothing`
- **FR-S23** If the system cannot open Try's address, then the form says so and
  stays open. `tests/ui/test_shop_editing.py::test_a_try_that_will_not_open_says_so`
- **FR-S24** Delete asks first, naming the shop (Oliver's ruling).
  `tests/ui/test_shop_editing.py::test_delete_asks_naming_the_shop`,
  `tests/ui/test_shop_editing.py::test_a_refused_delete_keeps_the_shop`
- **FR-S25** A deleted shipped shop's name goes in the deleted record, so no
  update brings it back (Oliver's ruling).
  `tests/application/test_editing_the_shop_list.py::test_deleting_a_shipped_shop_records_it`
- **FR-S26** A shipped shop saved under a different name puts its original name
  in the deleted record; otherwise the next release adds it back.
  `tests/application/test_editing_the_shop_list.py::test_renaming_a_shipped_shop_records_the_old_name`
- **FR-S27** While a shop's handle is held, the row follows the pointer and every
  other row glides to where it would sit were the row let go there, judged from
  where the rows started (Oliver's ruling). On release the new order is written
  and the row glides into place; if the write fails it glides back. Release
  where it was taken writes nothing. While a row is held or landing, Ctrl+Up and
  Ctrl+Down move nothing.
  `tests/ui/test_shop_dragging.py::test_the_held_row_follows_the_pointer`,
  `tests/ui/test_shop_dragging.py::test_the_other_rows_make_room_before_it_is_let_go`,
  `tests/ui/test_shop_dragging.py::test_dragging_the_handle_moves_the_shop`,
  `tests/ui/test_shop_dragging.py::test_a_move_the_file_refuses_glides_back`,
  `tests/ui/test_shop_dragging.py::test_letting_go_where_it_was_taken_writes_nothing`,
  `tests/ui/test_shop_dragging.py::test_every_shop_can_be_dragged_to_the_bottom`,
  `tests/ui/test_shop_dragging.py::test_the_keyboard_waits_while_a_row_is_held`
- **FR-S28** While one of a shop's controls has focus, Ctrl+Up or Ctrl+Down
  moves it one place and writes the list, focus staying put; past either end
  nothing moves. `tests/ui/test_shop_editing.py::test_ctrl_arrows_move_the_focused_shop`
- **FR-S29** If an add, edit, delete or move cannot be written, then the screen
  it was made on (the form for add or edit, the dialog for delete or move) says
  so while the dialog keeps showing the list as it was.
  `tests/ui/test_shop_editing.py::test_a_change_that_cannot_be_saved_is_not_shown`,
  `tests/ui/test_shop_editing.py::test_a_form_that_cannot_be_kept_says_so`
- **FR-S37** Put back, once confirmed, writes the shipped shops in shipped order
  with shipped values, then the own shops in their order, emptying the deleted
  record in the same write.
  `tests/domain/test_shop_list.py::TestTheWayBack::test_putting_back_keeps_own_shops`
- **FR-S38** Put back asks first and changes nothing unless the answer is yes.
  `tests/ui/test_shop_editing.py::test_putting_back_asks_first`
- **FR-S39** While the list is empty, the dialog shows Add and a line saying
  there are no shops yet. A list emptied from the dialog stays empty, since
  every shipped name is then deleted.
  `tests/ui/test_shop_editing.py::test_an_empty_list_offers_add`
- **FR-S40** The dialog puts each shop's button, edit and delete, then Close,
  Add and put back, on the ring in reading order; its foot reads Close on the
  left, Add and put back on the right (Oliver's ruling, as FR-D97). The form's
  foot reads Cancel on the left, then Try and Save, tabbed in that order. The
  handle is not a stop; FR-S28 is its keyboard equivalent.
  `tests/ui/test_shop_editing.py::test_the_ring_walks_the_rows_in_reading_order`,
  `tests/ui/test_shop_editing.py::test_the_forms_cancel_stands_left_of_try_and_save`
- **FR-S41** Add, edit and delete wear `add.png`, `edit.png` and `delete.png`;
  the handle `drag-up-down.png`; the guide shows all four. Delete avoids
  `negative.png`, kept for striking through other artwork (`struck_through`).
  `tests/ui/test_guide.py::TestWhatItNames::test_every_picture_the_dialogs_name_is_explained_too`
- **FR-S42** If a row cannot be read as a shop, then the dialog lists it greyed
  with its reason, offering edit and delete and no search (Oliver's ruling,
  OQ-S04). Edit opens the form holding whatever the row carried, so FR-S20
  decides whether it saves.
  `tests/ui/test_shop_editing.py::test_a_broken_row_is_listed_greyed_with_its_reason`,
  `tests/ui/test_shop_editing.py::test_a_broken_row_is_deleted_after_asking`,
  `tests/infrastructure/test_shop_file.py::TestWhatIsRefused::test_a_broken_row_is_read_with_its_reason`
- **FR-S43** Try wears `try.png`, Save `save.png` and put back
  `revert-shops.png`; the guide shows all three.
  `tests/ui/test_shop_editing.py::test_try_save_and_put_back_wear_their_artwork`,
  `tests/ui/test_guide.py::TestWhatItNames::test_every_picture_the_dialogs_name_is_explained_too`

**Meeting a release**

- **FR-S16** Each row is settled against the current shipped list on its own
  (FR-S30 to FR-S36), never by replacing a whole file judged unedited. Held by
  the tests of FR-S30 to FR-S36.
- **FR-S30** A shipped shop whose name is neither in use nor deleted is added
  last, leaving the listener's order alone (Oliver's ruling).
  `tests/domain/test_shop_list.py::TestMeetingARelease::test_a_new_shipped_shop_is_added_last`
- **FR-S31** A shipped shop in the deleted record stays out.
  `tests/domain/test_shop_list.py::TestMeetingARelease::test_a_deleted_shop_never_returns`
- **FR-S32** An unedited shipped shop takes a release's new address or note,
  keeping its place.
  `tests/domain/test_shop_list.py::TestMeetingARelease::test_an_untouched_shop_takes_the_new_address`
- **FR-S33** An edited shipped shop keeps the listener's values whatever a
  release changes; a release never touches own shops.
  `tests/domain/test_shop_list.py::TestMeetingARelease::test_an_edited_shop_keeps_the_edit`
- **FR-S34** A shop a release no longer ships is removed if unedited and named
  in the retired record; an edited one stays.
  `tests/domain/test_shop_list.py::TestMeetingARelease::test_a_dropped_untouched_shop_is_removed`,
  `tests/domain/test_shop_list.py::TestMeetingARelease::test_a_dropped_edited_shop_stays`
- **FR-S35** When the dialog opens while the retired record names shops, it
  says which were removed because Stellody no longer ships them, then the record
  is emptied. `tests/ui/test_shop_editing.py::test_a_removed_shop_is_announced_once`
- **FR-S36** A file with no deleted record gains an empty one and no shipped
  shop it lacks: such a file predates the editor, so a missing shop may have
  been removed by hand.
  `tests/infrastructure/test_shop_file.py::TestMeetingARelease::test_an_older_file_is_not_added_to`

### 3.2 Non-functional

- **NFR-S-PRIV-001** Every address opened holds only the template's text, the
  artist and the album title: nothing identifying the listener, machine or
  library, nor any other album.
  `tests/domain/test_shop_address.py::TestTheAddress::test_an_address_carries_nothing_but_the_album`
- **NFR-S-USE-001** As NFR-USE-002, every text colour of the shops dialog and
  form meets `READABLE` (`tests/ui/contrast_support.py`, a WCAG ratio) against
  its surface in both appearances. `tests/ui/test_shop_contrast.py` measures
  every colour `shops_dialog.py` names; the form names only `warning`, one of
  them, though no test reads its source.
- **NFR-S-MAIN-001** The domain and application modules hold 100% branch
  coverage, import nothing outward and stay within `LINE_CAP`. FR-S30 to FR-S34
  and FR-S36 are one pure function, `merged`; FR-S37 is `ShopBook.put_back`.

### 3.3 External interfaces

The browser: one call per address to the system's default handler, through a
port the application declares. The form saves only `https` addresses (FR-S20);
a hand-edited row's address is handed over as it stands. Nothing waits for the
page; the call answers only whether the machine took it (FR-S13). The
clipboard: plain text through the same arrangement.

### 3.4 Data

`shops.json`, beside the discovery file in Stellody's own directory:

```json
{
  "shops": [
    {
      "name": "Qobuz",
      "template": "https://www.qobuz.com/gb-en/search?q={artist}%20{album}",
      "note": "Lossless and hi-res downloads only."
    }
  ],
  "shipped": [
    {
      "name": "Qobuz",
      "template": "https://www.qobuz.com/gb-en/search?q={artist}%20{album}",
      "note": "Lossless and hi-res downloads only."
    }
  ],
  "deleted": ["Beatport"],
  "retired": ["Bleep"]
}
```

- `shops` is the list in use, in dialog order; `shipped` the release list last
  settled against, which tells edited from untouched (FR-S32, FR-S33). A
  missing, empty or non-list `shipped` reads as settled against this release.
- `deleted` is the deleted record (FR-S25, FR-S26, FR-S36); `retired` the
  retired record (FR-S34, FR-S35).
- `name` and `template` are required; a row missing either (or one that is not
  an object) is kept with its reason (FR-S42). `note` is optional. Unknown keys
  are ignored on read and dropped on write.

**The shipped defaults** are `DEFAULT_SHOPS` in `infrastructure/shop_file.py`,
in order: 7digital (first by Oliver's ruling), Qobuz, Bandcamp, Boomkat, Bleep,
Presto Music, ProStudioMasters, Beatport. A note says what a shop stocks, never
a caveat about its address (Oliver's ruling). 7digital uses the UK storefront
with `fallback=true`; Bandcamp asks for albums alone with `item_type=a`;
Boomkat searches the artist alone under its Download filter. Not shipped but
addable: Juno Download, Traxsource, eClassical, Volumo and HDtracks (Oliver's
ruling, OQ-S01).
