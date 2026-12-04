"""Settings, duo profiles and finished games, kept in one JSON file."""

import json
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

from samu.records import PlayedGame


@dataclass
class Settings:
    language: str
    pause_on_handover: bool = True
    last_profile_id: str | None = None


@dataclass
class Profile:
    id: str
    player_a: str
    player_b: str
    next_starter_index: int = 0
    # Per language, the words this duo has already seen; they don't come up again until
    # every word of that language has been used.
    used_words: dict[str, set[str]] = field(default_factory=dict)

    @property
    def duo_name(self) -> str:
        return f"{self.player_a} & {self.player_b}"

    def used_words_in(self, language: str) -> set[str]:
        return self.used_words.setdefault(language, set())

    def take_turn_order(self) -> tuple[str, str]:
        """The players in the order they describe in the next game; the starter alternates."""
        players = (self.player_a, self.player_b)
        starter_index = self.next_starter_index
        self.next_starter_index = 1 - starter_index

        return players[starter_index], players[1 - starter_index]


@dataclass
class SavedData:
    settings: Settings
    profiles: list[Profile] = field(default_factory=list)
    games: list[PlayedGame] = field(default_factory=list)


class Storage:
    def __init__(self, path: Path, default_language: str):
        self._path = path
        self.data = self._load(default_language)

    def _load(self, default_language: str) -> SavedData:
        if not self._path.exists():
            return SavedData(settings=Settings(language=default_language))

        raw = json.loads(self._path.read_text(encoding="utf-8"))
        games = [
            PlayedGame(
                profile_id=game["profile_id"],
                score=game["score"],
                finished_at=datetime.fromisoformat(game["finished_at"]),
            )
            for game in raw.get("games", [])
        ]

        profiles = []
        for raw_profile in raw.get("profiles", []):
            used_words = raw_profile.pop("used_words", {})
            profile = Profile(**raw_profile)
            profile.used_words = {language: set(words) for language, words in used_words.items()}
            profiles.append(profile)

        raw_settings = raw["settings"]
        # Earlier versions let players set a game's length; now every game lasts the same.
        raw_settings.pop("minutes", None)

        return SavedData(settings=Settings(**raw_settings), profiles=profiles, games=games)

    def save(self) -> None:
        raw = {
            "settings": asdict(self.data.settings),
            "profiles": [
                {
                    **asdict(profile),
                    "used_words": {
                        language: sorted(words) for language, words in profile.used_words.items()
                    },
                }
                for profile in self.data.profiles
            ],
            "games": [
                {
                    "profile_id": game.profile_id,
                    "score": game.score,
                    "finished_at": game.finished_at.isoformat(),
                }
                for game in self.data.games
            ],
        }
        self._path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = self._path.with_suffix(".tmp")
        temporary_path.write_text(json.dumps(raw, ensure_ascii=False, indent=2), encoding="utf-8")
        temporary_path.replace(self._path)

    def find_profile(self, profile_id: str | None) -> Profile | None:
        return next((profile for profile in self.data.profiles if profile.id == profile_id), None)

    def add_profile(self, player_a: str, player_b: str) -> Profile:
        profile = Profile(id=uuid.uuid4().hex, player_a=player_a, player_b=player_b)
        self.data.profiles.append(profile)
        self.data.settings.last_profile_id = profile.id
        self.save()

        return profile

    def rename_profile(self, profile: Profile, player_a: str, player_b: str) -> None:
        profile.player_a = player_a
        profile.player_b = player_b
        self.save()

    def delete_profile(self, profile: Profile) -> None:
        """Delete a duo together with all of its results."""
        self.data.profiles = [kept for kept in self.data.profiles if kept.id != profile.id]
        self.data.games = [game for game in self.data.games if game.profile_id != profile.id]
        if self.data.settings.last_profile_id == profile.id:
            self.data.settings.last_profile_id = None
        self.save()

    def add_game(self, profile_id: str, score: float, finished_at: datetime) -> PlayedGame:
        game = PlayedGame(profile_id=profile_id, score=score, finished_at=finished_at)
        self.data.games.append(game)
        self.save()

        return game

    def last_game_of(self, profile_id: str) -> PlayedGame | None:
        return next(
            (game for game in reversed(self.data.games) if game.profile_id == profile_id), None
        )

    def is_saved(self, game: PlayedGame) -> bool:
        return any(saved_game is game for saved_game in self.data.games)

    def delete_game(self, game: PlayedGame) -> None:
        self.data.games = [saved_game for saved_game in self.data.games if saved_game is not game]
        self.save()
