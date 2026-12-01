import { priceStripRows } from "./price-strip.mjs";

const input = document.querySelector("#file");
const button = document.querySelector("#import");
const status = document.querySelector("#status");

Office.onReady(({ host }) => {
  if (host !== Office.HostType.Excel) {
    status.textContent = "Open this add-in in Excel.";
    return;
  }
  input.addEventListener("change", () => { button.disabled = !input.files.length; });
  button.addEventListener("click", async () => {
    button.disabled = true;
    status.textContent = "Importing…";
    try {
      const file = input.files[0];
      if (!file || file.size > 2_000_000) throw new Error("Choose a CSV smaller than 2 MB.");
      const rows = priceStripRows(await file.text());
      await Excel.run(async context => {
        const sheet = context.workbook.worksheets.add();
        const range = sheet.getRangeByIndexes(0, 0, rows.length, rows[0].length);
        // Treat strings as text to preserve timestamps, identifiers and leading zeroes.
        range.numberFormat = rows.map(row => row.map(value => typeof value === "number" ? "General" : "@"));
        range.values = rows;
        range.getRow(0).format.font.bold = true;
        sheet.activate();
        await context.sync();
      });
      status.textContent = `Imported ${rows.length - 1} rows. Follow the source export's sharing restrictions.`;
    } catch (error) {
      status.textContent = error.message;
    } finally {
      button.disabled = !input.files.length;
    }
  });
});
