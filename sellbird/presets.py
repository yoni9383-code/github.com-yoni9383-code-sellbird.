"""Ready-made setups for one trade: `sellbird preset list` / `apply <name>`.

A preset is a folder under ``presets/`` holding a ``config.yaml``, copied to
``sellbird.local.yaml`` (the config Sellbird reads first) and, optionally, an ``email_rules.md``
(the Writer's house style, copied to ``skills/email_rules.md``). Applying one
writes nothing over the user's own files unless they say ``--force``, and
then keeps a dated copy of what it replaced. It never confirms a signal or
turns anything on that would send: it prints the next steps instead.

Blanks the user must fill are written ``[Like this]``. Until they are,
``sellbird run`` asks for setup and the send gate refuses any email that
still carries one (gate.PLACEHOLDER_RE).
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

CONFIG_NAME = "sellbird.local.yaml"   # what the home reads
SOURCE_NAME = "config.yaml"           # in the preset (sellbird.local.yaml is gitignored)
RULES_NAME = "email_rules.md"
SIGNALS_NAME = "signals.txt"


def presets_dir() -> Path | None:
    """The folder holding the presets: the home's own, else the shipped one."""
    from sellbird.home import bundled_defaults
    from sellbird.paths import PROJECT_ROOT
    for base in (PROJECT_ROOT, bundled_defaults()):
        if base is not None and (Path(base) / "presets").is_dir():
            return Path(base) / "presets"
    return None


def available() -> list[str]:
    root = presets_dir()
    if root is None:
        return []
    return sorted(p.name for p in root.iterdir() if (p / SOURCE_NAME).is_file())


def describe(name: str) -> str:
    """The preset's first comment paragraph, as one line."""
    root = presets_dir()
    lines = []
    for line in (root / name / SOURCE_NAME).read_text(encoding="utf-8").splitlines():
        if not line.startswith("#"):
            break
        text = line.lstrip("#").strip()
        if not text and lines:
            break
        if text:
            lines.append(text)
    return " ".join(lines)


@dataclass
class Applied:
    config: Path
    rules: Path | None = None
    rules_kept: bool = False
    backup: Path | None = None
    blanks: list[tuple[int, str]] = field(default_factory=list)
    signals: list[str] = field(default_factory=list)


class PresetError(Exception):
    pass


def apply(name: str, *, force: bool = False, home=None) -> Applied:
    """Copy preset ``name`` into the home. Refuses to replace the user's
    config without ``force``; with it, the old file is kept as a dated copy."""
    if name not in available():
        known = ", ".join(available()) or "none"
        raise PresetError(f"No preset called {name!r}. Presets: {known}.")
    if home is None:
        from sellbird.workspace_home import current_home
        home = current_home()
    source = presets_dir() / name
    target = Path(home.config_file) if getattr(home, "config_file", None) else Path(home.root) / CONFIG_NAME
    if target.name != CONFIG_NAME and target.exists() and not force:
        raise PresetError(f"This home reads {target}. Use --force to replace it.")
    backup = None
    if target.exists():
        if not force:
            raise PresetError(
                f"{target} already exists (your own settings). Nothing was changed. "
                "Run again with --force to replace it; a dated copy is kept.")
        backup = target.with_name(f"{target.name}.{datetime.now():%Y%m%d-%H%M%S}.bak")
        shutil.copy2(target, backup)
    if target.is_symlink():
        raise PresetError(f"{target} is a symbolic link; replace it by hand.")
    shutil.copyfile(source / SOURCE_NAME, target)
    result = Applied(config=target, backup=backup)

    if (source / RULES_NAME).is_file():
        rules = Path(home.skills_dir) / RULES_NAME
        rules.parent.mkdir(parents=True, exist_ok=True)
        if rules.exists() and not force:
            result.rules_kept = True
        else:
            if rules.exists():
                shutil.copy2(rules, rules.with_name(f"{rules.name}.{datetime.now():%Y%m%d-%H%M%S}.bak"))
            shutil.copyfile(source / RULES_NAME, rules)
        result.rules = rules

    from sellbird.gate import PLACEHOLDER_RE
    for number, line in enumerate(target.read_text(encoding="utf-8").splitlines(), 1):
        if line.lstrip().startswith("#"):
            continue
        for blank in PLACEHOLDER_RE.findall(line):
            result.blanks.append((number, blank))
    if (source / SIGNALS_NAME).is_file():
        result.signals = [s.strip() for s in (source / SIGNALS_NAME).read_text(encoding="utf-8").split()
                          if s.strip() and not s.startswith("#")]
    return result
