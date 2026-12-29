import { describe, expect, it } from "vitest";
import { cells, toLines } from "./bom";
import { inr, jsonLd, pct, plural, safeNext } from "./format";

describe("money and words", () => {
  it("groups rupees the Indian way and shows paise only when there are some", () => {
    expect(inr("124999.00")).toBe("₹1,24,999");
    expect(inr("62.10")).toBe("₹62.10");
    expect(inr(null)).toBe("₹0");
    expect(pct("18.00")).toBe("18");
    expect([plural(1, "part"), plural(1200, "part")]).toEqual(["1 part", "1,200 parts"]);
  });
});

describe("safety helpers", () => {
  it("follows only paths on this site after sign-in", () => {
    for (const bad of ["//evil.example", "/\\evil.example", "https://evil.example", "javascript:alert(1)", "", null]) expect(safeNext(bad)).toBe("/account");
    expect(safeNext("/account/orders?page=2")).toBe("/account/orders?page=2");
  });
  it("cannot break out of a script tag", () => expect(jsonLd({ name: "</script><script>x" })).not.toContain("</script>"));
});

describe("parts lists", () => {
  it("reads quoted cells", () => expect(cells('"Resistor, 1k",10,"say ""hi"""', ",")).toEqual(["Resistor, 1k", "10", 'say "hi"']));
  it("reads a spreadsheet with headings in any order", () => expect(toLines("\uFEFFQty,Item\r\n2,HC-SR04\r\n,Uno R3\r\n")).toEqual(["2 x HC-SR04", "1 x Uno R3"]));
  it("reads a KiCad export, with the value and the description", () => expect(toLines('"Reference";"Value";"Qty";"Description"\n"R1,R2";"1k";"2";"Resistor"')).toEqual(["2 x 1k Resistor"]));
  it("keeps a plain list as it is", () => expect(toLines("2 x HC-SR04\n\n 1k resistor ")).toEqual(["2 x HC-SR04", "1k resistor"]));
  it("copes with an empty file", () => expect(toLines("")).toEqual([]));
});
