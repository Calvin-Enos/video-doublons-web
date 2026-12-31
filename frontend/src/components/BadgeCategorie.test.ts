import { describe, expect, it } from "vitest";
import { mount } from "@vue/test-utils";
import BadgeCategorie from "./BadgeCategorie.vue";

describe("BadgeCategorie", () => {
  it("affiche la catégorie en pilule", () => {
    const wrapper = mount(BadgeCategorie, { props: { categorie: "doublon", aRanger: true } });
    expect(wrapper.text()).toContain("doublon");
    expect(wrapper.classes().join(" ")).toContain("rounded");
    expect(wrapper.classes().join(" ")).toContain("badge-doublon");
    expect(wrapper.classes().join(" ")).not.toContain("opacity");
  });
});
