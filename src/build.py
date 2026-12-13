"""Rebuild the pages from src/.
  index.html          single-visit version (app.html + fill.js)
  multi/index.html    multi-visit version (generated multi.html + fill-multi.js)
Usage: python3 src/build.py /path/to/pdf-lib.min.js   (pdf-lib 1.17.1, dist/pdf-lib.min.js)"""
import base64, os, sys, subprocess
here = os.path.dirname(os.path.abspath(__file__)); root = os.path.join(here, '..')
lib = open(sys.argv[1]).read()
b64 = base64.b64encode(open(os.path.join(here, 'NJEIS-020-template.pdf'), 'rb').read()).decode()
strip = lambda s: s.replace("if (typeof module !== 'undefined') module.exports = { buildSevPdf };", "").replace("if (typeof module !== 'undefined') module.exports = { buildSevPdfMulti };", "")
fill = strip(open(os.path.join(here, 'fill.js')).read())
multi = strip(open(os.path.join(here, 'fill-multi.js')).read())

h = open(os.path.join(here, 'app.html')).read()
h = h.replace('/*PDFLIB*/', lib, 1).replace('/*FILLJS*/', fill, 1).replace('__TEMPLATE_B64__', b64, 1)
open(os.path.join(root, 'index.html'), 'w').write(h)

subprocess.run([sys.executable, os.path.join(here, 'make_multi.py')], check=True)
m = open(os.path.join(here, 'multi.html')).read()
m = m.replace('/*PDFLIB*/', lib, 1).replace('/*FILLMULTI*/', multi, 1).replace('__TEMPLATE_B64__', b64, 1)
os.makedirs(os.path.join(root, 'multi'), exist_ok=True)
open(os.path.join(root, 'multi', 'index.html'), 'w').write(m)
print('built index.html and multi/index.html')
