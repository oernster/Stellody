"""The names Stellody stores its own settings under, plus the two values.

One home for them, because the window and the library loading beside it both
read and write the same settings; a key spelled twice is a setting silently
written to one place and read from another.
"""

from __future__ import annotations

SETTING_THEME = "theme"
SETTING_ROOT = "library_root"
SETTING_CLOSE = "close_action"
SETTING_DESCENDING = "sort_descending"
# Which of the two library views was last chosen. It outlasts a session
# exactly as the sort order and the appearance do.
SETTING_COVERS = "show_covers"
# How large a sleeve is drawn in the grid, stored as the pixel size itself.
SETTING_COVER_SIZE = "cover_size"
# Which style the visualiser draws in, stored by name. `visualisations.py`.
SETTING_VISUALISATION = "visualisation"
# The size the window was left at, plus whether it was left maximised. Both,
# because a maximised window reports the screen as its size while the size to
# come back to is the other one.
SETTING_WINDOW_WIDTH = "window_width"
SETTING_WINDOW_HEIGHT = "window_height"
SETTING_WINDOW_MAXIMISED = "window_maximised"
# Written FALSE as a scan starts and TRUE when one finishes, so a scan that was
# interrupted is known for what it is the next time the application starts.
SETTING_SCAN_FINISHED = "scan_finished"
# Whole percent, which is what the slider shows and what the tooltip says.
SETTING_VOLUME = "volume_percent"
# The three switches on the trays. Each outlasts the track it was set during,
# so each is remembered between sessions rather than starting off every time.
SETTING_MUTED = "muted"
SETTING_SHUFFLE = "shuffle"
# Which stream the device is asked for; see `domain/playback.py OutputMode`.
SETTING_OUTPUT_MODE = "output_mode"
# The output device chosen, by the identity the system gives it, since names
# repeat; empty is the system default. The name it had is kept beside it, so
# a device that is missing can still be named. `OUTPUTS.md` FR-O09.
SETTING_OUTPUT_DEVICE = "output_device"
SETTING_OUTPUT_DEVICE_NAME = "output_device_name"
SETTING_REPEAT = "repeat"
# The equalizer, kept as two settings rather than one: the curve
# outlives being switched off, so somebody comparing on against off
# does not lose what they set up to compare.
SETTING_EQ_GAINS = "equaliser_gains_db"
SETTING_EQ_ENABLED = "equaliser_enabled"
# Whether a discovery run includes compilations, as the dialog's box was last
# left. Remembered because it is a decision about how long to wait, which a
# listener makes once rather than every time. FR-D51.
SETTING_DISCOVER_COMPILATIONS = "discover_compilations"
# The three choices that one box split into on 2026-10-02, each as its box was
# last left. Where the first two were never written, the old box answers for
# both, since it meant both. FR-D85.
SETTING_DISCOVER_CREDITS = "discover_credits"
SETTING_DISCOVER_SERIES = "discover_series"
SETTING_DISCOVER_MIXES = "discover_mixes"
# The fewest tracks an offered album may hold, as the dialog was last left.
# FR-D100.
SETTING_DISCOVER_FEWEST_TRACKS = "discover_fewest_tracks"
# Whether albums of unstated length are kept, as its box was last left.
SETTING_DISCOVER_UNSTATED = "discover_unstated"
# Whether EPs are offered, as its box was last left. FR-D101.
SETTING_DISCOVER_EPS = "discover_eps"
# The taste profiles saved from the Discover dialog, as JSON. FR-D93.
SETTING_TASTE_PROFILES = "taste_profiles"
# Which genre categories each dialog holding the genre grid was left with open:
# one setting per dialog, since each is opened for a different job.
SETTING_GENRES_OPEN_DISCOVERY = "genres_open_discovery"
SETTING_GENRES_OPEN_LIBRARY_FILTER = "genres_open_library_filter"
SETTING_GENRES_OPEN_ANSWER_FILTER = "genres_open_answer_filter"
SETTING_GENRES_OPEN_TAG_EDITOR = "genres_open_tag_editor"
# The folder the last backup went to, where the next backup or restore opens.
# BACKUP.md FR-B06.
SETTING_BACKUP_FOLDER = "backup_folder"

# The release tag a listener asked not to be told about again. The exact tag
# string, since both sides of the comparison come from the same endpoint.
SETTING_SKIPPED_UPDATE = "skipped_update_version"

TRUE = "1"
FALSE = "0"

# How long a finished message stays before the status line goes quiet again.
STATUS_TIMEOUT_MS = 6000
# How long a message about a track that would not open sits on the status
# line. Long enough to read a sentence and short enough not to be read twice.
UNPLAYABLE_MESSAGE_MS = 8000
