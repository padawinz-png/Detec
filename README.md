# Detec

A story-driven noir detective game for Android. Rainy, dark city; hyper-realistic pixel art.
The screen is laid out bottom up as road, sidewalk, buildings, sky.

Right now the app is an empty shell with developer tools only, while the visual theme is chosen.
See `tools/concepts/` for the 10 visual concepts (`python3 tools/concepts/make_concepts.py out.png`).

## In the app

- **🐞 Debug**: tweak variables (time scale, FPS overlay, touch points, a bouncing test box),
  reset them, and check GitHub for a newer build, then download and install it.
- **💡 Suggestions**: jot down ideas while playing. **Copy all** puts a numbered list on the
  clipboard, ready to paste to Claude.

New debug variables are declared in `app/src/main/java/com/detec/game/debug/DebugVars.kt`;
the menu shows them automatically.

## Builds and updates

GitHub Actions builds an APK on every push (download it from the run's artifacts).
Every push to `main` is also published as a release tagged `build-<N>` with the APK attached.
The in-app updater compares `<N>` with the installed build number.

The repository is private, so the updater needs a GitHub token: create a
[fine-grained token](https://github.com/settings/personal-access-tokens/new) with access to
this repo only and **Contents: Read-only**, then paste it in the debug menu once.

All builds are signed with the shared `app/debug.keystore`, so updates install over each other.
It is a debug key only; a Play Store release will need its own private key.

## Build locally

Needs JDK 17+ and the Android SDK (platform 35).

    ./gradlew assembleDebug
