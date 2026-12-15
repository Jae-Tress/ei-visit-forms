// Invoice PDF (agency's own form, rebuilt cleanly). Needs global PDFLib.
// d = { name, addr1, addr2, phone, rows: [{ child, dates, hours, amount }], totalHours, totalAmount }
// amount / totalAmount are display strings ("$140.00"); dates is e.g. "12/5, 12/7, 12/8".
async function buildInvoicePdf(d) {
  const { PDFDocument, StandardFonts, rgb } = PDFLib;
  const doc = await PDFDocument.create();
  const font = await doc.embedFont(StandardFonts.Helvetica);
  const bold = await doc.embedFont(StandardFonts.HelveticaBold);
  const ink = rgb(0.1, 0.1, 0.1), line = rgb(0.25, 0.25, 0.25), shade = rgb(0.91, 0.92, 0.93);

  const W = 612, H = 792, L = 54, R = 558;
  const cols = [ { t: "CHILD'S NAME", w: 160, a: 'l' }, { t: 'DATE', w: 210, a: 'l' }, { t: 'HOURS', w: 54, a: 'c' }, { t: 'AMOUNT', w: 80, a: 'r' } ];
  const xs = [L]; cols.forEach(c => xs.push(xs[xs.length - 1] + c.w));
  const FS = 10, PAD = 6, LH = 12.5, MINROW = 21, HEADROW = 22, BOTTOM = 60;

  const textW = (s, f, size) => f.widthOfTextAtSize(s, size);
  function wrap(s, width, f, size) {
    const words = String(s || '').split(' '), out = []; let cur = '';
    for (const w of words) {
      const t = cur ? cur + ' ' + w : w;
      if (textW(t, f, size) <= width || !cur) cur = t; else { out.push(cur); cur = w; }
    }
    if (cur) out.push(cur);
    return out.length ? out : [''];
  }
  function cellText(page, s, i, yTop, h, f, size, align) {
    const lines = wrap(s, cols[i].w - PAD * 2, f, size);
    const blockH = lines.length * LH;
    let y = yTop - (h - blockH) / 2 - LH + 3;
    for (const ln of lines) {
      const tw = textW(ln, f, size);
      const x = align === 'c' ? xs[i] + (cols[i].w - tw) / 2 : align === 'r' ? xs[i + 1] - PAD - tw : xs[i] + PAD;
      page.drawText(ln, { x, y, size, font: f, color: ink });
      y -= LH;
    }
  }
  function rowLine(page, y) { page.drawLine({ start: { x: L, y }, end: { x: R, y }, thickness: 0.6, color: line }); }
  function colLines(page, yTop, yBot) {
    xs.forEach((x, i) => page.drawLine({ start: { x, y: yTop }, end: { x, y: yBot }, thickness: (i === 0 || i === xs.length - 1) ? 1 : 0.6, color: line }));
  }

  // page header: title + practitioner block, then the table header row. Returns y below it.
  function newPage() {
    const page = doc.addPage([W, H]);
    const title = 'INVOICE';
    page.drawText(title, { x: (W - textW(title, bold, 18)) / 2, y: H - 72, size: 18, font: bold, color: ink });
    const fields = [['Name:', d.name], ['Address:', d.addr1], ['', d.addr2], ['Phone #:', d.phone]];
    let y = H - 118;
    for (const [lab, val] of fields) {
      if (lab) page.drawText(lab, { x: 150, y, size: 11.5, font: bold, color: ink });
      page.drawLine({ start: { x: 214, y: y - 3 }, end: { x: 462, y: y - 3 }, thickness: 0.6, color: line });
      if (val) page.drawText(String(val), { x: 218, y, size: 11, font, color: ink });
      y -= 24;
    }
    const top = y - 18;
    page.drawRectangle({ x: L, y: top - HEADROW, width: R - L, height: HEADROW, color: shade });
    cols.forEach((c, i) => cellText(page, c.t, i, top, HEADROW, bold, 10, 'c'));
    rowLine(page, top);
    return { page, top, y: top - HEADROW };
  }

  const rows = d.rows.map(r => {
    const lines = wrap(r.dates, cols[1].w - PAD * 2, font, FS).length;
    return { ...r, h: Math.max(MINROW, lines * LH + 8) };
  });

  let cur = newPage(), i = 0;
  const pages = [cur];
  while (true) {
    // rows that still need a home
    if (i < rows.length) {
      const r = rows[i];
      const needTotal = i === rows.length - 1 ? MINROW : 0;
      if (cur.y - r.h - needTotal < BOTTOM) { cur = newPage(); pages.push(cur); continue; }
      rowLine(cur.page, cur.y);
      cellText(cur.page, r.child, 0, cur.y, r.h, font, FS, 'l');
      cellText(cur.page, r.dates, 1, cur.y, r.h, font, FS, 'l');
      cellText(cur.page, String(r.hours), 2, cur.y, r.h, font, FS, 'c');
      cellText(cur.page, r.amount, 3, cur.y, r.h, font, FS, 'r');
      cur.y -= r.h; i++;
      continue;
    }
    // blank rows to the bottom like the paper form, leaving room for the total row
    while (cur.y - MINROW - MINROW >= BOTTOM) { rowLine(cur.page, cur.y); cur.y -= MINROW; }
    break;
  }
  // total row on the last page
  rowLine(cur.page, cur.y);
  cur.page.drawRectangle({ x: L, y: cur.y - MINROW, width: R - L, height: MINROW, color: shade });
  cellText(cur.page, 'Total Amount Due', 0, cur.y, MINROW, bold, FS, 'l');
  cellText(cur.page, String(d.totalHours), 2, cur.y, MINROW, bold, FS, 'c');
  cellText(cur.page, d.totalAmount, 3, cur.y, MINROW, bold, FS, 'r');
  cur.y -= MINROW;
  rowLine(cur.page, cur.y);
  // outer/column lines for each page's table; close earlier pages at their last row
  for (const p of pages) {
    const yBot = p === cur ? cur.y : p.y;
    if (p !== cur) rowLine(p.page, p.y);
    colLines(p.page, p.top, yBot);
    // thicker outer frame
    p.page.drawRectangle({ x: L, y: yBot, width: R - L, height: p.top - yBot, borderColor: line, borderWidth: 1 });
  }
  if (pages.length > 1) pages.forEach((p, n) => {
    const t = 'Page ' + (n + 1) + ' of ' + pages.length;
    p.page.drawText(t, { x: R - textW(t, font, 9), y: 36, size: 9, font, color: rgb(0.4, 0.4, 0.4) });
  });
  return await doc.save();
}
if (typeof module !== 'undefined') module.exports = { buildInvoicePdf };
