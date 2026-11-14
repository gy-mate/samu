"""Turn the written word data into Samu's word lists, with difficulty levels.

Usage: uv run python tools/build_words.py

Reads data/words/<language>-*.jsonl (word, display, 3 clever hints, 9 common hints) and
data/words/<language>-ratings.tsv (word, 1-4 rating of how hard it is to describe with
one-syllable words), and writes src/samu/resources/words/<language>.json. Hints that aren't one
syllable, or that give away part of the word, are dropped.

A word's level mostly follows its rating; how common the word and its common hints are in the
language weighs in too.
"""

import json
import random
import re
import statistics
from dataclasses import dataclass
from pathlib import Path

from syllables import is_one_syllable
from wordfreq import zipf_frequency

PROJECT_DIRECTORY = Path(__file__).resolve().parent.parent
SOURCE_DIRECTORY = PROJECT_DIRECTORY / "data" / "words"
OUTPUT_DIRECTORY = PROJECT_DIRECTORY / "src" / "samu" / "resources" / "words"
LANGUAGES = ["en", "de", "hu"]

WORDS_PER_LANGUAGE = 1000
LEVELS = 4
CLEVER_HINTS = 3
MINIMUM_COMMON_HINTS = 6
SAMPLES_PER_LEVEL = 5
HIGHEST_RATING = 4
# How much the describability rating counts against the frequency measure.
RATING_WEIGHT = 0.7

OPTIONAL_PART = re.compile(r"\(([^()]*)\)")


@dataclass
class Entry:
    word: str
    display: str | None
    hints: list[str]
    common_hints: list[str]
    language: str

    rating: int | None = None

    @property
    def frequency_difficulty(self) -> float:
        """Lower means easier: a word is easy if it's common itself and its typical hints are too.

        The Zipf frequency of the word and the mean Zipf frequency of its common hints weigh
        equally; the hints alone barely tell words apart, as hard words are often described
        with very everyday words too.
        """
        word_frequency = zipf_frequency(self.word, self.language)
        hint_frequency = statistics.mean(
            zipf_frequency(hint, self.language) for hint in self.common_hints
        )

        return -(word_frequency + hint_frequency)


def gives_word_away(hint: str, word: str) -> bool:
    """True if the hint is (part of) the word or contains it, e.g. "ball" for "football"."""
    hint = hint.casefold()
    word = word.casefold()

    return (
        word in hint
        or word.startswith(hint)
        or word.endswith(hint)
        or (len(hint) >= 4 and hint in word)
    )


def is_valid_hint(hint: str, word: str, language: str) -> bool:
    return is_one_syllable(hint, language) and not gives_word_away(hint, word)


def is_valid_display(display: str | None, word: str) -> bool:
    if display is None:
        return True

    without_parentheses = display.replace("(", "").replace(")", "")
    without_optional_part = OPTIONAL_PART.sub("", display)

    return word in (without_parentheses, without_optional_part) and "(" in display


def unique(words: list[str]) -> list[str]:
    seen: set[str] = set()
    kept = []
    for word in words:
        if word.casefold() not in seen:
            seen.add(word.casefold())
            kept.append(word)

    return kept


def read_entries(language: str, report: list[str]) -> list[Entry]:
    entries: list[Entry] = []
    seen_words: set[str] = set()
    dropped_hints = 0
    for source in sorted(SOURCE_DIRECTORY.glob(f"{language}-*.jsonl")):
        for line_number, line in enumerate(source.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue

            try:
                raw = json.loads(line)
            except json.JSONDecodeError:
                report.append(f"  unreadable line: {source.name}:{line_number}")
                continue

            word = raw["word"].strip()
            if word.casefold() in seen_words or " " in word:
                continue
            seen_words.add(word.casefold())

            hints = unique([hint for hint in raw["hints"] if is_valid_hint(hint, word, language)])
            common_hints = unique(
                [
                    hint
                    for hint in raw["common_hints"]
                    if is_valid_hint(hint, word, language) and hint not in hints
                ]
            )
            dropped_hints += len(raw["hints"]) + len(raw["common_hints"])
            dropped_hints -= len(hints) + len(common_hints)
            display = raw.get("display") if is_valid_display(raw.get("display"), word) else None
            entries.append(Entry(word, display, hints, common_hints, language))

    report.append(f"  {len(entries)} distinct words read, {dropped_hints} hints dropped")
    return entries


def read_ratings(language: str) -> dict[str, int]:
    """Each word's 1-4 rating of how hard it is to describe, keyed by the casefolded word."""
    ratings_path = SOURCE_DIRECTORY / f"{language}-ratings.tsv"
    if not ratings_path.exists():
        return {}

    ratings = {}
    for line in ratings_path.read_text(encoding="utf-8").splitlines():
        word, _, rating = line.rpartition("\t")
        if word and rating.strip().isdigit():
            ratings[word.strip().casefold()] = int(rating)

    return ratings


def easiest_first(entries: list[Entry]) -> list[Entry]:
    """Order words by their rating, with the frequency measure's percentile weighing in.

    A word without a rating is placed by the frequency measure alone.
    """
    by_frequency = sorted(entries, key=lambda entry: entry.frequency_difficulty)
    frequency_percentile = {
        id(entry): rank / max(1, len(entries) - 1) for rank, entry in enumerate(by_frequency)
    }

    def combined_difficulty(entry: Entry) -> float:
        percentile = frequency_percentile[id(entry)]
        if entry.rating is None:
            return percentile

        rating_share = (entry.rating - 1) / (HIGHEST_RATING - 1)
        return RATING_WEIGHT * rating_share + (1 - RATING_WEIGHT) * percentile

    return sorted(entries, key=combined_difficulty)


def build(language: str) -> list[str]:
    report = [f"{language}:"]
    entries = read_entries(language, report)
    usable = [
        entry
        for entry in entries
        if len(entry.hints) >= CLEVER_HINTS and len(entry.common_hints) >= MINIMUM_COMMON_HINTS
    ]
    report.append(f"  {len(usable)} words have enough valid hints")
    if len(usable) < WORDS_PER_LANGUAGE:
        report.append(f"  NOT ENOUGH WORDS: {WORDS_PER_LANGUAGE - len(usable)} missing")

    ratings = read_ratings(language)
    for entry in usable:
        entry.rating = ratings.get(entry.word.casefold())
    unrated = [entry.word for entry in usable if entry.rating is None]
    if unrated:
        report.append(f"  {len(unrated)} words have no rating, e.g. {', '.join(unrated[:5])}")

    best_covered = sorted(usable, key=lambda entry: -len(entry.common_hints))
    chosen = easiest_first(best_covered[:WORDS_PER_LANGUAGE])

    level_size = len(chosen) / LEVELS
    levelled = sorted(
        ((min(LEVELS, int(index / level_size) + 1), entry) for index, entry in enumerate(chosen)),
        key=lambda level_and_entry: (level_and_entry[0], level_and_entry[1].word.casefold()),
    )
    words = [
        {
            "word": entry.word,
            "display": entry.display,
            "hints": entry.hints[:CLEVER_HINTS],
            "level": level,
        }
        for level, entry in levelled
    ]

    OUTPUT_DIRECTORY.mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIRECTORY / f"{language}.json").write_text(
        json.dumps(words, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )

    rng = random.Random(1)
    for level in range(1, LEVELS + 1):
        level_words = [entry.word for entry_level, entry in levelled if entry_level == level]
        sample = rng.sample(level_words, min(SAMPLES_PER_LEVEL, len(level_words)))
        report.append(f"  level {level} ({len(level_words)}): {', '.join(sample)}")

    return report


if __name__ == "__main__":
    for language in LANGUAGES:
        print("\n".join(build(language)))
