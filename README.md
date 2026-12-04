# Samu

A word-describing game for two players on one phone. The player holding the phone describes a
word to the other, using **only one-syllable words**. Built with
[BeeWare](https://beeware.org/) (Briefcase + Toga) for iOS and macOS, in English, German and
Hungarian.

## Rules

- On first launch the app asks for the two players' names and gives each of them a practice
  word, with no clock and no points.
- A guessed word gives the duo **+1** point. Every word of more than one syllable used while
  describing costs **−1** (the *Long word!* button), but the score never goes below 0.
- *Hint* shows three clever one-syllable words for the current word, for **−0.5** point (once
  per word).
- *Got it* counts the point; *Skip it* gives none. Before pressing either, the radio-like
  *Easier / Same / Harder* choice can set the next word's difficulty; it goes back to *Same*
  after each word. There are 4 levels (🔴⭕️⭕️⭕️ … 🔴🔴🔴🔴); every game starts at the normal
  level 2.
- Players take turns: A describes 2 words, then B 2, then A 4, B 4, then 5, 6, 7… each. A skip
  uses half a word of the turn. The player who starts alternates from game to game.
- One game clock: every game lasts 6 minutes, so all scores compare. By default it stops while the
  phone is passed over. ⏸ pauses the game and hides the word; leaving the app pauses it too.
- When the time is up, the word on screen can still be finished: guessing it gives **+0.5**,
  skipping it costs nothing, and either ends the game.
- Each duo has its own profile; duos are created, renamed and deleted (with all their results)
  on the Settings page. The game-over page celebrates when the score beat the duo's or all duos'
  best ever, or best of the day (a day runs from 05:00 to 05:00 local time). It names only the
  rarest of the records broken.
- A duo's latest result can be deleted, on the game-over page or later from the main menu with
  the duo selected, so it no longer counts for the high scores.

## Words

Each language has its own list of 1000 words, 250 per difficulty level, in
[src/samu/resources/words/](src/samu/resources/words/). A duo doesn't get the same word again
until it has seen every word of that language.

They're built from [data/words/](data/words/), where every word has 3 clever and 9 common
one-syllable hints, and optionally a variant shown as e.g. `gulyás(leves)`.
[tools/build_words.py](tools/build_words.py) drops hints that aren't one syllable or give the
word away, and levels the words by how common the word and its 9 common hints are
([wordfreq](https://github.com/rspeer/wordfreq) data):

```sh
uv run python tools/build_words.py
```

## Development

```sh
uv sync
uv run pytest
uv run ruff check && uv run ruff format --check && uv run ty check
uv run briefcase dev          # run from source on macOS
uv run briefcase run macOS    # build and run the macOS app bundle
uv run python tools/make_icon.py  # redraw the app icon into icons/
```

## macOS app (.dmg)

```sh
uv run briefcase build macOS
uv run briefcase package macOS --adhoc-sign
```

This writes `dist/Samu-<version>.dmg`; open it and drag Samu into Applications. The app is
ad-hoc signed (no Apple Developer ID), so on another Mac Gatekeeper blocks the first launch:
right-click Samu › Open, or allow it under System Settings › Privacy & Security.

## Installing on an iPhone

Briefcase builds the Xcode project, and `xcodebuild` signs it for the device:

```sh
uv run briefcase create iOS
uv run briefcase build iOS
xcodebuild -project build/samu/ios/xcode/Samu.xcodeproj -scheme Samu -configuration Debug \
  -destination id=<device-udid> -allowProvisioningUpdates DEVELOPMENT_TEAM=<team-id> \
  -derivedDataPath build/ios-device build
xcrun devicectl device install app --device <device-udid> \
  build/ios-device/Build/Products/Debug-iphoneos/Samu.app
```

`xcrun devicectl list devices` shows the device's UDID. Your Apple ID must be signed in under
Xcode › Settings › Accounts. With a free developer account, trust the developer under
Settings › General › VPN & Device Management on the phone; the install then works for 7 days.

## 📜 License

This project is licensed under the _GNU General Public License v3.0_. See the
[license file](license.txt) for its full text.
