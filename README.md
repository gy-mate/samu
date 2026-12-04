# Samu

A word-describing game for two players on one phone. The player holding the phone describes a
word to the other, using **only one-syllable words**. Built with
[BeeWare](https://beeware.org/) (Briefcase + Toga) for iOS, Android, macOS, Linux and Windows,
in English, German and Hungarian.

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

## Android (emulator)

Briefcase downloads its own JDK, the Android SDK and an emulator, several GB in all. These steps
keep them on an external drive (here `/Volumes/Elements_2TB`); drop steps 1–2 to use Briefcase's
defaults in `~/Library/Caches/org.beeware.briefcase` instead.

1. Create the folders on the drive, and link the emulator's folder there (Briefcase always looks
   for emulators in `~/.android/avd`):
   ```sh
   mkdir -p /Volumes/Elements_2TB/briefcase_JDK-SDK-emulator /Volumes/Elements_2TB/gradle \
     /Volumes/Elements_2TB/android-avd ~/.android
   ln -s /Volumes/Elements_2TB/android-avd ~/.android/avd
   ```
2. In every shell you build Android in, point Briefcase and Gradle at the drive:
   ```sh
   export BRIEFCASE_HOME=/Volumes/Elements_2TB/briefcase_JDK-SDK-emulator
   export GRADLE_USER_HOME=/Volumes/Elements_2TB/gradle
   ```
3. Create the Gradle project. The first time, this installs the SDK and asks you to accept
   Google's Android SDK licenses:
   ```sh
   uv run briefcase create android
   ```
4. Build the app and start it in an emulator named `beePhone`, created on the first run:
   ```sh
   uv run briefcase run android -u -d '{"avd":"beePhone"}'
   ```
5. To publish it, sign it as Briefcase's
   [Android code signing](https://briefcase.beeware.org/en/stable/how-to/code-signing/android/)
   and [publishing](https://briefcase.beeware.org/en/stable/how-to/publishing/android/) guides
   describe, starting with `uv run briefcase package android`.

## Builds on GitHub Actions

[.github/workflows/ci.yml](.github/workflows/ci.yml) runs on every pull request and every push
to `main` (or by hand under Actions › CI › Run workflow). It checks formatting, lint and types and
runs the tests, then for each of macOS, iOS, Android, Windows and Linux (Flatpak on x86_64 and
aarch64) builds the app, runs the test suite inside it and packages it. The packages are the
run's artifacts: `Samu-macOS` (.dmg), `Samu-Android` (unsigned .aab and a debug-signed .apk),
`Samu-Windows` (.msi) and `Samu-Flatpak-x86_64` / `Samu-Flatpak-aarch64` (.flatpak). None of
them is release-signed; iOS has no artifact, as iPhone builds go through Xcode (see above).

Publishing a GitHub release attaches all these packages to it. Its tag must be the version in
`pyproject.toml` (e.g. `v1.0.0`), or the run fails before building anything. The `.debug.apk`
installs on any Android phone once it's allowed to install unknown apps; being debug-signed,
it isn't for Google Play.

On Android, the UI-flow tests are skipped: they use Toga's dummy backend, which needs Pillow, and
Pillow has no Android build yet.

## Linux Flatpak (in Docker)

Briefcase builds Flatpaks only on Linux, so [packaging/linux/Dockerfile](packaging/linux/Dockerfile)
runs it in a Debian container. Each run also runs the tests and starts the built app headless for
20 seconds. On an Apple Silicon Mac this works for arm64 only: Docker's x86_64 emulation can't
create the user namespaces flatpak-builder's sandbox needs, so get the x86_64 bundle from the
GitHub Actions run instead.

1. Start Docker, and check that its disk has about 10 GB free: `docker system df`, and
   `docker run --rm alpine:latest df -h /`.
2. Build the arm64 bundle:
   ```sh
   docker build --platform linux/arm64 -t samu-flatpak-arm64 packaging/linux
   docker run --rm --privileged --platform linux/arm64 -v "$PWD":/src:ro -v "$PWD/dist":/out \
     -v samu-flatpak-arm64:/root/.local/share/flatpak -v samu-cache-arm64:/root/.cache \
     samu-flatpak-arm64
   ```
   `--privileged` lets flatpak-builder sandbox the build. The two named volumes keep the GNOME
   runtime and the downloads for the next build.
3. On an x86_64 Linux machine, build the amd64 bundle the same way, with `amd64` in place of
   `arm64` everywhere.
4. They land in `dist/`: `Samu-<version>-aarch64.flatpak` and `Samu-<version>-x86_64.flatpak`.
   Install one on a Linux machine with Flathub set up (for the GNOME runtime), then run it:
   ```sh
   flatpak install --user Samu-<version>-x86_64.flatpak
   flatpak run hu.gymate.samu
   ```
   On Linux the app ID is `hu.gymate.samu`, as Flatpak IDs can't have a hyphen before their last
   segment.

## Windows

GitHub Actions builds the .msi (see above). To build it on a Windows 10 or 11 PC yourself:

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and Git, then clone
   this repository and open PowerShell in it.
2. Install Python and the dependencies:
   ```powershell
   uv python install 3.15
   uv sync
   ```
3. Build the app and run it:
   ```powershell
   uv run briefcase create windows
   uv run briefcase build windows
   uv run briefcase run windows
   ```
   Briefcase downloads the WiX toolset itself; Visual Studio isn't needed.
4. Package the installer, `dist\Samu-<version>.msi`:
   ```powershell
   uv run briefcase package windows
   ```
   It isn't code-signed, so SmartScreen warns on the first run: *More info › Run anyway*.

## 📜 License

This project is licensed under the _GNU General Public License v3.0_. See the
[license file](license.txt) for its full text.
