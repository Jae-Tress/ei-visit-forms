# ei-visit-forms

A small phone web app for the NJEIS-020 Service Encounter Verification form.

- **Use it:** https://jaetress.com/ei-visit-forms/ (open it, then Share → Add to Home Screen, and always use the home screen icon)
- **How it works:** each visit is signed by the parent on the phone and waits with that agency's other visits. "Sign & make forms" for an agency gives one PDF: a page per child, and another page for a child with more than 10 visits.
- **Privacy:** the page holds no client data. Practitioner details, agencies, children, visits and forms are stored only on the phone. Use the backup in Setup to move details and the child list to a new phone.
- **Source:** `index.html` is built from `src/` with `python3 src/build.py path/to/pdf-lib.min.js` (pdf-lib 1.17.1). `/multi/` only forwards to the main page.
