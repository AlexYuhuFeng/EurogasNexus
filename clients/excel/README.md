# Eurogas Nexus Excel task pane

The add-in imports an exported monthly price strip into a new Excel worksheet.
Nexus already provides the governed CSV export and a separate
[Power Query refresh workflow](../../docs/sdk/POWER_QUERY.md). This task pane
uses the exported file and needs no API key in Excel. Review the original
file's export restrictions before importing or sharing its contents.

For a local trial, serve this directory from a trusted HTTPS development
server at port 3000. For example, with Caddy installed run
`caddy file-server --domain localhost:3000 --root clients/excel` from the repo
root and trust the development certificate through your normal developer
certificate process. Confirm that `https://localhost:3000/taskpane.html`
loads. If the deployment URL changes, edit SourceLocation in manifest.xml.

Sideload manifest.xml in Excel using the organization's Office add-in test
procedure. Export a price strip from Nexus as CSV, open the task pane, select
the file, and choose Import. Verify the new sheet includes quote, unit,
as-of, source and simulation columns. Repeat with a changed strip to create
a comparison in another worksheet. Regular prices become numbers. Prices
exceeding Excel's precision, timestamps and identifiers remain text.

Run `node --test clients/excel/price-strip.test.mjs`. The local test
covers conversion, formula-like input, missing values and malformed data.
An actual Excel host sideload needs separate verification.
