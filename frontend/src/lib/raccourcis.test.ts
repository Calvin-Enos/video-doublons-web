import { describe, expect, it } from "vitest";
import { actionDepuisTouche } from "./raccourcis";

describe("raccourcis", () => {
  it("associe les touches aux actions", () => {
    expect(actionDepuisTouche("j")).toBe("suivant");
    expect(actionDepuisTouche("k")).toBe("precedent");
    expect(actionDepuisTouche("1")).toEqual({ original: 1 });
    expect(actionDepuisTouche("?")).toBe("aide");
  });
});
