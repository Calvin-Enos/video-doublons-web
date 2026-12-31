import { driver } from "driver.js";
import "driver.js/dist/driver.css";

const CLE = "video-doublons-visite";

export function visiteDejaVue(): boolean {
  return localStorage.getItem(CLE) === "1";
}

export function lancerVisite() {
  const visite = driver({
    showProgress: true,
    progressText: "{{current}} / {{total}}",
    nextBtnText: "Suivant",
    prevBtnText: "Précédent",
    doneBtnText: "Terminer",
    closeBtnLabel: "Fermer la visite",
    popoverClass: "visite-amber",
    overlayColor: "#1E1A17",
    overlayOpacity: 0.55,
    stagePadding: 6,
    stageRadius: 8,
    allowClose: true,
    showButtons: ["next", "previous", "close"],
    waitForElement: 1500,
    steps: [
      { element: "[data-tour=groupes]", popover: { title: "Liste des groupes", description: "Chaque groupe rassemble les copies d’une même vidéo.", side: "right", align: "start" } },
      { element: "[data-tour=original]", popover: { title: "Original conservé", description: "La vidéo marquée Original reste en place.", side: "bottom", align: "start" } },
      { element: "[data-tour=ignorer]", popover: { title: "Score et ignorer", description: "Le score dit pourquoi deux vidéos se ressemblent. Ignorer écarte un faux positif.", side: "bottom", align: "start" } },
      { element: "[data-tour=ranger]", popover: { title: "Ranger", description: "Ranger ouvre d’abord une simulation. Rien n’est déplacé avant confirmation.", side: "bottom", align: "end" } },
      { element: "[data-tour=securite]", popover: { title: "Rien n’est supprimé", description: "Les fichiers vont dans le dossier _doublons de la racine et peuvent être restaurés.", side: "top", align: "start" } },
    ],
    onPopoverRender: (popover, { driver: moteur }) => {
      if (moteur.isFirstStep()) popover.previousButton.style.display = "none";
      else popover.previousButton.style.display = "";
      if (!popover.footer.querySelector(".driver-popover-passer-btn")) {
        const passer = document.createElement("button");
        passer.type = "button";
        passer.className = "driver-popover-passer-btn";
        passer.textContent = "Passer";
        passer.addEventListener("click", () => moteur.destroy());
        popover.footer.insertBefore(passer, popover.footerButtons);
      }
    },
    onDestroyed: () => localStorage.setItem(CLE, "1"),
  });
  visite.drive();
}
