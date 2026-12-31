<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { Toaster, toast } from "vue-sonner";
import {
  Clapperboard, Film, FolderOpen, HardDrive, LayoutGrid, Moon, Search, Sun, Table2, Layers,
} from "lucide-vue-next";
import { motion } from "motion-v";
import CheminFichier from "@/components/CheminFichier.vue";
import BadgeCategorie from "@/components/BadgeCategorie.vue";
import ApercuSurvol from "@/components/ApercuSurvol.vue";
import LecteurVideo from "@/components/LecteurVideo.vue";
import BarreCategories from "@/components/BarreCategories.vue";
import ComboboxDossier from "@/components/ComboboxDossier.vue";
import TableauVideos from "@/components/TableauVideos.vue";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Checkbox } from "@/components/ui/checkbox";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { TooltipProvider } from "@/components/ui/tooltip";
import {
  Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle,
} from "@/components/ui/dialog";
import { api, type Video } from "@/lib/api";
import { construireGroupes, type LigneGroupe } from "@/lib/groupes";
import { cheminRelatif, formaterDate, formaterDuree, formaterNombre, formaterScore, formaterTaille, pluriel } from "@/lib/utils";
import { lancerVisite, visiteDejaVue } from "@/lib/visite";
import { actionDepuisTouche } from "@/lib/raccourcis";

const CLE_DERNIERE = "video-doublons-derniere-analyse";

const sombre = ref(false);
const racines = ref<{ chemin: string; nom: string }[]>([]);
const mode = ref<"analyse" | "comparaison">("analyse");
const dossier = ref("");
const dossierA = ref("");
const dossierB = ref("");
const internes = ref(false);
const filtreStatut = ref("tous");
const groupeActif = ref(1);
const triGroupes = ref("espace");
const toutSaufOriginal = ref(true);
const selectionLignes = ref<Record<string, boolean>>({});
const aideOuverte = ref(false);
const jobId = ref("");
const statut = ref("");
const chargement = ref(false);
const progression = ref<{ etape: string; actuel: number; total: number; fichier: string; pourcent: number; reste_secondes?: number } | null>(null);
const resultat = ref<any>(null);
const derniere = ref<any>(null);
const vue = ref<"galerie" | "tableau">("galerie");
const recherche = ref("");
const filtreDossier = ref("tous");
const filtreCategorie = ref("toutes");
const selection = ref<string[]>([]);
const conserves = ref<Record<string, string>>({});
const dialogueOuvert = ref(false);
const apercuPlan = ref<any>(null);
const rangementFait = ref(false);
const comparaison = ref<{ gauche: LigneGroupe; droite: LigneGroupe; groupeRef: string } | null>(null);
const tableau = ref<{ exporterCsv: () => void } | null>(null);

const vueGroupes = computed(() => construireGroupes(resultat.value, conserves.value));

const lignesVisibles = computed(() => {
  const q = recherche.value.trim().toLowerCase();
  const lignes: LigneGroupe[] = [];
  for (const groupe of vueGroupes.value.groupes) {
    for (const ligne of groupe.lignes) lignes.push(ligne);
  }
  for (const video of vueGroupes.value.uniques) {
    lignes.push({
      video,
      categorie: (resultat.value?.a_verifier || []).some((item: any) => item.a?.chemin === video.chemin || item.b?.chemin === video.chemin) ? "à vérifier" : "unique",
      aRanger: false,
      conserve: true,
      reference: video,
    });
  }
  return lignes.filter((ligne) => {
    if (filtreCategorie.value !== "toutes" && ligne.categorie !== filtreCategorie.value) return false;
    if (filtreDossier.value !== "tous" && ligne.video.dossier !== filtreDossier.value) return false;
    if (q && !ligne.video.chemin.toLowerCase().includes(q)) return false;
    return true;
  });
});

const groupesVisibles = computed(() => {
  const chemins = new Set(lignesVisibles.value.map((l) => l.video.chemin));
  return vueGroupes.value.groupes
    .map((groupe) => ({ ...groupe, lignes: groupe.lignes.filter((l) => chemins.has(l.video.chemin)) }))
    .filter((groupe) => groupe.lignes.length)
    .filter((groupe) => filtreStatut.value === "tous" || (resultat.value?.groupes?.[groupe.numero - 1]?.statut || "À traiter") === filtreStatut.value);
});

const uniquesVisibles = computed(() =>
  lignesVisibles.value.filter((l) => l.categorie === "unique" || l.categorie === "à vérifier").map((l) => l.video),
);

const nbARanger = computed(() =>
  vueGroupes.value.groupes.reduce((n, g) => n + g.lignes.filter((l) => l.aRanger).length, 0)
  || (resultat.value?.a_ranger || []).length,
);

const comptesCategories = computed(() => {
  const comptes: Record<string, number> = {};
  for (const groupe of vueGroupes.value.groupes) {
    for (const ligne of groupe.lignes) {
      comptes[ligne.categorie] = (comptes[ligne.categorie] || 0) + 1;
    }
  }
  for (const video of vueGroupes.value.uniques) {
    const cat = (resultat.value?.a_verifier || []).some((item: any) => item.a?.chemin === video.chemin || item.b?.chemin === video.chemin) ? "à vérifier" : "unique";
    comptes[cat] = (comptes[cat] || 0) + 1;
  }
  return comptes;
});

const groupesTraites = computed(() => resultat.value?.groupes_traites || 0);
const groupesTotal = computed(() => resultat.value?.groupes_total || resultat.value?.stats?.nb_groupes || 0);
const pourcentTraites = computed(() => groupesTotal.value ? (100 * groupesTraites.value) / groupesTotal.value : 0);

function statutGroupe(numero: number) {
  return resultat.value?.groupes?.[numero - 1]?.statut || "À traiter";
}

function filtrerCategorie(categorie: string) {
  filtreCategorie.value = categorie;
}

const groupesTries = computed(() => {
  const liste = [...groupesVisibles.value];
  if (triGroupes.value === "copies") liste.sort((a, b) => b.lignes.length - a.lignes.length);
  else if (triGroupes.value === "categorie") liste.sort((a, b) => (a.lignes[1]?.categorie || "").localeCompare(b.lignes[1]?.categorie || ""));
  else liste.sort((a, b) => b.recuperable - a.recuperable);
  return liste;
});

function racineCommune(groupe: { lignes: { video: { chemin: string } }[] }) {
  const chemins = groupe.lignes.map((l) => l.video.chemin);
  if (!chemins.length) return "";
  let prefixe = chemins[0];
  for (const chemin of chemins) {
    while (prefixe && !chemin.startsWith(prefixe)) prefixe = prefixe.slice(0, -1);
  }
  return prefixe.replace(/[\\/][^\\/]*$/, "") || prefixe;
}

function categorieDominante(groupe: { lignes: { categorie: string; conserve: boolean }[] }) {
  const comptes: Record<string, number> = {};
  for (const ligne of groupe.lignes) {
    if (ligne.conserve) continue;
    comptes[ligne.categorie] = (comptes[ligne.categorie] || 0) + 1;
  }
  return Object.entries(comptes).sort((a, b) => b[1] - a[1])[0]?.[0] || "doublon";
}

function basculerSelection(chemin: string, valeur: boolean) {
  selectionLignes.value = { ...selectionLignes.value, [chemin]: valeur };
}

function synchroniserSelection() {
  const suivant: Record<string, boolean> = {};
  for (const groupe of vueGroupes.value.groupes) {
    for (const ligne of groupe.lignes) {
      if (!ligne.conserve && toutSaufOriginal.value) suivant[ligne.video.chemin] = true;
    }
  }
  selectionLignes.value = suivant;
}

function meilleurePixels(groupe: { lignes: { video: { largeur: number; hauteur: number } }[] }) {
  return Math.max(...groupe.lignes.map((l) => l.video.largeur * l.video.hauteur));
}

function scoreDe(ligne: { video: { chemin: string } }) {
  const copie = (resultat.value?.groupes || []).flatMap((g: any) => g.copies || []).find((c: any) => c.video.chemin === ligne.video.chemin);
  return typeof copie?.score === "number" ? formaterScore(copie.score) : "—";
}

function raisonDe(ligne: { video: { chemin: string } }) {
  const copie = (resultat.value?.groupes || []).flatMap((g: any) => g.copies || []).find((c: any) => c.video.chemin === ligne.video.chemin);
  return copie?.raison || "son, images clés, durée";
}

const dossiers = computed(() => {
  const videos: Video[] = resultat.value?.type === "analyse"
    ? resultat.value.videos
    : lignesVisibles.value.map((l) => l.video);
  return [...new Set(videos.map((v) => v.dossier))].sort();
});

const listeConserves = computed(() => Object.values(conserves.value).length
  ? vueGroupes.value.groupes.map((g) => g.conserve.chemin)
  : undefined);

function basculerTheme() {
  sombre.value = !sombre.value;
  document.documentElement.classList.toggle("dark", sombre.value);
}

function memoriser() {
  if (!resultat.value || !jobId.value) return;
  localStorage.setItem(CLE_DERNIERE, JSON.stringify({ jobId: jobId.value, resultat: resultat.value }));
}

async function chargerConfig() {
  try {
    const cfg = await api.config();
    racines.value = cfg.racines || [];
    if (!dossier.value && racines.value[0]) dossier.value = racines.value[0].chemin;
  } catch (e) {
    toast.error(e instanceof Error ? e.message : "Configuration illisible");
  }
  const brut = localStorage.getItem(CLE_DERNIERE);
  if (brut) {
    try { derniere.value = JSON.parse(brut); } catch { derniere.value = null; }
  }
}

function reprendreDerniere() {
  if (!derniere.value) return;
  jobId.value = derniere.value.jobId;
  resultat.value = derniere.value.resultat;
  conserves.value = {};
}

function suivre(id: string) {
  const source = new EventSource(`/api/jobs/${id}/evenements`);
  source.addEventListener("progression", (ev) => {
    progression.value = JSON.parse((ev as MessageEvent).data);
  });
  source.addEventListener("fin", async () => {
    source.close();
    chargement.value = false;
    const job = await api.job(id);
    statut.value = job.statut;
    if (job.statut === "termine") {
      resultat.value = await api.resultat(id);
      conserves.value = {};
      synchroniserSelection();
      rangementFait.value = false;
      memoriser();
      toast.success("Analyse terminée");
    } else if (job.statut === "erreur") {
      toast.error(job.erreur || "Erreur");
    }
  });
}

async function lancer() {
  try {
    resultat.value = null;
    apercuPlan.value = null;
    comparaison.value = null;
    chargement.value = true;
    const job = mode.value === "analyse"
      ? await api.analyser(dossier.value)
      : await api.comparer(dossierA.value, dossierB.value, internes.value);
    jobId.value = job.id;
    statut.value = job.statut;
    suivre(job.id);
    toast.message("Analyse lancée");
  } catch (e) {
    chargement.value = false;
    toast.error(e instanceof Error ? e.message : "Lancement impossible");
  }
}

async function annuler() {
  if (!jobId.value) return;
  await api.annulerJob(jobId.value);
  statut.value = "annule";
  chargement.value = false;
  toast.message("Annulation demandée");
}

async function preparerRangement(chemins?: string[]) {
  if (jobId.value === "demo" && resultat.value) {
    const copies = (resultat.value.groupes || []).flatMap((g: any) => g.copies || []);
    const choisies = chemins?.length ? copies.filter((c: any) => chemins.includes(c.video.chemin)) : copies;
    apercuPlan.value = {
      nb: choisies.length,
      octets: choisies.reduce((s: number, c: any) => s + c.video.taille, 0),
      conflits: [{ source: choisies[0].video, destination_prevue: { chemin: choisies[0].video.chemin.replace("copie", "_doublons\\copie") }, destination: { chemin: choisies[0].video.chemin.replace("copie", "_doublons\\copie (2)") } }],
      conserves: (resultat.value.groupes || []).map((g: any) => g.reference),
      deplacements: choisies.slice(0, 12).map((c: any) => ({
        source: c.video,
        destination: { chemin: c.video.chemin.replace(/\\([^\\]+)$/, "\\_doublons\\$1") },
      })),
    };
    dialogueOuvert.value = true;
    return;
  }
  if (!jobId.value) return;
  try {
    apercuPlan.value = await api.apercu(jobId.value, chemins, listeConserves.value);
    dialogueOuvert.value = true;
  } catch (e) {
    toast.error(e instanceof Error ? e.message : "Rangement impossible");
  }
}

async function confirmerRangement() {
  if (!jobId.value || !apercuPlan.value) return;
  const chemins = apercuPlan.value.deplacements.map((d: any) => d.source.chemin);
  await api.ranger(jobId.value, true, chemins, listeConserves.value);
  dialogueOuvert.value = false;
  apercuPlan.value = null;
  rangementFait.value = true;
  resultat.value = await api.resultat(jobId.value);
  memoriser();
  toast.success("Fichiers rangés dans _doublons", {
    action: { label: "Annuler le rangement", onClick: () => { void annulerRangement(); } },
  });
}

async function annulerRangement() {
  if (!jobId.value) return;
  await api.annulerRangement(jobId.value);
  rangementFait.value = false;
  toast.success("Rangement annulé");
}

function garderCelleCi(ligne: LigneGroupe, referenceDefaut: string) {
  conserves.value = { ...conserves.value, [referenceDefaut]: ligne.video.chemin };
  toast.success(`Conservé : ${ligne.video.nom}`);
}

function ouvrirComparaison(ligne: LigneGroupe, groupeRef: string) {
  const autre = ligne.reference.chemin === ligne.video.chemin
    ? vueGroupes.value.groupes.flatMap((g) => g.lignes).find((l) => l.reference.chemin === ligne.video.chemin && !l.conserve)
    : vueGroupes.value.groupes.flatMap((g) => g.lignes).find((l) => l.video.chemin === ligne.reference.chemin);
  if (!autre) return;
  comparaison.value = { gauche: autre, droite: ligne, groupeRef };
}

async function ignorerGroupe(groupe: { numero: number }) {
  if (!jobId.value || jobId.value === "demo" || !resultat.value?.groupes) return;
  const cle = resultat.value.groupes[groupe.numero - 1].reference.chemin;
  resultat.value = await api.ignorer(jobId.value, cle);
}

async function retirerDuGroupe(groupe: { numero: number }, chemin: string) {
  if (!jobId.value || jobId.value === "demo" || !resultat.value?.groupes) return;
  const cle = resultat.value.groupes[groupe.numero - 1].reference.chemin;
  resultat.value = await api.retirer(jobId.value, cle, chemin);
}

function exporterRapport() {
  tableau.value?.exporterCsv();
}

function morceauxDestination(chemin: string) {
  const marque = chemin.includes("_doublons\\") ? "_doublons\\" : "_doublons/";
  const i = chemin.indexOf(marque);
  if (i < 0) return { avant: chemin, milieu: "", apres: "" };
  return { avant: chemin.slice(0, i), milieu: marque, apres: chemin.slice(i + marque.length) };
}

function meilleure(a: number, b: number, cote: "gauche" | "droite") {
  if (a === b) return false;
  return cote === "gauche" ? a > b : b > a;
}

onMounted(async () => {
  await chargerConfig();
  if (new URLSearchParams(location.search).get("demo") === "1") {
    resultat.value = await api.demo();
    jobId.value = "demo";
    synchroniserSelection();
    if (!visiteDejaVue()) lancerVisite();
  }
  window.addEventListener("keydown", surTouche);
});

function surTouche(ev: KeyboardEvent) {
  const cible = ev.target as HTMLElement | null;
  if (cible && (cible.tagName === "INPUT" || cible.tagName === "TEXTAREA" || cible.isContentEditable)) return;
  const action = actionDepuisTouche(ev.key);
  if (!action) return;
  if (action === "suivant") groupeActif.value += 1;
  if (action === "precedent") groupeActif.value = Math.max(1, groupeActif.value - 1);
  if (action === "ranger") preparerRangement();
  if (action === "ignorer") ignorerGroupe({ numero: groupeActif.value });
  if (action === "aide") aideOuverte.value = !aideOuverte.value;
  if (typeof action === "object" && "original" in action) {
    const groupe = vueGroupes.value.groupes.find((g) => g.numero === groupeActif.value);
    const ligne = groupe?.lignes[action.original - 1];
    if (groupe && ligne && resultat.value?.groupes) {
      garderCelleCi(ligne, resultat.value.groupes[groupe.numero - 1].reference.chemin);
    }
  }
  if (action === "lecture") {
    const video = document.querySelector("video");
    if (video) {
      if (video.paused) void video.play();
      else video.pause();
    }
  }
}

function rangerGroupe(groupe: { lignes: LigneGroupe[] }) {
  const chemins = groupe.lignes.filter((l) => !l.conserve && selectionLignes.value[l.video.chemin]).map((l) => l.video.chemin);
  void preparerRangement(chemins.length ? chemins : groupe.lignes.filter((l) => l.aRanger).map((l) => l.video.chemin));
}

function nbSelectionGroupe(groupe: { lignes: LigneGroupe[] }) {
  return groupe.lignes.filter((l) => !l.conserve && selectionLignes.value[l.video.chemin]).length;
}
</script>

<template>
  <TooltipProvider>
    <div class="min-h-screen overflow-x-hidden bg-[var(--surface)] text-[var(--texte-surface)]">
      <Toaster position="bottom-right" :theme="sombre ? 'dark' : 'light'" rich-colors close-button />
      <header class="border-b border-[var(--bordure-surface)] bg-[var(--surface-carte)]">
        <div class="mx-auto flex max-w-7xl items-center justify-between gap-3 px-4 py-4">
          <div>
            <h1 class="text-[28px] font-[650]">Tableau de bord</h1>
          </div>
          <div class="flex items-center gap-2">
            <Button variant="outline" size="icon" aria-label="Relancer la visite" @click="lancerVisite">?</Button>
            <Button variant="outline" size="icon" :aria-label="sombre ? 'Mode clair' : 'Mode sombre'" @click="basculerTheme">
              <Sun v-if="sombre" />
              <Moon v-else />
            </Button>
          </div>
        </div>
      </header>

      <main class="mx-auto max-w-7xl space-y-6 px-4 py-6">
        <motion.div :initial="{ opacity: 0, y: 8 }" :animate="{ opacity: 1, y: 0 }">
          <Card class="border border-[var(--bordure-surface)] bg-[var(--surface-carte)] text-[var(--texte-surface)] shadow-none">
            <CardHeader>
              <p class="sur-titre">01 / Lancer une analyse</p>
            </CardHeader>
            <CardContent class="space-y-3">
              <Tabs v-model="mode">
                <TabsList variant="line">
                  <TabsTrigger value="analyse">Analyser un dossier</TabsTrigger>
                  <TabsTrigger value="comparaison">Comparer A/B</TabsTrigger>
                </TabsList>
                <TabsContent value="analyse" class="mt-3 grid gap-2 md:grid-cols-[1fr_auto]">
                  <Input v-model="dossier" class="font-mono" aria-label="Dossier à analyser" />
                  <Button @click="lancer"><Search /> Lancer</Button>
                </TabsContent>
                <TabsContent value="comparaison" class="mt-3 grid gap-2 md:grid-cols-2">
                  <Input v-model="dossierA" class="font-mono" aria-label="Dossier A" placeholder="Dossier A, référence" />
                  <Input v-model="dossierB" class="font-mono" aria-label="Dossier B" placeholder="Dossier B" />
                  <label class="flex items-center gap-2 text-sm"><Checkbox v-model="internes" /> Doublons internes</label>
                  <Button @click="lancer">Comparer</Button>
                </TabsContent>
              </Tabs>
              <p class="text-xs text-muted-foreground">Le parallélisme est choisi automatiquement.</p>
              <p v-if="racines.length > 1" class="font-mono text-xs text-foreground">Racines autorisées : {{ racines.map((r) => r.chemin).join(" · ") }}</p>
              <div v-if="chargement || statut === 'en_cours' || statut === 'en_attente'" class="space-y-2">
                <div class="flex items-center justify-between text-sm">
                  <span>{{ progression?.etape || "en cours" }} · {{ progression?.actuel || 0 }}/{{ progression?.total || 0 }}<template v-if="progression?.reste_secondes"> · reste {{ Math.round(progression.reste_secondes) }} s</template></span>
                  <Button variant="destructive" size="sm" @click="annuler">Annuler</Button>
                </div>
                <Progress :model-value="progression?.pourcent || 0" />
                <p v-if="progression?.fichier" class="truncate font-mono text-sm" :title="progression.fichier">{{ progression.fichier }}</p>
              <ul v-if="resultat?.illisibles?.length" class="text-sm">
                <li v-for="err in resultat.illisibles" :key="err.chemin">{{ err.nom || err.chemin }} : {{ err.raison }}</li>
              </ul>
                <div class="grid gap-2 md:grid-cols-3">
                  <Skeleton class="h-16" /><Skeleton class="h-16" /><Skeleton class="h-16" />
                </div>
              </div>
            </CardContent>
          </Card>
        </motion.div>

        <Card v-if="!resultat && !chargement">
          <CardContent class="flex flex-col items-center gap-3 py-12 text-center">
            <FolderOpen class="size-10 text-[var(--ink)]" />
            <h2 class="text-lg font-medium">Aucune analyse pour le moment</h2>
            <p class="max-w-md text-sm text-muted-foreground">Indique un dossier autorisé, puis lance l’analyse. Chaque groupe montrera la vidéo conservée, puis ses doublons.</p>
            <Button v-if="derniere" variant="outline" @click="reprendreDerniere">Revoir la dernière analyse</Button>
          </CardContent>
        </Card>

        <section v-if="resultat" class="w-full space-y-2">
          <div class="grid w-full grid-cols-1 gap-2 sm:grid-cols-3">
            <Card class="gap-1 border border-[var(--bordure-surface)] bg-[var(--surface-carte)] py-2 text-[var(--texte-surface)] shadow-none" size="sm">
              <CardHeader class="flex flex-row items-center justify-between px-3 py-0">
                <CardTitle class="text-sm">Vidéos analysées</CardTitle>
                <Film class="size-4" />
              </CardHeader>
              <CardContent class="px-3 pb-1 pt-0"><p class="text-xl font-semibold leading-none">{{ formaterNombre(resultat.stats.nb_videos) }}</p></CardContent>
            </Card>
            <Card class="gap-1 border border-[var(--ink)] bg-[var(--apricot)] py-2 shadow-none" size="sm">
              <CardHeader class="flex flex-row items-center justify-between px-3 py-0">
                <CardTitle class="text-sm text-[var(--ink)]">Groupes</CardTitle>
                <Layers class="size-4 text-[var(--ink)]" />
              </CardHeader>
              <CardContent class="px-3 pb-1 pt-0"><p class="text-xl font-semibold leading-none text-[var(--ink)]">{{ formaterNombre(resultat.stats.nb_groupes) }}</p></CardContent>
            </Card>
            <Card class="gap-1 border border-[var(--ink)] bg-[var(--amber)] py-2 shadow-none" size="sm">
              <CardHeader class="flex flex-row items-center justify-between px-3 py-0">
                <CardTitle class="text-sm text-[var(--ink)]">Espace récupérable</CardTitle>
                <HardDrive class="size-4 text-[var(--ink)]" />
              </CardHeader>
              <CardContent class="px-3 pb-1 pt-0"><p class="text-xl font-semibold leading-none text-[var(--ink)]">{{ formaterTaille(resultat.stats.espace_recuperable) }}</p></CardContent>
            </Card>
          </div>
          <p class="sur-titre pt-2">02 / Résultat</p>
          <BarreCategories :comptes="comptesCategories" :actif="filtreCategorie" @filtre="filtrerCategorie" />
        </section>

        <section v-if="resultat" class="space-y-4">

          <div class="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
            <div class="flex min-w-0 flex-1 flex-col gap-2 sm:flex-row sm:items-center">
              <div class="relative min-w-48 flex-1">
                <Search class="pointer-events-none absolute top-2 left-2 size-4 text-muted-foreground" />
                <Input v-model="recherche" class="pl-8" placeholder="Recherche" aria-label="Recherche" />
              </div>
              <ComboboxDossier v-model="filtreDossier" :dossiers="dossiers" />
              <Select v-model="filtreStatut">
                <SelectTrigger class="w-full sm:w-40" aria-label="Filtrer par statut"><SelectValue placeholder="Tous les statuts" /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="tous">Tous les statuts</SelectItem>
                  <SelectItem value="À traiter">À traiter</SelectItem>
                  <SelectItem value="Rangé">Rangé</SelectItem>
                  <SelectItem value="Ignoré">Ignoré</SelectItem>
                </SelectContent>
              </Select>
              <ToggleGroup type="single" :model-value="vue" @update:model-value="(v) => { if (v === 'galerie' || v === 'tableau') vue = v; }">
                <ToggleGroupItem value="galerie" aria-label="Vue galerie"><LayoutGrid /></ToggleGroupItem>
                <ToggleGroupItem value="tableau" aria-label="Vue tableau"><Table2 /></ToggleGroupItem>
              </ToggleGroup>
            </div>
            <div class="flex flex-wrap gap-2">
              <Button data-visite="ranger" @click="preparerRangement()">Ranger les doublons ({{ formaterNombre(nbARanger) }})</Button>
              <Button variant="outline" @click="exporterRapport">Exporter en CSV</Button>
              <Button v-if="rangementFait" variant="destructive" @click="annulerRangement">Annuler le rangement</Button>
            </div>
          </div>

          <div v-if="vue === 'galerie'" class="grid gap-4 lg:grid-cols-[280px_minmax(0,1fr)]">
            <aside data-visite="groupes" class="max-h-[70vh] min-w-0 overflow-auto border border-[var(--bordure-surface)] bg-[var(--surface-carte)] p-2 text-[var(--texte-surface)]">
              <p class="sur-titre mb-2">03 / Groupes</p>
              <p class="mb-1 text-sm">{{ formaterNombre(groupesTraites) }} / {{ formaterNombre(groupesTotal) }} groupes traités</p>
              <div class="mb-2 h-2 w-full border border-[var(--bordure-surface)] bg-[var(--surface)]" role="progressbar" :aria-valuenow="groupesTraites" :aria-valuemax="groupesTotal" aria-label="Groupes traités">
                <div class="h-full bg-[var(--amber)]" :style="{ width: pourcentTraites + '%' }" />
              </div>
              <Select v-model="triGroupes">
                <SelectTrigger class="mb-2 w-full text-[var(--ink)]" aria-label="Trier les groupes"><SelectValue placeholder="Trier" /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="espace">Espace récupérable</SelectItem>
                  <SelectItem value="copies">Nombre de copies</SelectItem>
                  <SelectItem value="categorie">Catégorie</SelectItem>
                </SelectContent>
              </Select>
              <button
                v-for="groupe in groupesTries"
                :key="groupe.conserve.chemin"
                type="button"
                class="mb-1 block w-full border border-[var(--bordure-surface)] px-2 py-2 text-left text-sm"
                :class="groupeActif === groupe.numero ? 'bg-[var(--amber)] text-[var(--ink)]' : ''"
                @click="groupeActif = groupe.numero"
              >
                <span class="block">Groupe {{ groupe.numero }} · {{ pluriel(groupe.lignes.length, "vidéo") }} · {{ formaterTaille(groupe.recuperable) }}</span>
                <span class="mt-1 flex flex-wrap gap-1">
                  <span class="badge-statut inline-flex rounded-[var(--rayon-pilule)] border border-[var(--bordure-surface)] px-2 py-0.5 font-mono text-[12px] uppercase">{{ statutGroupe(groupe.numero) }}</span>
                  <BadgeCategorie :categorie="categorieDominante(groupe)" />
                </span>
              </button>
            </aside>
            <div class="min-w-0 space-y-4">
            <Card v-for="groupe in groupesVisibles.filter((g) => g.numero === groupeActif)" :key="groupe.conserve.chemin" class="min-w-0 overflow-hidden border border-[var(--bordure-surface)] bg-[var(--surface-carte)] text-[var(--texte-surface)] shadow-none">
              <CardHeader>
                <p class="sur-titre">04 / Détail</p>
                <CardTitle class="text-base">
                  Groupe {{ formaterNombre(groupe.numero) }} · {{ pluriel(groupe.lignes.length, "vidéo") }} · {{ formaterTaille(groupe.recuperable) }} récupérables
                </CardTitle>
                <p class="chemin-mono break-all text-sm">{{ racineCommune(groupe) }}</p>
                <div class="flex flex-wrap items-center gap-2">
                  <span class="badge-statut inline-flex rounded-[var(--rayon-pilule)] border border-[var(--bordure-surface)] px-2 py-0.5 font-mono text-[12px] uppercase">{{ statutGroupe(groupe.numero) }}</span>
                  <Button variant="secondary" size="sm" @click="rangerGroupe(groupe)">Ranger ce groupe ({{ formaterNombre(nbSelectionGroupe(groupe)) }})</Button>
                  <Button data-visite="ignorer" variant="outline" size="sm" @click="ignorerGroupe(groupe)">Ignorer ce groupe</Button>
                  <label class="flex min-h-6 items-center gap-2 text-sm"><Checkbox :model-value="toutSaufOriginal" @update:model-value="(v) => { toutSaufOriginal = v === true; synchroniserSelection(); }" /> Tout sauf l’original</label>
                </div>
              </CardHeader>
              <CardContent class="space-y-2">
                <article
                  v-for="ligne in groupe.lignes"
                  :key="ligne.video.chemin"
                  class="grid gap-2 border border-[var(--bordure-surface)] p-2 md:grid-cols-[auto_1fr_auto]"
                  :data-visite="ligne.conserve ? 'original' : undefined"
                  :class="ligne.conserve ? 'border-l-4 border-l-emerald-700 bg-[var(--surface)]' : ''"
                >
                  <div class="flex items-center gap-2">
                    <label class="flex size-6 items-center justify-center">
                      <input class="size-4" type="radio" :name="'original-' + groupe.numero" :checked="ligne.conserve" @change="garderCelleCi(ligne, resultat.groupes[groupe.numero - 1].reference.chemin)" />
                    </label>
                    <label v-if="!ligne.conserve" class="flex size-6 items-center justify-center">
                      <Checkbox :model-value="!!selectionLignes[ligne.video.chemin]" :aria-label="'Sélectionner ' + ligne.video.nom" @update:model-value="(v) => basculerSelection(ligne.video.chemin, v === true)" />
                    </label>
                    <BadgeCategorie :categorie="ligne.categorie" :a-ranger="ligne.aRanger" />
                  </div>
                  <div class="min-w-0">
                    <CheminFichier :chemin="ligne.video.chemin" :affiche="cheminRelatif(ligne.video.chemin, racineCommune(groupe))" :dossier="ligne.video.dossier" :nom="ligne.video.nom" />
                    <p class="text-sm">
                      <span :class="ligne.video.largeur * ligne.video.hauteur === meilleurePixels(groupe) ? 'font-medium text-emerald-800' : ''">{{ ligne.video.largeur }}×{{ ligne.video.hauteur }}</span>
                      · {{ ligne.video.codec || "codec inconnu" }}
                      · {{ formaterTaille(ligne.video.taille) }}
                      · {{ formaterDate(ligne.video.date) }}
                    </p>
                    <p v-if="!ligne.conserve" class="text-sm">Score {{ scoreDe(ligne) }} · {{ raisonDe(ligne) }}</p>
                    <div class="mt-1 flex gap-1">
                      <img v-for="n in 3" :key="n" :src="ligne.video.miniature" alt="" loading="lazy" class="h-10 w-16 object-cover" />
                    </div>
                  </div>
                  <div v-if="!ligne.conserve" class="flex flex-row items-center gap-1">
                    <Tooltip>
                      <TooltipTrigger as-child>
                        <Button variant="secondary" size="sm" @click="ouvrirComparaison(ligne, groupe.conserve.chemin)">Comparer à l’original</Button>
                      </TooltipTrigger>
                      <TooltipContent>Comparer cette copie à l’original conservé</TooltipContent>
                    </Tooltip>
                    <Tooltip>
                      <TooltipTrigger as-child>
                        <Button variant="ghost" size="sm" @click="retirerDuGroupe(groupe, ligne.video.chemin)">Retirer du groupe</Button>
                      </TooltipTrigger>
                      <TooltipContent>Retirer cette vidéo du groupe sans la ranger</TooltipContent>
                    </Tooltip>
                  </div>
                </article>
              </CardContent>
            </Card>

            <Card v-if="uniquesVisibles.length" class="border border-[var(--bordure-surface)] bg-[var(--surface-carte)] text-[var(--texte-surface)] shadow-none">
              <CardHeader><CardTitle class="text-base">Vidéos uniques · {{ pluriel(uniquesVisibles.length, "vidéo") }}</CardTitle></CardHeader>
              <CardContent class="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                <article v-for="video in uniquesVisibles.slice(0, 12)" :key="video.chemin" class="rounded-xl border p-3 shadow-sm">
                  <ApercuSurvol :miniature="video.miniature" :apercu="video.apercu" :meta-url="video.apercu_meta" :nom="video.nom" />
                  <div class="mt-2"><BadgeCategorie :categorie="(resultat.a_verifier || []).some((item: any) => item.a?.chemin === video.chemin || item.b?.chemin === video.chemin) ? 'à vérifier' : 'unique'" /></div>
                  <div class="mt-2"><CheminFichier :chemin="video.chemin" :dossier="video.dossier" :nom="video.nom" /></div>
                </article>
              </CardContent>
            </Card>
            </div>
          </div>
          <TableauVideos v-else ref="tableau" :lignes="lignesVisibles" @selection="selection = $event" @ranger="preparerRangement(selection)" />
        </section>

        <Card v-if="comparaison" class="border border-[var(--bordure-surface)] bg-[var(--surface-carte)] text-[var(--texte-surface)] shadow-none">
          <CardHeader>
            <CardTitle class="flex items-center gap-2"><Clapperboard class="size-4" /> Comparaison côte à côte</CardTitle>
          </CardHeader>
          <CardContent class="grid gap-4 md:grid-cols-2">
            <div class="flex flex-col gap-2">
              <LecteurVideo :src="comparaison.gauche.video.flux" :titre="comparaison.gauche.video.nom" :poster="comparaison.gauche.video.miniature" />
              <CheminFichier :chemin="comparaison.gauche.video.chemin" :dossier="comparaison.gauche.video.dossier" :nom="comparaison.gauche.video.nom" />
              <dl class="grid grid-cols-[7rem_1fr] gap-y-1 text-sm">
                <dt>Durée</dt><dd>{{ formaterDuree(comparaison.gauche.video.duree) }}</dd>
                <dt>Codec</dt><dd>{{ comparaison.gauche.video.codec || "—" }}</dd>
                <dt>Débit</dt>
                <dd :class="meilleure(comparaison.gauche.video.debit || 0, comparaison.droite.video.debit || 0, 'gauche') ? 'font-medium text-emerald-700' : ''">
                  {{ formaterNombre(Math.round(comparaison.gauche.video.debit || 0)) }}
                </dd>
                <dt>Date</dt><dd>{{ formaterDate(comparaison.gauche.video.date) || "—" }}</dd>
                <dt>Définition</dt>
                <dd :class="meilleure(comparaison.gauche.video.largeur * comparaison.gauche.video.hauteur, comparaison.droite.video.largeur * comparaison.droite.video.hauteur, 'gauche') ? 'font-medium text-emerald-700' : ''">
                  {{ comparaison.gauche.video.largeur }}×{{ comparaison.gauche.video.hauteur }}
                </dd>
                <dt>Poids</dt>
                <dd :class="meilleure(comparaison.droite.video.taille, comparaison.gauche.video.taille, 'gauche') ? 'font-medium text-emerald-700' : ''">
                  {{ formaterTaille(comparaison.gauche.video.taille) }}
                </dd>
              </dl>
              <Button variant="secondary" size="sm" class="self-start" @click="garderCelleCi(comparaison.gauche, comparaison.groupeRef)">Garder celle-ci</Button>
            </div>
            <div class="flex flex-col gap-2">
              <LecteurVideo :src="comparaison.droite.video.flux" :titre="comparaison.droite.video.nom" :poster="comparaison.droite.video.miniature" />
              <CheminFichier :chemin="comparaison.droite.video.chemin" :dossier="comparaison.droite.video.dossier" :nom="comparaison.droite.video.nom" />
              <dl class="grid grid-cols-[7rem_1fr] gap-y-1 text-sm">
                <dt>Durée</dt><dd>{{ formaterDuree(comparaison.droite.video.duree) }}</dd>
                <dt>Codec</dt><dd>{{ comparaison.droite.video.codec || "—" }}</dd>
                <dt>Débit</dt>
                <dd :class="meilleure(comparaison.gauche.video.debit || 0, comparaison.droite.video.debit || 0, 'droite') ? 'font-medium text-emerald-700' : ''">
                  {{ formaterNombre(Math.round(comparaison.droite.video.debit || 0)) }}
                </dd>
                <dt>Date</dt><dd>{{ formaterDate(comparaison.droite.video.date) || "—" }}</dd>
                <dt>Définition</dt>
                <dd :class="meilleure(comparaison.gauche.video.largeur * comparaison.gauche.video.hauteur, comparaison.droite.video.largeur * comparaison.droite.video.hauteur, 'droite') ? 'font-medium text-emerald-700' : ''">
                  {{ comparaison.droite.video.largeur }}×{{ comparaison.droite.video.hauteur }}
                </dd>
                <dt>Poids</dt>
                <dd :class="meilleure(comparaison.droite.video.taille, comparaison.gauche.video.taille, 'droite') ? 'font-medium text-emerald-700' : ''">
                  {{ formaterTaille(comparaison.droite.video.taille) }}
                </dd>
              </dl>
              <Button variant="secondary" size="sm" class="self-start" @click="garderCelleCi(comparaison.droite, comparaison.groupeRef)">Garder celle-ci</Button>
            </div>
          </CardContent>
        </Card>
      </main>

      <Dialog v-model:open="dialogueOuvert">
        <DialogContent class="max-h-[85vh] overflow-y-auto border border-[var(--bordure-surface)] !bg-[var(--surface-carte)] text-[var(--texte-surface)] shadow-none sm:max-w-2xl">
          <div class="bg-[var(--ink)] px-3 py-2 text-sm text-[var(--ivory)]">
            {{ formaterNombre(resultat?.groupes?.length || 0) }} groupes · {{ apercuPlan ? pluriel(apercuPlan.nb, "fichier") : "" }} · {{ apercuPlan ? formaterTaille(apercuPlan.octets) : "" }}
          </div>
          <DialogHeader>
            <DialogTitle>Confirmer le rangement</DialogTitle>
            <DialogDescription>
              {{ apercuPlan ? pluriel(apercuPlan.nb, "fichier") : "" }} · {{ apercuPlan ? formaterTaille(apercuPlan.octets) : "" }}.
              Rien n’est déplacé avant confirmation.
            </DialogDescription>
          </DialogHeader>
          <ul v-if="apercuPlan?.conflits?.length" class="space-y-2">
            <li v-for="conflit in apercuPlan.conflits" :key="conflit.source.chemin" class="rounded-lg border px-3 py-2 text-sm">
              Conflit : {{ conflit.destination_prevue.chemin }} devient {{ conflit.destination.chemin }}
            </li>
          </ul>
          <ul v-if="apercuPlan" class="space-y-2">
            <li v-for="garde in apercuPlan.conserves || []" :key="garde.chemin" class="rounded-lg border border-emerald-700 bg-emerald-50 px-3 py-2 text-sm text-emerald-950 dark:bg-emerald-950/40 dark:text-emerald-50">
              Conservé : <span class="font-mono">{{ garde.chemin }}</span>
            </li>
            <li v-for="dep in apercuPlan.deplacements" :key="dep.source.chemin" class="rounded-lg border p-2 font-mono text-sm">
              <div>{{ dep.source.chemin }}</div>
              <div>
                →
                <span>{{ morceauxDestination(dep.destination.chemin).avant }}</span>
                <mark class="rounded bg-amber-200 px-0.5 text-amber-950">{{ morceauxDestination(dep.destination.chemin).milieu }}</mark>
                <span>{{ morceauxDestination(dep.destination.chemin).apres }}</span>
              </div>
            </li>
          </ul>
          <DialogFooter>
            <Button variant="outline" @click="dialogueOuvert = false">Fermer</Button>
            <Button variant="destructive" @click="confirmerRangement">Confirmer le rangement</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
      <div v-if="aideOuverte" class="fixed bottom-4 left-4 z-50 border border-[var(--bordure-surface)] bg-[var(--surface-carte)] p-3 text-sm text-[var(--texte-surface)]">
        <p>J / K : groupe suivant ou précédent</p>
        <p>1–9 : choisir l’original</p>
        <p>R : ranger · I : ignorer · Espace : lecture · ? : cette aide</p>
      </div>
    </div>
  </TooltipProvider>
</template>
