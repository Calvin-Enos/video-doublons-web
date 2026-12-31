import { driver } from "driver.js";
import "driver.js/dist/driver.css";

const CLE = "video-doublons-visite";

export function visiteDejaVue(): boolean {
  return localStorage.getItem(CLE) === "1";
}

export function lancerVisite() {
  const visite = driver({
    showProgress: true,
    nextBtnText: "Suivant",
    prevBtnText: "Précédent",
    doneBtnText: "Terminer",
    overlayColor: "#1E1A17",
    steps: [
      { element: "[data-visite=groupes]", popover: { title: "Liste des groupes", description: "Chaque groupe rassemble les copies d’une même vidéo." } },
      { element: "[data-visite=original]", popover: { title: "Original conservé", description: "La vidéo en vert reste en place." } },
      { element: "[data-visite=ignorer]", popover: { title: "Score et ignorer", description: "Le score dit pourquoi deux vidéos se ressemblent. Ignorer écarte un faux positif." } },
      { element: "[data-visite=ranger]", popover: { title: "Ranger", description: "Ranger ouvre d’abord une simulation. Rien n’est déplacé avant confirmation." } },
      { popover: { title: "Rien n’est supprimé", description: "Les fichiers vont dans _doublons et peuvent être restaurés." } },
    ],
    onDestroyed: () => localStorage.setItem(CLE, "1"),
  });
  visite.drive();
}
