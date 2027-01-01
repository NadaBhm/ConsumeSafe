"""Product catalogue: loading, validation and search. No web code here."""

from __future__ import annotations

import difflib
import json
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

DATA_FILE = Path(__file__).parent / "data" / "catalog.json"
MAX_QUERY_LENGTH = 80
LEVELS = {
    "priority": "Boycott target",
    "organic": "Grassroots boycott",
    "pressure": "Pressure target",
}


def normalize(text: str) -> str:
    """Lower-case, drop accents and punctuation: "  McDonald's " -> "mcdonalds"."""
    text = unicodedata.normalize("NFKD", text).casefold()
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"['’`]", "", text)
    return " ".join(re.sub(r"[\W_]+", " ", text).split())


@dataclass(frozen=True)
class TunisianProduct:
    id: str
    name: str
    category: str
    company: str
    about: str
    source: str
    aliases: tuple[str, ...]
    note: str = ""


@dataclass(frozen=True)
class BoycottItem:
    id: str
    name: str
    category: str
    level: str
    reason: str
    aliases: tuple[str, ...]
    alternatives: tuple[TunisianProduct, ...] = ()
    local_note: str = ""

    @property
    def level_label(self) -> str:
        return LEVELS[self.level]


@dataclass(frozen=True)
class CheckResult:
    """status: boycott, tunisian, barcode, not_found or empty."""

    status: str
    query: str
    boycott: BoycottItem | None = None
    tunisian: TunisianProduct | None = None
    message: str = ""
    suggestions: tuple[str, ...] = field(default=())


class Catalog:
    def __init__(self, data: dict):
        self.source: dict = data["source"]
        products = [TunisianProduct(**{**p, "aliases": tuple(p["aliases"])}) for p in data["tunisian"]]
        self.tunisian = {p.id: p for p in products}
        self.boycott = {
            b["id"]: BoycottItem(
                **{
                    **b,
                    "aliases": tuple(b["aliases"]),
                    "alternatives": tuple(self.tunisian[i] for i in b["alternatives"]),
                }
            )
            for b in data["boycott"]
        }
        if len(products) != len(self.tunisian) or len(data["boycott"]) != len(self.boycott):
            raise ValueError("duplicate id in catalogue")

        self._index: dict[str, BoycottItem | TunisianProduct] = {}
        for item in (*self.boycott.values(), *self.tunisian.values()):
            if isinstance(item, BoycottItem) and item.level not in LEVELS:
                raise ValueError(f"unknown level for {item.id}")
            for alias in {normalize(a) for a in (item.name, *item.aliases)}:
                if self._index.setdefault(alias, item) is not item:
                    raise ValueError(f"alias {alias!r} is used twice")

    @classmethod
    def load(cls, path: Path = DATA_FILE) -> Catalog:
        return cls(json.loads(path.read_text(encoding="utf-8")))

    @property
    def names(self) -> list[str]:
        return sorted(i.name for i in (*self.boycott.values(), *self.tunisian.values()))

    def check(self, raw: str) -> CheckResult:
        query = " ".join(raw.split())[:MAX_QUERY_LENGTH]
        text = normalize(query)
        if not text:
            return CheckResult("empty", query)

        digits = text.replace(" ", "")
        if re.fullmatch(r"[0-9]{13}", digits):
            return self._check_barcode(query, digits)

        item = self._index.get(text) or self._find_in_words(text)
        if isinstance(item, BoycottItem):
            return CheckResult("boycott", query, boycott=item)
        if isinstance(item, TunisianProduct):
            return CheckResult("tunisian", query, tunisian=item)
        return CheckResult("not_found", query, suggestions=self._suggest(text))

    def _find_in_words(self, text: str) -> BoycottItem | TunisianProduct | None:
        """Find a known name as whole words, so "shampoo" never matches "hp".

        A boycott match wins over a Tunisian one, then the longest name wins.
        """
        padded = f" {text} "
        found = [a for a in self._index if f" {a} " in padded]
        if not found:
            return None
        best = max(found, key=lambda a: (isinstance(self._index[a], BoycottItem), len(a)))
        return self._index[best]

    def _suggest(self, text: str) -> tuple[str, ...]:
        """Near matches are only offered as a question, never given as a verdict."""
        if len(text) < 3:
            return ()
        near = [a for a in self._index if a.startswith(text)]
        near += difflib.get_close_matches(text, self._index, n=3, cutoff=0.75)
        return tuple(dict.fromkeys(self._index[a].name for a in near))[:3]

    def _check_barcode(self, query: str, code: str) -> CheckResult:
        total = sum(int(d) * (3 if i % 2 else 1) for i, d in enumerate(code[:12]))
        if (10 - total % 10) % 10 != int(code[12]):
            message = "This barcode is not valid. Please check the 13 digits."
        elif code.startswith("729"):
            return CheckResult(
                "boycott",
                query,
                boycott=self.boycott["israeli-produce"],
                message="Barcode 729: this company registered its barcode in Israel.",
            )
        elif code.startswith("619"):
            message = "Barcode 619: this company registered its barcode in Tunisia."
        else:
            message = "This barcode was not registered in Israel (729) or in Tunisia (619)."
        return CheckResult("barcode", query, message=message)
