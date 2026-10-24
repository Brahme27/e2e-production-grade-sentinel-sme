/** "01234567, 40000" per line (exposure optional); commas, tabs or spaces as separators. */
export function parseBook(text: string): { numbers: string[]; exposures: Record<string, number> } {
  const numbers: string[] = [];
  const exposures: Record<string, number> = {};
  for (const line of text.split(/\r?\n/)) {
    const [rawNumber, rawExposure] = line.split(/[,\t;]+|\s{2,}/).map((s) => s.trim());
    if (!rawNumber || /company/i.test(rawNumber)) continue; // skip blanks and a CSV header
    const number = /^\d+$/.test(rawNumber) ? rawNumber.padStart(8, "0") : rawNumber.toUpperCase();
    numbers.push(number);
    const exposure = Number((rawExposure ?? "").replace(/[£,]/g, ""));
    if (rawExposure && Number.isFinite(exposure)) exposures[number] = exposure;
  }
  return { numbers, exposures };
}
