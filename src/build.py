"""Rebuild ../index.html from app.html + fill.js + the blank form + pdf-lib.
Usage: python3 src/build.py /path/to/pdf-lib.min.js   (pdf-lib 1.17.1, dist/pdf-lib.min.js)"""
import base64, os, sys
here = os.path.dirname(os.path.abspath(__file__))
lib = open(sys.argv[1]).read()
fill = open(os.path.join(here, 'fill.js')).read().replace("if (typeof module !== 'undefined') module.exports = { buildSevPdf };", "")
b64 = base64.b64encode(open(os.path.join(here, 'NJEIS-020-template.pdf'), 'rb').read()).decode()
h = open(os.path.join(here, 'app.html')).read()
h = h.replace('/*PDFLIB*/', lib, 1).replace('/*FILLJS*/', fill, 1).replace('__TEMPLATE_B64__', b64, 1)
open(os.path.join(here, '..', 'index.html'), 'w').write(h)
print('wrote index.html', len(h))
