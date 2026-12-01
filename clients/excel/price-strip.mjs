const required = ["hub", "month", "value", "unit", "source_system", "price_as_of_utc", "state", "simulated"];

export function priceStripRows(csv) {
  const rows = [];
  let row = [];
  let cell = "";
  let quoted = false;
  let closed = false;
  const input = csv.replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n");
  for (let i = 0; i <= input.length; i++) {
    const char = input[i] ?? "\n";
    if (quoted) {
      if (char === '"' && input[i + 1] === '"') {
        cell += '"';
        i++;
      } else if (char === '"') {
        quoted = false;
        closed = true;
      } else {
        cell += char;
      }
    } else if (char === "," || char === "\n") {
      row.push(cell);
      cell = "";
      closed = false;
      if (char === "\n") {
        if (row.length > 1 || row[0]) rows.push(row);
        row = [];
      }
    } else if (closed) {
      throw new Error("Invalid quoted CSV field.");
    } else if (char === '"' && !cell) {
      quoted = true;
    } else if (char === '"') {
      throw new Error("Invalid quote in CSV field.");
    } else {
      cell += char;
    }
  }
  if (quoted) throw new Error("Unclosed CSV quotation.");
  const header = rows[0];
  if (!header || new Set(header).size !== header.length || !required.every(name => header.includes(name))) {
    throw new Error("Select a Nexus price-strip CSV with its original headers.");
  }
  if (rows.length < 2 || rows.length > 721 || header.length > 64) {
    throw new Error("Expected 1 to 720 price-strip data rows.");
  }
  return rows.map((values, index) => {
    if (values.length !== header.length) throw new Error("CSV rows do not match the header.");
    return values.map((value, column) => {
      const numeric = ["value", "value_mwh"].includes(header[column]);
      if (index && numeric && /^-?\d+(?:\.\d+)?(?:e[+-]?\d+)?$/i.test(value)) {
        const number = Number(value);
        if (Number.isFinite(number) && value.replace(/e.*$/i, "").replace(/[^0-9]/g, "").length <= 15) {
          return number;
        }
      }
      return /^[\s\uFEFF]*[=+\-@]/.test(value) ? "'" + value : value;
    });
  });
}
