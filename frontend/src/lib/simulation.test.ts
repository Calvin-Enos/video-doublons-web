import { describe, expect, it } from "vitest";
import { destinationRacine, grouperSimulation, morceauxDoublons } from "./simulation";

describe("simulation", () => {
  it("range sous un seul _doublons à la racine", () => {
    const racine = "D:\\Videos\\Archives";
    const source = "D:\\Videos\\Archives\\Saison 2024\\lot 01\\copie du voyage 01.mp4";
    expect(destinationRacine(source, racine)).toBe(
      "D:\\Videos\\Archives\\_doublons\\Saison 2024\\lot 01\\copie du voyage 01.mp4",
    );
  });

  it("surligne _doublons en tête du nouveau chemin relatif", () => {
    expect(morceauxDoublons("_doublons\\Saison 2024\\lot 01\\copie.mp4")).toEqual({
      prefixe: "_doublons\\",
      reste: "Saison 2024\\lot 01\\copie.mp4",
    });
  });

  it("regroupe les déplacements et relativise les conflits", () => {
    const plan = grouperSimulation({
      dossier: { chemin: "D:\\Videos\\Archives" },
      conserves: [{ chemin: "D:\\Videos\\Archives\\original.mp4" }],
      conflits: [{
        source: { chemin: "D:\\Videos\\Archives\\lot\\copie.mp4" },
        destination_prevue: { chemin: "D:\\Videos\\Archives\\_doublons\\lot\\copie.mp4" },
        destination: { chemin: "D:\\Videos\\Archives\\_doublons\\lot\\copie (2).mp4" },
      }],
      deplacements: [{
        source: { chemin: "D:\\Videos\\Archives\\lot\\copie.mp4" },
        destination: { chemin: "D:\\Videos\\Archives\\_doublons\\lot\\copie (2).mp4" },
        conserve: { chemin: "D:\\Videos\\Archives\\original.mp4" },
        racine: { chemin: "D:\\Videos\\Archives" },
      }],
    });
    expect(plan.groupes).toHaveLength(1);
    expect(plan.groupes[0].conserveRelatif).toBe("original.mp4");
    expect(plan.groupes[0].deplacements[0].source).toBe("lot\\copie.mp4");
    expect(plan.groupes[0].deplacements[0].prefixe).toBe("_doublons\\");
    expect(plan.conflits[0].texte).toBe("_doublons\\lot\\copie.mp4 → copie (2).mp4");
  });
});
