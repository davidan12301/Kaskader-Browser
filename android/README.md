# Kaskader Browser for Android 2.2

This beta uses native Android views for the toolbar, tabs, dialogs and home screen. Android System WebView renders HTTPS sites. It has no JavaScript bridge to the browser controls. The wallpaper sheet is the same file used by Kaskader for Windows 2.2.

## Installation

Use Android 7.0 or later. Download the APK and check its SHA-256 value before opening it. Install only if you trust the source. Keep device security protections enabled.

Kaskader 2.2 uses its own beta ID (`com.kaskader.browser.beta22`) so the old test build and its data can stay on the phone. It does not copy the previous profile. Automated builds are signed with a temporary SDK test key, with debugging disabled. A future build signed by a different key cannot replace the installed copy. Establish persistent, private release signing before distributing production updates.

## Controls

Tap the gamepad or Gaming to switch modes. Choose Customize to set the current mode's wallpaper, choose a search engine, switch the toolbar appearance and language, and manage local browsing data. The first five bookmarks replace the default quick links. Tap the star on the home screen to add a shortcut. Tap the time to open the tools.

Use the tab count to switch pages or hold it to reopen the last closed page. The compact toolbar hides the tab strip. The full screen button in the corner and Android Back leave full screen. External keyboards support Ctrl+L, Ctrl+T, Ctrl+W, Ctrl+Shift+T, Ctrl+Shift+G, Ctrl+Shift+M, Ctrl+J, Ctrl+D, Ctrl+R and F11.

## Build and test

Open this directory in Android Studio with Java 17, Gradle 8.9, Android SDK 35 and build tools 35.0.0. Run `gradle :app:assembleRelease` for the beta APK. The workflow compiles the standalone navigation checks, verifies the signed APK and opens the app on a disposable emulator. The emulator scripts are for CI only.
