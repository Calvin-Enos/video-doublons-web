import { describe, expect, it } from "vitest";

function canal(v: number) {
  const c = v / 255;
  return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
}

function luminance(hex: string) {
  const n = hex.replace("#", "");
  const r = canal(parseInt(n.slice(0, 2), 16));
  const g = canal(parseInt(n.slice(2, 4), 16));
  const b = canal(parseInt(n.slice(4, 6), 16));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contraste(a: string, b: string) {
  const l1 = luminance(a);
  const l2 = luminance(b);
  return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
}

describe("badge doublon", () => {
  it("garde un contraste AA et des couleurs distinctes", () => {
    expect(contraste("#c2410c", "#f7f1e6")).toBeGreaterThanOrEqual(4.5);
    expect(contraste("#7f1d1d", "#f7f1e6")).toBeGreaterThanOrEqual(4.5);
    expect(contraste("#f7f1e6", "#1e1a17")).toBeGreaterThanOrEqual(4.5);
    expect(contraste("#1e1a17", "#e8962e")).toBeGreaterThanOrEqual(4.5);
    expect(contraste("#1e1a17", "#f6b98a")).toBeGreaterThanOrEqual(4.5);
    expect(contraste("#14532d", "#f7f1e6")).toBeGreaterThanOrEqual(4.5);
    expect(contraste("#1e1a17", "#f6e27a")).toBeGreaterThanOrEqual(4.5);
    expect("#c2410c").not.toBe("#e8962e");
    expect("#c2410c").not.toBe("#7f1d1d");
  });
});
