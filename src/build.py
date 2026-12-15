"""Rebuild index.html from src/.
  app.html      base page (shared UI: setup, children, visit form, signature pad, dialogs)
  make_multi.py turns app.html into multi.html: visits wait per agency; "Sign & make" gives one
                PDF per agency, a page per child (another page past 10 visits)
  fill-multi.js fills the NJEIS-020 form (up to 10 rows per page)
  invoice.js    builds the agency invoice (Classic): a row per child, 1 hour per visit
Usage: python3 src/build.py /path/to/pdf-lib.min.js   (pdf-lib 1.17.1, dist/pdf-lib.min.js)"""
import base64, os, sys, subprocess
here = os.path.dirname(os.path.abspath(__file__)); root = os.path.join(here, '..')
lib = open(sys.argv[1]).read()
b64 = base64.b64encode(open(os.path.join(here, 'NJEIS-020-template.pdf'), 'rb').read()).decode()
multi = open(os.path.join(here, 'fill-multi.js')).read().replace("if (typeof module !== 'undefined') module.exports = { buildSevPdfMulti };", "")
subprocess.run([sys.executable, os.path.join(here, 'make_multi.py')], check=True)
m = open(os.path.join(here, 'multi.html')).read()
inv = open(os.path.join(here, 'invoice.js')).read().replace("if (typeof module !== 'undefined') module.exports = { buildInvoicePdf };", "")
m = m.replace('/*PDFLIB*/', lib, 1).replace('/*FILLMULTI*/', multi, 1).replace('/*INVOICE*/', inv, 1).replace('__TEMPLATE_B64__', b64, 1)
open(os.path.join(root, 'index.html'), 'w').write(m)
print('built index.html')
