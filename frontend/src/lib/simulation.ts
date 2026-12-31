import { cheminRelatif, separateurChemin } from "@/lib/utils";

export type CheminPlan = { chemin: string; nom?: string; dossier?: string };

export type DeplacementPlan = {
  source: CheminPlan;
  destination: CheminPlan;
  conserve?: CheminPlan | string;
  racine?: CheminPlan | string;
  conflit?: boolean;
};

export type ConflitPlan = {
  source: CheminPlan;
  destination_prevue: CheminPlan;
  destination: CheminPlan;
  racine?: CheminPlan | string;
};

export type PlanRangement = {
  dossier?: CheminPlan | string;
  deplacements: DeplacementPlan[];
  conserves?: Array<CheminPlan | string>;
  conflits?: ConflitPlan[];
  nb_conflits?: number;
};

export type GroupeSimulation = {
  cle: string;
  racine: string;
  conserveRelatif: string;
  deplacements: { source: string; destination: string; prefixe: string; reste: string }[];
};

function texte(valeur: CheminPlan | string | undefined): string {
  if (!valeur) return "";
  return typeof valeur === "string" ? valeur : valeur.chemin;
}

export function racineCommune(chemins: string[]): string {
  if (!chemins.length) return "";
  let prefixe = chemins[0];
  for (const chemin of chemins) {
    while (prefixe && !chemin.startsWith(prefixe)) prefixe = prefixe.slice(0, -1);
  }
  return prefixe.replace(/[\\/][^\\/]*$/, "") || prefixe;
}

export function destinationRacine(chemin: string, racine: string): string {
  const relatif = cheminRelatif(chemin, racine);
  const sep = separateurChemin(racine || chemin);
  return `${racine.replace(/[\\/]$/, "")}${sep}_doublons${sep}${relatif}`;
}

export function morceauxDoublons(relatif: string): { prefixe: string; reste: string } {
  const marque = relatif.startsWith("_doublons\\") ? "_doublons\\" : relatif.startsWith("_doublons/") ? "_doublons/" : "";
  if (!marque) return { prefixe: "", reste: relatif };
  return { prefixe: marque, reste: relatif.slice(marque.length) };
}

export function conflitRelatif(conflit: ConflitPlan, racine: string): string {
  const prevue = cheminRelatif(texte(conflit.destination_prevue), racine);
  const nouveau = texte(conflit.destination).split(/[/\\]/).pop() || texte(conflit.destination);
  return `${prevue} → ${nouveau}`;
}

export function grouperSimulation(plan: PlanRangement | null): {
  racine: string;
  groupes: GroupeSimulation[];
  conflits: { texte: string }[];
} {
  if (!plan) return { racine: "", groupes: [], conflits: [] };
  const racinePlan = texte(plan.dossier);
  const groupes = new Map<string, DeplacementPlan[]>();
  for (const dep of plan.deplacements || []) {
    const cle = texte(dep.conserve) || "sans-original";
    if (!groupes.has(cle)) groupes.set(cle, []);
    groupes.get(cle)!.push(dep);
  }
  const sortie: GroupeSimulation[] = [];
  for (const [cle, deps] of groupes) {
    const racine = texte(deps[0]?.racine) || racinePlan || racineCommune([cle, ...deps.map((d) => texte(d.source))]);
    sortie.push({
      cle,
      racine,
      conserveRelatif: cheminRelatif(cle, racine),
      deplacements: deps.map((dep) => {
        const racineDep = texte(dep.racine) || racine;
        const destination = cheminRelatif(texte(dep.destination), racineDep);
        const morceaux = morceauxDoublons(destination);
        return {
          source: cheminRelatif(texte(dep.source), racineDep),
          destination,
          prefixe: morceaux.prefixe,
          reste: morceaux.reste,
        };
      }),
    });
  }
  const conflits = (plan.conflits || []).map((conflit) => ({
    texte: conflitRelatif(conflit, texte(conflit.racine) || racinePlan),
  }));
  return { racine: racinePlan, groupes: sortie, conflits };
}

export function planDemo(resultat: any, chemins?: string[]): PlanRangement {
  const brut = resultat?.dossier;
  const racine = (typeof brut === "string" ? brut : brut?.chemin) || racineCommune((resultat?.videos || []).map((v: any) => v.chemin));
  const copies = (resultat?.groupes || []).flatMap((g: any) =>
    (g.copies || []).map((c: any) => ({ ...c, reference: g.reference })),
  );
  const choisies = chemins?.length ? copies.filter((c: any) => chemins.includes(c.video.chemin)) : copies;
  const deplacements = choisies.map((c: any, index: number) => {
    const destination = destinationRacine(c.video.chemin, racine);
    const conflit = index === 0;
    const finale = conflit
      ? destination.replace(/(\.[^./\\]+)$/, " (2)$1")
      : destination;
    return {
      source: c.video,
      destination: { chemin: finale, nom: finale.split(/[/\\]/).pop(), dossier: finale.replace(/[\\/][^\\/]+$/, "") },
      conserve: c.reference || c.video,
      racine: { chemin: racine },
      conflit,
      destination_prevue: { chemin: destination },
    };
  });
  const conflits = deplacements.filter((d: any) => d.conflit).map((d: any) => ({
    source: d.source,
    destination_prevue: d.destination_prevue,
    destination: d.destination,
    racine: d.racine,
  }));
  return {
    dossier: { chemin: racine },
    nb: deplacements.length,
    octets: choisies.reduce((s: number, c: any) => s + c.video.taille, 0),
    conflits,
    nb_conflits: conflits.length,
    conserves: (resultat?.groupes || []).map((g: any) => g.reference),
    deplacements,
  } as PlanRangement;
}
