/** Splits one line of CSV or tab separated text. Quoted cells may hold the separator and doubled quotes. */
export function cells(line: string, by: string): string[] {
  const out: string[] = []; let cell = "", quoted = false;
  for (let i = 0; i < line.length; i++) {
    const c = line[i];
    if (quoted) { if (c === '"' && line[i + 1] === '"') { cell += '"'; i++; } else if (c === '"') quoted = false; else cell += c; }
    else if (c === '"') quoted = true;
    else if (c === by) { out.push(cell.trim()); cell = ""; } else cell += c;
  }
  return [...out, cell.trim()];
}
const QTY = /^(qty|quantity|qnty|count|nos|pcs|pieces|units)\.?$/i, NAME = /^(part|part name|item|name|component|product|description|value|comment|designation|mpn|sku|manufacturer part( number)?|part (no|number))\.?$/i;

/** Turns a parts list exported from a spreadsheet, KiCad or EasyEDA into "2 x name" lines. Anything without a known heading is kept as it is. */
export function toLines(file: string): string[] {
  const rows = file.replace(/^\uFEFF/, "").split(/\r?\n/).filter((x) => x.trim());
  if (!rows.length) return [];
  const by = ["\t", ";", ","].map((s) => [s, rows[0].split(s).length] as const).sort((a, b) => b[1] - a[1])[0], heads = cells(rows[0], by[0]), q = heads.findIndex((h) => QTY.test(h)), names = heads.flatMap((h, i) => (NAME.test(h) ? [i] : []));
  if (by[1] < 2 || !names.length) return rows.map((r) => r.trim());
  return rows.slice(1).flatMap((r) => { const c = cells(r, by[0]), name = [...new Set(names.slice(0, 2).map((i) => c[i]).filter(Boolean))].join(" "), n = q < 0 ? 1 : parseInt(c[q], 10); return name ? [`${n > 0 ? n : 1} x ${name}`] : []; });
}
