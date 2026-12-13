// Shared PDF fill logic (runs in browser and in node tests). Needs global PDFLib.
async function buildSevPdf(tplBytes, d) {
  const { PDFDocument, StandardFonts } = PDFLib;
  const doc = await PDFDocument.load(tplBytes);
  const form = doc.getForm();
  const helv = await doc.embedFont(StandardFonts.Helvetica);
  const page = doc.getPages()[0];
  const set = (name, val, size) => {
    const f = form.getTextField(name);
    f.setFontSize(size);
    f.setText(val == null ? '' : String(val));
  };
  set('Service Provider Agency Name', d.agency, 9);
  set('Practitioner Last Name', d.pLast, 9);
  set('Practitioner First Name', d.pFirst, 9);
  set('DisciplinePosition Title', d.discipline, 9);
  set('MonthYear', d.monthYear, 10);
  set('Childs Last Name', d.cLast, 9);
  set('Childs First Name', d.cFirst, 9);
  set('MI', d.mi, 9);
  set('DOB', d.dob, 8);
  set('Child ID', d.childId, 9);
  set('Service date1', d.serviceDate, 8);
  set('Service StatusRow1', d.status, 9);
  set('Service TypeRow1', d.type, 9);
  set('Service LocationRow1', d.location, 9);
  set('Start TimeRow1', d.start, 8);
  set('End TimeRow1', d.end, 8);
  set('Total TimeRow1', d.total, 8);
  set('ParentCaregiver Signature Verifying Services ReceivedRow1', '', 9);
  set('Practitioner Signature', '', 9);
  set('Date', d.practDate || '', 9);
  try {
    const cty = form.getDropdown('County');
    if (d.county) cty.select(d.county); else cty.clear();
  } catch (e) {}
  form.updateFieldAppearances(helv);
  form.flatten();

  async function drawSig(pngBytes, box) {
    if (!pngBytes) return;
    const img = await doc.embedPng(pngBytes);
    const pad = 1.5;
    const bw = box[2] - box[0] - pad * 2, bh = box[3] - box[1] - pad * 2;
    const s = Math.min(bw / img.width, bh / img.height);
    const w = img.width * s, h = img.height * s;
    page.drawImage(img, { x: box[0] + pad, y: box[1] + pad + (bh - h) / 2, width: w, height: h });
  }
  // Verification box: the same ✔ (Zapf Dingbats "4") the form shows when tapped,
  // stamped at the form's own size and position for row 1.
  if (d.verified) {
    const zapf = await doc.embedFont(StandardFonts.ZapfDingbats);
    page.drawText('\u2714', { x: 536.075 + 17.58, y: 604.145 + 4.08, size: 14.53, font: zapf });
  }
  await drawSig(d.parentSigPng, [397, 605, 534, 623]);
  await drawSig(d.practSigPng, [120, 306, 327, 322]);
  return await doc.save();
}
if (typeof module !== 'undefined') module.exports = { buildSevPdf };
