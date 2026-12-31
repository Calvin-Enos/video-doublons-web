import { describe, expect, it } from "vitest";
import { construireGroupes, espaceRecuperable } from "./groupes";

const video = (nom: string, taille: number) => ({
  chemin: `/v/${nom}`,
  dossier: "/v",
  nom,
  taille,
  duree: 8,
  largeur: 640,
  hauteur: 360,
  codec: "h264",
  flux: "",
  miniature: "",
  apercu: "",
  apercu_meta: "",
});

describe("groupes", () => {
  it("place l'original en premier et ne compte que les doublons", () => {
    const original = video("original.mp4", 100);
    const copie = video("copie.mp4", 100);
    const unique = video("unique.mp4", 40);
    const resultat = {
      type: "analyse",
      videos: [original, copie, unique],
      groupes: [{ reference: original, membres: [original, copie] }],
      doublons: [{ video: copie, reference: original, categorie: "copie exacte", a_ranger: true }],
      extraits: [],
      a_ranger: [{ video: copie, reference: original, categorie: "copie exacte", a_ranger: true }],
    };
    const vue = construireGroupes(resultat, {});
    expect(vue.groupes[0].lignes[0].video.nom).toBe("original.mp4");
    expect(vue.groupes[0].lignes[0].categorie).toBe("conservé");
    expect(vue.uniques.map((v) => v.nom)).toEqual(["unique.mp4"]);
    expect(espaceRecuperable(vue.groupes)).toBe(100);
    const seulementGroupe = construireGroupes({
      type: "analyse",
      videos: [original, copie],
      groupes: [{ reference: original, membres: [original, copie], copies: [{ video: copie, reference: original, categorie: "copie exacte", a_ranger: true }] }],
      doublons: [],
      extraits: [],
      a_ranger: [],
    }, {});
    expect(seulementGroupe.groupes[0].recuperable).toBe(100);
  });
});
