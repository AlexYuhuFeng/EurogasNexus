import assert from "node:assert/strict";
import test from "node:test";
import { priceStripRows } from "./price-strip.mjs";

const header = "hub,month,value,unit,source_system,price_as_of_utc,state,simulated";

test("keeps source, freshness, quoted text and numeric prices", () => {
  const rows = priceStripRows('\uFEFF' + header + '\r\nTTF,2027-01,-31.3,EUR/MWh,"Desk, ""A""",2026-11-30T15:00:00Z,fresh,False\r\n');
  assert.deepEqual(rows[1], ["TTF", "2027-01", -31.3, "EUR/MWh", 'Desk, "A"', "2026-11-30T15:00:00Z", "fresh", "False"]);
});

test("neutralizes formulas and preserves missing and high-precision prices", () => {
  const rows = priceStripRows(header + "\nTTF,2027-01,,EUR/MWh,=X(),,missing,False\nTTF,2027-02,31.123456789012345678,EUR/MWh,test,,fresh,True");
  assert.equal(rows[1][2], "");
  assert.equal(rows[1][4], "'=X()");
  assert.equal(rows[2][2], "31.123456789012345678");
});

test("rejects empty, malformed and incompatible imports", () => {
  for (const csv of [header, header + "\nTTF,other", header + '\n"unclosed', "x,y\n1,2"]) {
    assert.throws(() => priceStripRows(csv));
  }
});
