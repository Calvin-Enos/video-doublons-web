import { describe, expect, it } from "vitest";
import { mount } from "@vue/test-utils";
import CheminFichier from "./CheminFichier.vue";

describe("CheminFichier", () => {
  it("affiche le chemin complet et le bouton copier", () => {
    const wrapper = mount(CheminFichier, {
      props: {
        chemin: "/data/films/extrait.mp4",
        dossier: "/data/films",
        nom: "extrait.mp4",
      },
      global: {
        stubs: {
          Tooltip: { template: "<div><slot /></div>" },
          TooltipTrigger: { template: "<div><slot /></div>" },
          TooltipContent: { template: "<div><slot /></div>" },
        },
      },
    });
    expect(wrapper.text()).toContain("/data/films/extrait.mp4");
    expect(wrapper.find("button").attributes("aria-label")).toBe("Copier /data/films/extrait.mp4");
    expect(wrapper.find("[title]").attributes("title")).toBe("/data/films/extrait.mp4");
  });
});
