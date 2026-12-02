"""Translate IVA DataProject's English names to the Hebrew names the wiki uses.

The map lives in ``iva_names.json`` next to this file, one section per kind of person. It is
learned from game pages people already filled by hand (``learn_iva_names.py``), so a name a
person fixes on the wiki can be learned again. A name not in the map is never invented: it
is written in English, given name first, as people already do for foreign players
("Igobe Sikuku"), and reported so someone can add the Hebrew.
"""
import json
from pathlib import Path

NAMES_FILE = Path(__file__).with_name("iva_names.json")
KINDS = ("players", "coaches", "referees")


def load_names(path: Path = NAMES_FILE) -> dict[str, dict[str, str]]:
    if not path.exists():
        return {kind: {} for kind in KINDS}
    data = json.loads(path.read_text(encoding="utf-8"))
    return {kind: dict(data.get(kind, {})) for kind in KINDS}


def save_names(names: dict[str, dict[str, str]], path: Path = NAMES_FILE) -> None:
    ordered = {kind: dict(sorted(names.get(kind, {}).items())) for kind in KINDS}
    # newline="\n": the same bytes on Windows and Linux, so a re-learn diffs only the new names
    path.write_text(json.dumps(ordered, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def english_given_name_first(iva_name: str) -> str:
    """'DE CARVALHO Gabriel' -> 'Gabriel De Carvalho'. IVA writes the surname in capitals."""
    words = iva_name.split()
    surname = [w for w in words if w.isupper() and any(c.isalpha() for c in w)]
    given = [w for w in words if w not in surname]
    if not surname or not given:
        return iva_name
    return " ".join(given + ["-".join(p.capitalize() for p in w.split("-")) for w in surname])


class NameTranslator:
    def __init__(self, names: dict[str, dict[str, str]]):
        self._names = names
        self.unknown: dict[str, set[str]] = {kind: set() for kind in KINDS}

    def translate(self, kind: str, iva_name: str) -> str:
        hebrew = self._names[kind].get(iva_name)
        if hebrew:
            return hebrew
        self.unknown[kind].add(iva_name)
        return english_given_name_first(iva_name)
