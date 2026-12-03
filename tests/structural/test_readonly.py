"""The central safety invariant: Stellody never writes to a music library.

MediaMonkey 2024 damaged the reference library by writing tags back into the
files. Stellody keeps every piece of user state in its own store, so the only
modules permitted to write to disk are the ones that own that store; the
tag-writing API is unreachable from any module that can read tags at all.
"""

from __future__ import annotations

import ast

from conftest import package_modules, parsed, relative

# Modules owning Stellody's own state, which may therefore write to disk.
# A music library is never one of them.
#
# Every name here is a module that EXISTS. Two that did not, an artwork cache
# and a settings store, sat in this set for modules nobody had written yet:
# permission granted in advance to code no reviewer could read, in the one
# guard the project exists for. A module that needs to write asks for that
# when it is written, which is when there is something to weigh.
WRITE_PERMITTED = frozenset(
    {
        "stellody/infrastructure/paths.py",
        "stellody/infrastructure/store.py",
        "stellody/infrastructure/diary.py",
        "stellody/infrastructure/startup_log.py",
        "stellody/infrastructure/switch_reset.py",
        # The note asking a freshly installed, repaired or reinstalled window to
        # open maximised on the screen setup was on. It sits beside the
        # switches' note in Stellody's own directory, creating that directory
        # on a machine with none yet; it goes nowhere near the music.
        "stellody/infrastructure/window_reset.py",
        # Setting a damaged library database aside and dropping the write
        # ahead log beside it, so the application still starts. It owns
        # Stellody's own store as much as store.py does; it was invisible
        # here until 2026-09-09 only because removing a file was not counted
        # as writing to disk.
        "stellody/infrastructure/opening.py",
        "stellody/infrastructure/artwork.py",
        "stellody/infrastructure/waveform.py",
        # What a discovery run found, plus what it learned about candidates so a
        # later run asks about less. Both sit in Stellody's own directory
        # beside the database; neither goes anywhere near the music.
        "stellody/infrastructure/discovery_file.py",
        # The running record each of those memories keeps: one line appended
        # as each answer arrives, so a run that dies keeps what it paid for.
        # It is handed the path it writes to and holds no idea of its own
        # about where anything lives, exactly as atomic.py below does not.
        "stellody/infrastructure/journal.py",
        # The write itself: a temporary file beside the target, then a rename
        # over it. It was permitted here as part of discovery_file.py and was
        # lifted out when the shop list came to need the same care, so this
        # grants nothing that was not already granted. The favourites exported
        # as M3U (RADIO.md FR-R35) go through it too, into a file the listener
        # chose in a dialog, handed to it by the composition root.
        #
        # What it does cost is precision: the guard now sees one writer rather
        # than each module that writes. That is accepted because this module
        # takes a path it is handed and holds no idea of its own about where
        # anything lives, so a module reaching the music through it would have
        # to name the music itself, which is what paths.py settles.
        "stellody/infrastructure/atomic.py",
        # BACKUP.md. A backup is written outside Stellody's own directory (as
        # is an M3U export, above): a zip of a fresh name, in the folder the
        # listener chose in a dialog, written under a temporary name and moved
        # into place. It
        # never replaces a file already there (FR-B04) and reads nothing in
        # that folder but the names. Staging a restore writes only inside
        # Stellody's own directory.
        "stellody/infrastructure/backup_file.py",
        # Putting a staged restore in place at the next start: renames inside
        # Stellody's own directory, the live set moved aside until the restored
        # one is in, then the staging removed.
        "stellody/infrastructure/staged_restore.py",
        # Station logos, each saved under a pending name then moved into place
        # in Stellody's own `radio-logos` directory (RADIO.md FR-R36).
        "stellody/infrastructure/logo_cache.py",
    }
)

# The tag libraries whose presence in a module makes tag writing reachable.
# PyAV belongs here for the same reason the others do: it opens music files
# and it can rewrite one, so a module holding it is a module the guard reads.
TAG_LIBRARIES = frozenset({"mutagen", "soundfile", "taglib", "av"})

# The mutagen write surface. Unreachable from any module that reads tags.
TAG_WRITE_METHODS = frozenset({"save", "delete", "add_tags", "add_picture"})

# Calls that create, destroy or alter a file through os or shutil.
MODULE_WRITE_CALLS = frozenset(
    {
        ("os", "remove"),
        ("os", "unlink"),
        ("os", "rename"),
        ("os", "renames"),
        ("os", "replace"),
        ("os", "mkdir"),
        ("os", "makedirs"),
        ("os", "rmdir"),
        ("os", "removedirs"),
        ("os", "truncate"),
        ("os", "chmod"),
        ("os", "utime"),
        ("shutil", "copy"),
        ("shutil", "copy2"),
        ("shutil", "copyfile"),
        ("shutil", "copytree"),
        ("shutil", "move"),
        ("shutil", "rmtree"),
    }
)

# Methods that only a filesystem path object offers, all of which write.
PATH_WRITE_METHODS = frozenset(
    {
        "write_text",
        "write_bytes",
        "touch",
        "mkdir",
        "rmdir",
        "symlink_to",
        "hardlink_to",
        # Removing a file is destroying it, which is the one write this set
        # left out. Noticed on 2026-09-09, when a module that drops a file it
        # has finished with passed this guard in silence.
        "unlink",
    }
)

WRITE_MODE_CHARACTERS = "wax+"


def _imports_tag_library(tree: ast.Module) -> bool:
    """True when a module can reach a tag-reading library."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] in TAG_LIBRARIES:
                    return True
        elif isinstance(node, ast.ImportFrom) and node.module:
            root = node.module.split(".")[0]
            if root in TAG_LIBRARIES:
                return True
    return False


def _mode_argument(call: ast.Call) -> ast.expr | None:
    """Where the mode sits in this call, which the shape of the call decides.

    `open(path, mode)` carries it second; `path.open(mode)` carries it first.
    Reading only the first shape is how a module that opened a path for
    appending stayed invisible to this guard until 2026-09-09, when the
    running record was written and this said nothing about it.
    """
    wanted = 1 if isinstance(call.func, ast.Name) else 0
    return call.args[wanted] if len(call.args) > wanted else None


def _open_mode(call: ast.Call) -> str | None:
    """The mode string of an open() style call, when it is a literal."""
    positional = _mode_argument(call)
    if isinstance(positional, ast.Constant) and isinstance(positional.value, str):
        return positional.value
    for keyword in call.keywords:
        if keyword.arg != "mode" or not isinstance(keyword.value, ast.Constant):
            continue
        if isinstance(keyword.value.value, str):
            return keyword.value.value
    return None


def _is_write_open(call: ast.Call) -> bool:
    """True when a call opens a path for writing."""
    name = None
    if isinstance(call.func, ast.Name):
        name = call.func.id
    elif isinstance(call.func, ast.Attribute):
        name = call.func.attr
    if name != "open":
        return False
    mode = _open_mode(call)
    if mode is None:
        return False
    return any(character in mode for character in WRITE_MODE_CHARACTERS)


def _module_call(call: ast.Call) -> tuple[str, str] | None:
    """The (module, function) pair of a call like os.remove(...)."""
    func = call.func
    if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
        return (func.value.id, func.attr)
    return None


def _attribute_name(call: ast.Call) -> str | None:
    """The attribute name of a method call, when the call is one."""
    if isinstance(call.func, ast.Attribute):
        return call.func.attr
    return None


def test_tag_writing_is_unreachable_from_every_tag_reading_module() -> None:
    """A module that can read tags may never call the API that writes them."""
    offences: list[str] = []
    for module in package_modules():
        tree = parsed(module)
        if not _imports_tag_library(tree):
            continue
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            attribute = _attribute_name(node)
            if attribute in TAG_WRITE_METHODS:
                offences.append(f"{relative(module)}:{node.lineno} .{attribute}()")
    assert (
        not offences
    ), "Stellody must never write tags back into a music file. Found: " + "; ".join(
        offences
    )


def test_only_state_owning_modules_write_to_disk() -> None:
    """Filesystem writes are confined to the modules owning Stellody's store."""
    offences: list[str] = []
    for module in package_modules():
        name = relative(module)
        if name in WRITE_PERMITTED:
            continue
        for node in ast.walk(parsed(module)):
            if not isinstance(node, ast.Call):
                continue
            if _is_write_open(node):
                offences.append(f"{name}:{node.lineno} open(..., write mode)")
                continue
            pair = _module_call(node)
            if pair in MODULE_WRITE_CALLS:
                offences.append(f"{name}:{node.lineno} {pair[0]}.{pair[1]}()")
                continue
            attribute = _attribute_name(node)
            if attribute in PATH_WRITE_METHODS:
                offences.append(f"{name}:{node.lineno} .{attribute}()")
    assert not offences, (
        "Only modules owning Stellody's own state may write to disk. Found: "
        + "; ".join(offences)
    )
