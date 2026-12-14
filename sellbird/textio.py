"""Text files and console output, the same on every platform.

Sellbird reads and writes its files as UTF-8. Windows' default is the locale
code page (cp1252), so files saved there by an older Sellbird, or edited in a
Windows tool, may not be UTF-8: those are still read, with a warning.
"""

import locale
import logging
import os
import re
import stat
import sys
import tempfile
from pathlib import Path

logger = logging.getLogger("sellbird.textio")


def read_user_text(path) -> str:
    """A file a person or an older Sellbird may have saved (sellbird.yaml, .env,
    skills, prompts): UTF-8, with or without a BOM, else the locale's code
    page. Line endings come back as \n, as text-mode reads give them.
    Raises what reading the file raises (FileNotFoundError...)."""
    data = Path(path).read_bytes()
    try:
        return _newlines(data.decode("utf-8-sig"))
    except UnicodeDecodeError:
        # The system code page (cp1252 on most Windows), even in Python's
        # UTF-8 mode, where getpreferredencoding() would say utf-8.
        encoding = locale.getencoding()
        logger.warning(
            f"{path} isn't saved as UTF-8; read it as {encoding}. Re-save it as "
            "UTF-8 to keep characters like ★ or — intact.")
        return _newlines(data.decode(encoding, errors="replace"))


def _newlines(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def utf8_stdio(*streams):
    """Write output as UTF-8. On Windows, output going to a file or pipe (the
    dashboard's log of `sellbird run`) uses the locale code page, where "⚠" or
    "→" in a message would crash print(). stderr keeps backslash escapes, so
    odd bytes stay diagnosable."""
    for stream in streams or (sys.stdout, sys.stderr):
        errors = "backslashreplace" if stream is sys.stderr else "replace"
        try:
            stream.reconfigure(encoding="utf-8", errors=errors)
        except (AttributeError, ValueError, OSError):
            pass  # not a reconfigurable text stream (tests, embedded use)


_ENV_PLAIN = re.compile(r"[A-Za-z0-9_.:/@+=,-]*")


def env_quote(value: str) -> str:
    """A value as it must be written in .env so python-dotenv reads it back
    unchanged. Unquoted, ``pass #word`` loses everything from `` #`` (read as a
    comment), and surrounding quotes or spaces vanish; single quotes keep
    the value literal (only ``\\`` and ``'`` are escaped)."""
    value = str(value)
    if _ENV_PLAIN.fullmatch(value):
        return value
    return "'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'"


def read_env_values(path) -> dict[str, str]:
    """KEY -> value from a .env file, parsed the way Sellbird loads it."""
    import io

    from dotenv import dotenv_values
    path = Path(path)
    if not path.exists():
        return {}
    values = dotenv_values(stream=io.StringIO(read_user_text(path)))
    return {k: ("" if v is None else v) for k, v in values.items()}


def write_env_file(env_file, updates: dict[str, str]) -> None:
    """Set keys in .env, keeping every other line (comments, order, other
    keys) as it was.

    Written to a private temporary file in the same directory and swapped
    in atomically, so a crash never leaves a half-written .env and the
    credentials are never readable by other users, even for a moment: the
    result is owner-only (0600 on POSIX) whether .env existed or not. A
    symlinked .env is refused rather than replaced or followed. Values are
    quoted (env_quote) so python-dotenv reads them back unchanged.
    """
    env_file = Path(env_file)
    if env_file.is_symlink():
        raise OSError(f"{env_file} is a symbolic link; edit it by hand.")
    if env_file.exists() and not env_file.is_file():
        raise OSError(f"{env_file} is not a regular file.")
    lines = (read_user_text(env_file).splitlines()
             if env_file.exists() else [])

    out, written = [], set()
    for line in lines:
        key = _env_key(line)
        if key in updates:
            if key in written:
                continue  # a later duplicate would override the new value
            out.append(f"{key}={env_quote(updates[key])}")
            written.add(key)
        else:
            out.append(line)
    out += [f"{k}={env_quote(v)}" for k, v in updates.items() if k not in written]

    fd, tmp = tempfile.mkstemp(prefix=".env.", suffix=".tmp", dir=str(env_file.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            if os.name != "nt":
                os.fchmod(f.fileno(), stat.S_IRUSR | stat.S_IWUSR)
            f.write("\n".join(out) + "\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, env_file)
    except BaseException:
        try:
            os.unlink(tmp)
        except FileNotFoundError:
            pass
        raise


def _env_key(line: str) -> str:
    stripped = line.strip()
    if not stripped or stripped.startswith("#") or "=" not in stripped:
        return ""
    key = stripped.partition("=")[0].strip()
    if key.startswith("export "):
        key = key[len("export "):].strip()
    return key
