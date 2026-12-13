# ei-visit-forms

A small phone web app for filling in and signing the NJEIS-020 Service Encounter Verification form, one visit per form.

- **Use it:** https://jae-tress.github.io/ei-visit-forms/ (open in Safari, then Share, then Add to Home Screen)
- **Privacy:** the page holds no client data. Practitioner details, agencies, children and generated forms are stored only in the phone's browser storage. Use the backup in Setup to move them to a new phone.
- **Source:** `index.html` is built from `src/` (app.html, fill.js, the blank form, and pdf-lib 1.17.1) with `python3 src/build.py path/to/pdf-lib.min.js`.
