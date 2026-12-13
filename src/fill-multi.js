// Multi-row PDF fill for the NJEIS-020 form (monthly version). Needs global PDFLib.
// d = { agency, pLast, pFirst, discipline, monthYear, cLast, cFirst, mi, dob, county, childId,
//       rows: [{ serviceDate, status, type, location, start, end, total, sigPng, verified }] (max 10),
//       practSigPng, practDate }
async function buildSevPdfMulti(tplBytes, d) {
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
  const rectOf = name => {
    const r = form.getField(name).acroField.getWidgets()[0].getRectangle();
    return [r.x, r.y, r.x + r.width, r.y + r.height];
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
  try {
    const cty = form.getDropdown('County');
    if (d.county) cty.select(d.county); else cty.clear();
  } catch (e) {}

  const rows = (d.rows || []).slice(0, 10);
  const sigBoxes = [], checkBoxes = [];
  for (let i = 1; i <= 10; i++) {
    const r = rows[i - 1] || {};
    set('Service date' + i, r.serviceDate, 8);
    set('Service StatusRow' + i, r.status, 9);
    set('Service TypeRow' + i, r.type, 9);
    set('Service LocationRow' + i, r.location, 9);
    set('Start TimeRow' + i, r.start, 8);
    set('End TimeRow' + i, r.end, 8);
    set('Total TimeRow' + i, r.total, 8);
    const sigName = 'ParentCaregiver Signature Verifying Services ReceivedRow' + i;
    sigBoxes.push(rectOf(sigName));
    set(sigName, '', 9);
    checkBoxes.push(rectOf('Check Box.' + (i - 1)));
  }
  set('Practitioner Signature', '', 9);
  set('Date', d.practDate || '', 9);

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
  let zapf = null;
  for (let i = 0; i < rows.length; i++) {
    await drawSig(rows[i].sigPng, sigBoxes[i]);
    if (rows[i].verified) {
      // Same ✔ (Zapf Dingbats "4") the form shows when its box is tapped, at the form's own size/offset.
      zapf = zapf || await doc.embedFont(StandardFonts.ZapfDingbats);
      const b = checkBoxes[i];
      page.drawText('✔', { x: b[0] + 17.58, y: b[1] + 4.08, size: 14.53, font: zapf });
    }
  }
  await drawSig(d.practSigPng, [120, 306, 327, 322]);
  return await doc.save();
}
if (typeof module !== 'undefined') module.exports = { buildSevPdfMulti };
