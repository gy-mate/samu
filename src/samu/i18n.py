"""UI texts in English, German and Hungarian, and detection of the phone's language."""

import locale
import os
import sys

import toga.platform

from samu import android

LANGUAGE_NAMES = {
    "en": "English",
    "de": "Deutsch",
    "hu": "Magyar",
}
FALLBACK_LANGUAGE = "en"

TEXTS: dict[str, dict[str, str]] = {
    "tagline": {
        "en": "Describe it with one-syllable words only!",
        "de": "Beschreib es nur mit einsilbigen Wörtern!",
        "hu": "Írd körül csak egy szótagú szavakkal!",
    },
    "language": {"en": "Language", "de": "Sprache", "hu": "Nyelv"},
    "duo": {"en": "Duo", "de": "Duo", "hu": "Páros"},
    "no_duo_yet": {
        "en": "Create a duo in Settings to start.",
        "de": "Leg in den Einstellungen ein Duo an, um zu starten.",
        "hu": "A kezdéshez hozz létre egy párost a Beállításokban.",
    },
    "no_duos": {"en": "No duos yet.", "de": "Noch keine Duos.", "hu": "Még nincs páros."},
    "new_duo": {"en": "New duo", "de": "Neues Duo", "hu": "Új páros"},
    "player_a": {"en": "Player A", "de": "Spieler A", "hu": "A játékos"},
    "player_b": {"en": "Player B", "de": "Spieler B", "hu": "B játékos"},
    "create_duo": {"en": "Create duo", "de": "Duo anlegen", "hu": "Páros létrehozása"},
    "names_needed": {
        "en": "Please enter two different names.",
        "de": "Bitte gib zwei verschiedene Namen ein.",
        "hu": "Adj meg két különböző nevet.",
    },
    "pause_on_handover": {
        "en": "Pause clock at handover",
        "de": "Uhr bei Übergabe anhalten",
        "hu": "Óra áll átadáskor",
    },
    "start": {"en": "▶  Start game", "de": "▶  Spiel starten", "hu": "▶  Játék indítása"},
    "records": {"en": "High scores", "de": "Rekorde", "hu": "Rekordok"},
    "this_duo": {"en": "This duo", "de": "Dieses Duo", "hu": "Ez a páros"},
    "all_duos": {"en": "All duos", "de": "Alle Duos", "hu": "Minden páros"},
    "ever": {"en": "ever", "de": "jemals", "hu": "valaha"},
    "today": {"en": "today", "de": "heute", "hu": "ma"},
    "no_score": {"en": "–", "de": "–", "hu": "–"},
    "score": {"en": "Score", "de": "Punkte", "hu": "Pont"},
    "words_left": {
        "en": "Words left in this turn: {count}",
        "de": "Wörter in diesem Zug: noch {count}",
        "hu": "Hátralévő szavak ebben a körben: {count}",
    },
    "difficulty": {"en": "Difficulty", "de": "Schwierigkeit", "hu": "Nehézség"},
    "got_it": {"en": "✅  Got it", "de": "✅  Erraten", "hu": "✅  Kitalálta"},
    "got_it_overtime": {
        "en": "✅  Got it (+0.5)",
        "de": "✅  Erraten (+0,5)",
        "hu": "✅  Kitalálta (+0,5)",
    },
    "overtime_note": {
        "en": "Time's up! You can still finish this last word, for half a point.",
        "de": "Die Zeit ist um! Dieses letzte Wort dürft ihr noch für einen halben Punkt erraten.",
        "hu": "Lejárt az idő! Ezt az utolsó szót még kitalálhatjátok fél pontért.",
    },
    "next_word": {
        "en": "The next word will be:",
        "de": "Das nächste Wort wird:",
        "hu": "A következő szó:",
    },
    "next_easier": {"en": "⬇️ Easier", "de": "⬇️ Leichter", "hu": "⬇️ Könnyebb"},
    "next_same": {"en": "Same", "de": "Gleich", "hu": "Ugyanolyan"},
    "next_harder": {"en": "⬆️ Harder", "de": "⬆️ Schwerer", "hu": "⬆️ Nehezebb"},
    "skip": {
        "en": "⏭  Skip it",
        "de": "⏭  Überspringen",
        "hu": "⏭  Kihagyás",
    },
    "penalty": {
        "en": "❌  Long word! −1",
        "de": "❌  Langes Wort! −1",
        "hu": "❌  Hosszú szó! −1",
    },
    "end_game": {"en": "End", "de": "Ende", "hu": "Vége"},
    "paused": {"en": "⏸  Paused", "de": "⏸  Pause", "hu": "⏸  Szünet"},
    "paused_info": {
        "en": "Time left: {time} · Score: {score}",
        "de": "Restzeit: {time} · Punkte: {score}",
        "hu": "Hátralévő idő: {time} · Pont: {score}",
    },
    "resume": {"en": "▶  Resume", "de": "▶  Weiter", "hu": "▶  Folytatás"},
    "first_turn": {
        "en": "{describer} starts!",
        "de": "{describer} fängt an!",
        "hu": "{describer} kezd!",
    },
    "switch_warning": {
        "en": "Switch! Pass the phone to {describer}!",
        "de": "Wechsel! Gib das Handy {describer}!",
        "hu": "Csere! Add át a telefont {describer} kezébe!",
    },
    "hide_screen": {
        "en": "{guesser}, don't peek at the screen!",
        "de": "{guesser}, nicht auf den Bildschirm schauen!",
        "hu": "{guesser}, ne less a képernyőre!",
    },
    "turn_size": {
        "en": "{count} words in this turn",
        "de": "{count} Wörter in diesem Zug",
        "hu": "{count} szó ebben a körben",
    },
    "ready": {
        "en": "I'm {describer}, let's go!",
        "de": "Ich bin {describer}, los geht's!",
        "hu": "{describer} vagyok, mehet!",
    },
    "clock_paused": {
        "en": "⏸  The clock is paused.",
        "de": "⏸  Die Uhr ist angehalten.",
        "hu": "⏸  Az óra áll.",
    },
    "clock_running": {
        "en": "⏱  The clock is running!",
        "de": "⏱  Die Uhr läuft!",
        "hu": "⏱  Az óra megy!",
    },
    "record_all_duos_ever": {
        "en": "New all-time record of all duos!",
        "de": "Neuer Allzeitrekord aller Duos!",
        "hu": "Minden idők rekordja az összes páros közül!",
    },
    "record_duo_ever": {
        "en": "Your best score ever!",
        "de": "Euer bester Punktestand aller Zeiten!",
        "hu": "Valaha volt legjobb eredményetek!",
    },
    "record_all_duos_today": {
        "en": "Best score of all duos today!",
        "de": "Bester Punktestand aller Duos heute!",
        "hu": "A mai nap legjobbja az összes páros közül!",
    },
    "record_duo_today": {
        "en": "Your best score today!",
        "de": "Euer bester Punktestand heute!",
        "hu": "A mai legjobb eredményetek!",
    },
    "time_up": {"en": "Time's up!", "de": "Die Zeit ist um!", "hu": "Lejárt az idő!"},
    "final_score": {
        "en": "{duo}: {score} points",
        "de": "{duo}: {score} Punkte",
        "hu": "{duo}: {score} pont",
    },
    "summary": {
        "en": "Guessed: {guessed} · Skipped: {skipped} · Long words: {penalties} · Hints: {hints}",
        "de": (
            "Erraten: {guessed} · Übersprungen: {skipped} · Lange Wörter: {penalties}"
            " · Tipps: {hints}"
        ),
        "hu": (
            "Kitalálva: {guessed} · Kihagyva: {skipped} · Hosszú szavak: {penalties}"
            " · Segítségek: {hints}"
        ),
    },
    "hint": {
        "en": "💡  Hint (−0.5)",
        "de": "💡  Tipp (−0,5)",
        "hu": "💡  Segítség (−0,5)",
    },
    "welcome_title": {
        "en": "Welcome to Samu!",
        "de": "Willkommen bei Samu!",
        "hu": "Üdv a Samuban!",
    },
    "welcome_text": {
        "en": "Two players, one phone. Who's playing?",
        "de": "Zwei Spieler, ein Handy. Wer spielt?",
        "hu": "Két játékos, egy telefon. Kik játszanak?",
    },
    "start_tutorial": {
        "en": "▶  Start the practice round",
        "de": "▶  Übungsrunde starten",
        "hu": "▶  Gyakorlókör indítása",
    },
    "tutorial_title": {
        "en": "Practice word: no clock, no points",
        "de": "Übungswort: keine Uhr, keine Punkte",
        "hu": "Gyakorlószó: nincs óra, nincs pont",
    },
    "tutorial_rule": {
        "en": "Describe it to {guesser} with one-syllable words only!",
        "de": "Beschreib es {guesser} nur mit einsilbigen Wörtern!",
        "hu": "Írd körül {guesser} számára csak egy szótagú szavakkal!",
    },
    "tutorial_buttons": {
        "en": (
            "✅ Got it: guessed, +1 point\n"
            "⬇️ ⬆️ Pick before Got it or Skip to make the next word easier / harder\n"
            "⏭ Skip: no point\n"
            "❌ Long word: you said a longer word, −1 point\n"
            "💡 Hint: 3 helping words, −0.5 point"
        ),
        "de": (
            "✅ Erraten: +1 Punkt\n"
            "⬇️ ⬆️ Vor Erraten oder Überspringen wählen: das nächste Wort wird leichter / schwerer\n"
            "⏭ Überspringen: kein Punkt\n"
            "❌ Langes Wort: ein längeres Wort gesagt, −1 Punkt\n"
            "💡 Tipp: 3 helfende Wörter, −0,5 Punkte"
        ),
        "hu": (
            "✅ Kitalálta: +1 pont\n"
            "⬇️ ⬆️ Kitalálás vagy kihagyás előtt választva a következő szó könnyebb / nehezebb\n"
            "⏭ Kihagyás: nincs pont\n"
            "❌ Hosszú szó: hosszabb szót mondtál, −1 pont\n"
            "💡 Segítség: 3 segítő szó, −0,5 pont"
        ),
    },
    "tutorial_penalty_note": {
        "en": "❌ In a real game, that would cost 1 point.",
        "de": "❌ Im echten Spiel kostet das 1 Punkt.",
        "hu": "❌ Igazi játékban ez 1 pontba kerülne.",
    },
    "skip_tutorial": {"en": "Skip", "de": "Überspringen", "hu": "Kihagyom"},
    "tutorial_done_title": {
        "en": "You're ready!",
        "de": "Ihr seid bereit!",
        "hu": "Készen álltok!",
    },
    "tutorial_done_text": {
        "en": "Start your first real game from the main menu. Good luck!",
        "de": "Startet euer erstes echtes Spiel im Hauptmenü. Viel Glück!",
        "hu": "Az első igazi játékot a főmenüből indíthatjátok. Sok sikert!",
    },
    "no_record": {
        "en": "No new record this time.",
        "de": "Diesmal kein neuer Rekord.",
        "hu": "Most nem dőlt meg rekord.",
    },
    "settings": {"en": "⚙️  Settings", "de": "⚙️  Einstellungen", "hu": "⚙️  Beállítások"},
    "back": {"en": "‹  Back", "de": "‹  Zurück", "hu": "‹  Vissza"},
    "duos": {"en": "Duos", "de": "Duos", "hu": "Párosok"},
    "edit_duo": {"en": "Edit duo", "de": "Duo bearbeiten", "hu": "Páros szerkesztése"},
    "save": {"en": "Save", "de": "Speichern", "hu": "Mentés"},
    "cancel": {"en": "Cancel", "de": "Abbrechen", "hu": "Mégse"},
    "delete_duo_title": {"en": "Delete duo?", "de": "Duo löschen?", "hu": "Törlöd a párost?"},
    "delete_duo_message": {
        "en": "{duo} and all of its results will be deleted.",
        "de": "{duo} und alle Ergebnisse des Duos werden gelöscht.",
        "hu": "{duo} és minden eredményük törlődik.",
    },
    "last_game": {
        "en": "Last game of this duo: {score} points ({when})",
        "de": "Letztes Spiel dieses Duos: {score} Punkte ({when})",
        "hu": "A páros utolsó játéka: {score} pont ({when})",
    },
    "delete_result": {
        "en": "🗑  Delete this result",
        "de": "🗑  Dieses Ergebnis löschen",
        "hu": "🗑  Eredmény törlése",
    },
    "delete_last_result": {
        "en": "🗑  Delete the last result",
        "de": "🗑  Letztes Ergebnis löschen",
        "hu": "🗑  Utolsó eredmény törlése",
    },
    "delete_confirm_title": {
        "en": "Delete result?",
        "de": "Ergebnis löschen?",
        "hu": "Törlöd az eredményt?",
    },
    "delete_confirm_message": {
        "en": "{duo}: {score} points. It will no longer count for the high scores.",
        "de": "{duo}: {score} Punkte. Es zählt dann nicht mehr für die Rekorde.",
        "hu": "{duo}: {score} pont. Ezután nem számít bele a rekordokba.",
    },
    "play_again": {"en": "▶  Play again", "de": "▶  Nochmal spielen", "hu": "▶  Új játék"},
    "menu": {"en": "Main menu", "de": "Hauptmenü", "hu": "Főmenü"},
}


def text(key: str, language: str, **values: object) -> str:
    translations = TEXTS[key]
    template = translations.get(language, translations[FALLBACK_LANGUAGE])

    return template.format(**values)


def _preferred_language_codes() -> list[str]:
    """The user's languages in order of preference, as codes like "hu-HU" or "de_DE"."""
    try:
        platform = toga.platform.current_platform
        if platform in ("iOS", "macOS"):
            return _apple_language_codes()

        if platform == "android":
            return _android_language_codes()

        if sys.platform == "win32":
            return _windows_language_codes()
    except Exception:
        pass

    return _posix_language_codes()


def _apple_language_codes() -> list[str]:
    from rubicon.objc import ObjCClass

    preferred_languages = ObjCClass("NSLocale").preferredLanguages
    return [
        str(preferred_languages.objectAtIndex(index)) for index in range(len(preferred_languages))
    ]


def _android_language_codes() -> list[str]:
    preferred_languages = android.java_class("android.os.LocaleList").getDefault()
    return [
        preferred_languages.get(index).toLanguageTag()
        for index in range(preferred_languages.size())
    ]


def _windows_language_codes() -> list[str]:
    import ctypes

    return [windows_language_code(ctypes.windll.kernel32.GetUserDefaultUILanguage())]


def windows_language_code(language_id: int) -> str:
    """The code of a Windows language ID, e.g. "hu_HU" for 0x040E; "" if it's unknown."""
    return locale.windows_locale.get(language_id, "")


def _posix_language_codes() -> list[str]:
    """Linux's (and the fallback's) languages: $LANGUAGE's list, then the locale settings."""
    codes = os.environ.get("LANGUAGE", "").split(":")
    codes.extend(os.environ.get(name, "") for name in ("LC_ALL", "LC_MESSAGES", "LANG"))
    codes.append(locale.getlocale()[0] or "")

    return [code for code in codes if code]


def detect_language() -> str:
    """The first of the phone's preferred languages that Samu speaks, else English."""
    for code in _preferred_language_codes():
        language = code.replace("_", "-").split("-")[0].lower()
        if language in LANGUAGE_NAMES:
            return language

    return FALLBACK_LANGUAGE
