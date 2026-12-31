import { describe, expect, it } from "vitest";
import { mount } from "@vue/test-utils";
import CheminFichier from "./CheminFichier.vue";

describe("CheminFichier", () => {
  it("affiche le dossier, le nom et le chemin complet au survol", () => {
    const wrapper = mount(CheminFichier, {
      props: {
        chemin: "/data/films/extrait.mp4",
        dossier: "/data/films",
        nom: "extrait.mp4",
      },
    });
    expect(wrapper.attributes("title") || wrapper.find("[title]").attributes("title")).toBe("/data/films/extrait.mp4");
    expect(wrapper.text()).toContain("extrait.mp4");
    expect(wrapper.text()).toContain("/data/films");
  });
});
