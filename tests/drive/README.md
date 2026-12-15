# Drive sync tests

Local tests for the Google Drive sync, run against `mock_drive.py`, a small fake of the Drive REST API.

1. `python3 src/build.py path/to/pdf-lib.min.js` from the repo root
2. Serve the repo root on port 8766 (`python3 -m http.server 8766`)
3. `python3 tests/drive/mock_drive.py 8780`
4. Run `t1_basic.py` … `t4_upgrade.py` from `tests/drive/` (Playwright + Chrome). `t4_upgrade.py` also needs the `main` branch's `index.html` served on port 8772.

The page reads `window.__DRIVE_TEST = { api, token }` (set by the tests) to talk to the fake Drive instead of Google.
