"""UI texts in English, German and Hungarian, and detection of the phone's language."""

import locale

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
        "en": "Create a duo below to start.",
        "de": "Leg unten ein Duo an, um zu starten.",
        "hu": "Lent hozz létre egy párost a kezdéshez.",
    },
    "new_duo": {"en": "New duo", "de": "Neues Duo", "hu": "Új páros"},
    "player_a": {"en": "Player A", "de": "Spieler A", "hu": "A játékos"},
    "player_b": {"en": "Player B", "de": "Spieler B", "hu": "B játékos"},
    "create_duo": {"en": "Create duo", "de": "Duo anlegen", "hu": "Páros létrehozása"},
    "names_needed": {
        "en": "Please enter two different names.",
        "de": "Bitte gib zwei verschiedene Namen ein.",
        "hu": "Adj meg két különböző nevet.",
    },
    "minutes": {"en": "Minutes per game", "de": "Minuten pro Spiel", "hu": "Perc játékonként"},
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
    "got_it_harder": {
        "en": "⬆️  Got it, make it harder",
        "de": "⬆️  Erraten, schwerer",
        "hu": "⬆️  Kitalálta, nehezebbet",
    },
    "got_it_easier": {
        "en": "⬇️  Got it, make it easier",
        "de": "⬇️  Erraten, leichter",
        "hu": "⬇️  Kitalálta, könnyebbet",
    },
    "skip": {
        "en": "⏭  Skip it (easier)",
        "de": "⏭  Überspringen (leichter)",
        "hu": "⏭  Kihagyás (könnyebb)",
    },
    "penalty": {
        "en": "❌  Long word! −1",
        "de": "❌  Langes Wort! −1",
        "hu": "❌  Hosszú szó! −1",
    },
    "end_game": {"en": "End", "de": "Ende", "hu": "Vége"},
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
        "en": "Guessed: {guessed} · Skipped: {skipped} · Long words: {penalties}",
        "de": "Erraten: {guessed} · Übersprungen: {skipped} · Lange Wörter: {penalties}",
        "hu": "Kitalálva: {guessed} · Kihagyva: {skipped} · Hosszú szavak: {penalties}",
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
    "result_deleted": {
        "en": "This result was deleted.",
        "de": "Dieses Ergebnis wurde gelöscht.",
        "hu": "Ez az eredmény törölve.",
    },
    "play_again": {"en": "▶  Play again", "de": "▶  Nochmal spielen", "hu": "▶  Új játék"},
    "menu": {"en": "Main menu", "de": "Hauptmenü", "hu": "Főmenü"},
}


def text(key: str, language: str, **values: object) -> str:
    translations = TEXTS[key]
    template = translations.get(language, translations[FALLBACK_LANGUAGE])

    return template.format(**values)


def _preferred_language_codes() -> list[str]:
    try:
        from rubicon.objc import ObjCClass

        preferred_languages = ObjCClass("NSLocale").preferredLanguages
        return [
            str(preferred_languages.objectAtIndex(index))
            for index in range(len(preferred_languages))
        ]
    except Exception:
        system_locale = locale.getlocale()[0] or ""
        return [system_locale]


def detect_language() -> str:
    """The first of the phone's preferred languages that Samu speaks, else English."""
    for code in _preferred_language_codes():
        language = code.replace("_", "-").split("-")[0].lower()
        if language in LANGUAGE_NAMES:
            return language

    return FALLBACK_LANGUAGE
