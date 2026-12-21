"""Configurable skill taxonomy loader and normalizer."""

from dataclasses import dataclass
from functools import lru_cache
import json
from pathlib import Path
import re
from typing import Iterable


@dataclass(frozen=True)
class TaxonomySkillSpec:
    """Canonical skill entry used by the NLP pipeline."""

    canonical_name: str
    category: str
    skill_type: str  # technical | non_technical
    aliases: tuple[str, ...]
    taxonomy_version: str


_DEFAULT_TAXONOMY_PATH = Path(__file__).with_name("default_taxonomy.json")


@lru_cache(maxsize=1)
def load_default_taxonomy() -> tuple[str, list[TaxonomySkillSpec]]:
    """Load the versioned default skill taxonomy JSON."""
    data = json.loads(_DEFAULT_TAXONOMY_PATH.read_text(encoding="utf-8"))
    version = str(data.get("taxonomy_version", "2026.12.v1"))
    specs = [
        TaxonomySkillSpec(
            canonical_name=str(item["canonical_name"]),
            category=str(item["category"]),
            skill_type=str(item.get("skill_type", "technical")),
            aliases=tuple(str(a).lower() for a in item.get("aliases", [])),
            taxonomy_version=version,
        )
        for item in data.get("skills", [])
    ]
    return version, specs


class SkillTaxonomyMatcher:
    """Normalizes raw skill mentions against a configurable taxonomy."""

    def __init__(self, specs: Iterable[TaxonomySkillSpec], *, taxonomy_version: str) -> None:
        self.specs = list(specs)
        self.taxonomy_version = taxonomy_version
        self._alias_map: dict[str, TaxonomySkillSpec] = {}
        for spec in self.specs:
            self._alias_map[spec.canonical_name.lower()] = spec
            for alias in spec.aliases:
                self._alias_map[alias.lower()] = spec

    @classmethod
    def default(cls) -> "SkillTaxonomyMatcher":
        version, specs = load_default_taxonomy()
        return cls(specs, taxonomy_version=version)

    def normalize(self, raw_mention: str) -> TaxonomySkillSpec | None:
        cleaned = re.sub(r"\s+", " ", raw_mention.strip()).lower()
        return self._alias_map.get(cleaned)

    def all_aliases_longest_first(self) -> list[tuple[str, TaxonomySkillSpec]]:
        return sorted(self._alias_map.items(), key=lambda pair: len(pair[0]), reverse=True)
