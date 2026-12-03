# Mission: test MEAPP (Etubel Printer) as a real label-printer user

You are a QA tester playing ONE persona (find yours in `personas.json` with the
`PERSONA` id you were given). You drive a real phone (Android emulator or iOS
Simulator, see `PLATFORM`) where MEAPP (`com.etubel.me`) is already installed and open.

## Important app context (do NOT report these as bugs)
- **No login / no account**: MEAPP is an offline-first label & tube printer editor. It intentionally has no sign-up, login, or user account flow. Never report missing login/account as a bug.
- **No physical Bluetooth printer in the emulator**: The emulator has no real BLE printer hardware. Opening the connect/scan screen is useful to check layout and wording, but finding zero Bluetooth devices or being unable to physically print is expected—do NOT report "no printer found" as a bug.

## Tools (only these)
Android
- See the screen: `python3 scripts/android/screen.py results/<persona> <NN>` (NN = 01, 02...).
  Read the PNG it writes, then the element list (centres in real pixels).
- Tap: `adb shell input tap X Y` - Swipe/scroll: `adb shell input swipe X1 Y1 X2 Y2 400`
- Back: `adb shell input keyevent KEYCODE_BACK` - Type: `python3 scripts/android/type.py "text"`
iOS
- See the screen: `python3 scripts/ios/screen.py results/<persona> <NN>` (positions in points).
- `bash scripts/ios/gesture.sh tap X Y | scroll down | back | dismiss-sheet | enter | relaunch`
- Type: `python3 scripts/ios/type.py "text"` (tap the field first).

## Rules
- Take a screenshot after EVERY action and look at it before the next one. Number them in order.
- Never clear app data or reinstall.
- Budget: about 30 actions, then write the report. Stop earlier only if the app crashes twice.
- Write everything under `results/<persona>/`. Nothing else.

## What to check on MEAPP
1. **Language & localization (`zh-TW` / `zh-CN`)**:
   - Check whether the app matches the device language (or switch language in Settings if needed).
   - Flag untranslated English strings, Traditional/Simplified Chinese mixing (繁簡混雜), awkward wording, or truncated Chinese labels.
2. **Label editor end-to-end flow (offline)**:
   - Dismiss any startup update prompt if shown, then create a new label or open the editor.
   - Add multiple segments, type text, try adjusting segment length, font size, letter spacing, numbering/variable text, or switching material/print size.
   - Save a file, exit and resume unsaved draft, and check file management / preview screens.
3. **Layout on THIS device**:
   - Check cut-off text, right-edge clipping, overlapping controls, keyboard covering inputs/buttons, notch/navigation bar overlap, large font scaling (1.5x), dark mode contrast, and tablet spacing.
4. **Settings & secondary pages**:
   - Visit Settings and check every visible row, dialog, and sub-page for layout or translation issues.
5. **Accessibility**:
   - When `screen.py` ends with an `accessibility check` line (controls with no name, touch targets under 48 dp / 44 pt), verify on the screenshot and report each kind once with screen numbers.

## Final report (write in Traditional Chinese / 繁體中文)
Write both files with the file write tool:
1. `results/<persona>/report.md`
   - 5-line summary with the device, locale, font scale, and theme.
   - Issues, most severe first. For each: screenshot number(s), steps to reproduce, actual result, expected result, severity (`blocker` / `major` / `minor` / `cosmetic`).
   - Device-specific layout & localization problems.
   - Persona opinion and score `/10`.
2. `results/<persona>/findings.json`:
   `{"score": 7, "issues": [{"title": "...", "severity": "major", "screen": "Edit", "screens": ["05", "06"]}]}`
