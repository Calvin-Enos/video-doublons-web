<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { Toaster, toast } from "vue-sonner";
import { Moon, Sun, LayoutGrid, Table2, Clapperboard } from "lucide-vue-next";
import { motion } from "motion-v";
import CheminFichier from "@/components/CheminFichier.vue";
import BadgeCategorie from "@/components/BadgeCategorie.vue";
import ApercuSurvol from "@/components/ApercuSurvol.vue";
import LecteurVideo from "@/components/LecteurVideo.vue";
import GraphiqueCategories from "@/components/GraphiqueCategories.vue";
import TableauVideos from "@/components/TableauVideos.vue";
import { api, type Element, type Video } from "@/lib/api";
import { formaterDuree, formaterTaille } from "@/lib/utils";

const sombre = ref(false);
const racines = ref<{ chemin: string; nom: string }[]>([]);
const mode = ref<"analyse" | "comparaison">("analyse");
const dossier = ref("");
const dossierA = ref("");
const dossierB = ref("");
const internes = ref(false);
const ssd = ref(false);
const jobId = ref("");
const statut = ref("");
const progression = ref<{ etape: string; actuel: number; total: number; fichier: string; pourcent: number } | null>(null);
const resultat = ref<any>(null);
const vue = ref<"galerie" | "tableau">("galerie");
const recherche = ref("");
const filtreDossier = ref("");
const filtreCategorie = ref("");
const selection = ref<string[]>([]);
const apercuPlan = ref<any>(null);
const comparaison = ref<{ gauche: Video; droite: Video } | null>(null);
const tableau = ref<{ exporterCsv: () => void } | null>(null);

const elements = computed<Element[]>(() => {
  if (!resultat.value) return [];
  if (resultat.value.type === "analyse") {
    const vus = new Set<string>();
    const lignes: Element[] = [];
    for (const item of [...resultat.value.a_ranger, ...resultat.value.doublons, ...resultat.value.extraits]) {
      if (!vus.has(item.video.chemin)) {
        vus.add(item.video.chemin);
        lignes.push(item);
      }
    }
    return lignes;
  }
  return [...(resultat.value.deja || []), ...(resultat.value.a_verifier || [])];
});

const videos = computed<Video[]>(() => {
  if (!resultat.value) return [];
  if (resultat.value.type === "analyse") return resultat.value.videos;
  return [...resultat.value.seulement_a, ...resultat.value.seulement_b, ...elements.value.map((e) => e.video)];
});

const filtrees = computed(() => {
  const q = recherche.value.trim().toLowerCase();
  return elements.value.filter((e) => {
    if (filtreCategorie.value && e.categorie !== filtreCategorie.value) return false;
    if (filtreDossier.value && !e.video.dossier.includes(filtreDossier.value)) return false;
    if (q && !`${e.video.chemin} ${e.reference.chemin}`.toLowerCase().includes(q)) return false;
    return true;
  });
});

const dossiers = computed(() => [...new Set(videos.value.map((v) => v.dossier))].sort());

function basculerTheme() {
  sombre.value = !sombre.value;
  document.documentElement.classList.toggle("dark", sombre.value);
}

async function chargerConfig() {
  try {
    const cfg = await api.config();
    racines.value = cfg.racines || [];
    if (!dossier.value && racines.value[0]) dossier.value = racines.value[0].chemin;
  } catch (e) {
    toast.error(e instanceof Error ? e.message : "Configuration illisible");
  }
}

function suivre(id: string) {
  const source = new EventSource(`/api/jobs/${id}/evenements`);
  source.addEventListener("progression", (ev) => {
    progression.value = JSON.parse((ev as MessageEvent).data);
  });
  source.addEventListener("fin", async () => {
    source.close();
    const job = await api.job(id);
    statut.value = job.statut;
    if (job.statut === "termine") {
      resultat.value = await api.resultat(id);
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
    const job = mode.value === "analyse"
      ? await api.analyser(dossier.value, ssd.value)
      : await api.comparer(dossierA.value, dossierB.value, internes.value, ssd.value);
    jobId.value = job.id;
    statut.value = job.statut;
    suivre(job.id);
    toast.message("Analyse lancée");
  } catch (e) {
    toast.error(e instanceof Error ? e.message : "Lancement impossible");
  }
}

async function annuler() {
  if (!jobId.value) return;
  await api.annulerJob(jobId.value);
  statut.value = "annule";
  toast.message("Annulation demandée");
}

async function preparerRangement(chemins?: string[]) {
  if (!jobId.value) return;
  apercuPlan.value = await api.apercu(jobId.value, chemins);
}

async function confirmerRangement() {
  if (!jobId.value || !apercuPlan.value) return;
  const chemins = apercuPlan.value.deplacements.map((d: any) => d.source.chemin);
  await api.ranger(jobId.value, true, chemins);
  apercuPlan.value = null;
  resultat.value = await api.resultat(jobId.value);
  toast.success("Fichiers rangés dans _doublons");
}

async function annulerRangement() {
  if (!jobId.value) return;
  await api.annulerRangement(jobId.value);
  toast.success("Rangement annulé");
}

function garderCelleCi(element: Element) {
  const autres = elements.value
    .filter((e) => e.reference.chemin === element.reference.chemin && e.video.chemin !== element.video.chemin && e.a_ranger)
    .map((e) => e.video.chemin);
  preparerRangement(autres);
}

function garderMeilleureResolution() {
  const parRef = new Map<string, Element[]>();
  for (const e of elements.value) {
    const liste = parRef.get(e.reference.chemin) || [];
    liste.push(e);
    parRef.set(e.reference.chemin, liste);
  }
  const aRanger: string[] = [];
  for (const [ref, copies] of parRef) {
    const candidats = [
      { chemin: ref, pixels: 0 },
      ...copies.map((c) => ({ chemin: c.video.chemin, pixels: c.video.largeur * c.video.hauteur })),
    ];
    const meilleure = candidats.sort((a, b) => b.pixels - a.pixels)[0];
    for (const c of copies) {
      if (c.video.chemin !== meilleure.chemin && c.a_ranger) aRanger.push(c.video.chemin);
    }
  }
  preparerRangement(aRanger);
}

function ouvrirComparaison(element: Element) {
  comparaison.value = { gauche: element.reference, droite: element.video };
}

function exporterRapport() {
  if (tableau.value) tableau.value.exporterCsv();
  else {
    const blob = new Blob([JSON.stringify(resultat.value, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "rapport-doublons.json";
    a.click();
    URL.revokeObjectURL(url);
  }
}

onMounted(chargerConfig);
</script>

<template>
  <div class="min-h-screen">
    <Toaster position="top-right" />
    <header class="border-b border-[color:var(--trait)] bg-[color:var(--carte)]">
      <div class="mx-auto flex max-w-7xl items-center justify-between gap-3 px-4 py-4">
        <div>
          <p class="text-sm text-sky-800 dark:text-sky-200">Doublons vidéo</p>
          <h1 class="text-2xl font-semibold">Tableau de bord</h1>
        </div>
        <button type="button" class="rounded-full border border-[color:var(--trait)] p-2" :aria-label="sombre ? 'Mode clair' : 'Mode sombre'" @click="basculerTheme">
          <Sun v-if="sombre" class="h-4 w-4" />
          <Moon v-else class="h-4 w-4" />
        </button>
      </div>
    </header>

    <main class="mx-auto max-w-7xl space-y-6 px-4 py-6">
      <motion.section class="rounded-2xl border border-[color:var(--trait)] bg-[color:var(--carte)] p-4" :initial="{ opacity: 0, y: 8 }" :animate="{ opacity: 1, y: 0 }">
        <div class="mb-3 flex gap-2">
          <button type="button" class="rounded-lg px-3 py-1.5 text-sm" :class="mode === 'analyse' ? 'bg-sky-800 text-white' : 'border'" @click="mode = 'analyse'">Analyser un dossier</button>
          <button type="button" class="rounded-lg px-3 py-1.5 text-sm" :class="mode === 'comparaison' ? 'bg-sky-800 text-white' : 'border'" @click="mode = 'comparaison'">Comparer A/B</button>
        </div>
        <div v-if="mode === 'analyse'" class="grid gap-2 md:grid-cols-[1fr_auto]">
          <input v-model="dossier" class="rounded-lg border border-[color:var(--trait)] bg-transparent px-3 py-2 font-mono text-sm" aria-label="Dossier à analyser" />
          <button type="button" class="rounded-lg bg-sky-800 px-4 py-2 text-white" @click="lancer">Lancer</button>
        </div>
        <div v-else class="grid gap-2 md:grid-cols-2">
          <input v-model="dossierA" class="rounded-lg border px-3 py-2 font-mono text-sm" aria-label="Dossier A" placeholder="Dossier A, référence" />
          <input v-model="dossierB" class="rounded-lg border px-3 py-2 font-mono text-sm" aria-label="Dossier B" placeholder="Dossier B" />
          <label class="flex items-center gap-2 text-sm"><input v-model="internes" type="checkbox" /> Doublons internes</label>
          <button type="button" class="rounded-lg bg-sky-800 px-4 py-2 text-white" @click="lancer">Comparer</button>
        </div>
        <label class="mt-2 flex items-center gap-2 text-sm"><input v-model="ssd" type="checkbox" /> Mode SSD</label>
        <p v-if="racines.length" class="mt-2 text-sm text-[color:var(--muet)]">Racines : {{ racines.map((r) => r.chemin).join(" · ") }}</p>
        <div v-if="statut === 'en_cours' || statut === 'en_attente'" class="mt-3">
          <div class="mb-1 flex justify-between text-sm">
            <span>{{ progression?.etape || "en cours" }} {{ progression?.actuel || 0 }}/{{ progression?.total || 0 }}</span>
            <button type="button" class="text-amber-700" @click="annuler">Annuler</button>
          </div>
          <div class="h-2 overflow-hidden rounded bg-black/10">
            <div class="h-full bg-sky-700" :style="{ width: `${progression?.pourcent || 0}%` }" />
          </div>
          <p v-if="progression?.fichier" class="mt-1 truncate font-mono text-xs" :title="progression.fichier">{{ progression.fichier }}</p>
        </div>
      </motion.section>

      <section v-if="resultat" class="grid gap-3 md:grid-cols-4">
        <article class="rounded-2xl border border-[color:var(--trait)] bg-[color:var(--carte)] p-4">
          <p class="text-sm text-sky-800 dark:text-sky-200">Vidéos analysées</p>
          <p class="text-3xl font-semibold">{{ resultat.stats.nb_videos }}</p>
        </article>
        <article class="rounded-2xl border border-[color:var(--trait)] bg-[color:var(--carte)] p-4">
          <p class="text-sm text-sky-800 dark:text-sky-200">Groupes</p>
          <p class="text-3xl font-semibold">{{ resultat.stats.nb_groupes }}</p>
        </article>
        <article class="rounded-2xl border border-[color:var(--trait)] bg-[color:var(--carte)] p-4">
          <p class="text-sm text-sky-800 dark:text-sky-200">Espace récupérable</p>
          <p class="text-3xl font-semibold">{{ formaterTaille(resultat.stats.espace_recuperable) }}</p>
        </article>
        <article class="rounded-2xl border border-[color:var(--trait)] bg-[color:var(--carte)] p-4 md:col-span-1">
          <p class="text-sm text-sky-800 dark:text-sky-200">Par catégorie</p>
          <GraphiqueCategories :donnees="resultat.stats.par_categorie" :sombre="sombre" />
        </article>
      </section>

      <section v-if="resultat" class="space-y-3">
        <div class="flex flex-wrap items-center gap-2">
          <input v-model="recherche" class="rounded-lg border px-3 py-2" placeholder="Recherche" aria-label="Recherche" />
          <select v-model="filtreDossier" class="rounded-lg border bg-transparent px-3 py-2" aria-label="Filtrer par dossier">
            <option value="">Tous les dossiers</option>
            <option v-for="d in dossiers" :key="d" :value="d">{{ d }}</option>
          </select>
          <select v-model="filtreCategorie" class="rounded-lg border bg-transparent px-3 py-2" aria-label="Filtrer par catégorie">
            <option value="">Toutes catégories</option>
            <option>copie exacte</option>
            <option>doublon</option>
            <option>peut-être coupée</option>
            <option>extrait</option>
          </select>
          <button type="button" class="rounded-lg border p-2" aria-label="Vue galerie" @click="vue = 'galerie'"><LayoutGrid class="h-4 w-4" /></button>
          <button type="button" class="rounded-lg border p-2" aria-label="Vue tableau" @click="vue = 'tableau'"><Table2 class="h-4 w-4" /></button>
          <button type="button" class="rounded-lg border px-3 py-2 text-sm" @click="preparerRangement()">Ranger les doublons</button>
          <button type="button" class="rounded-lg border px-3 py-2 text-sm" @click="garderMeilleureResolution">Garder la meilleure résolution</button>
          <button type="button" class="rounded-lg border px-3 py-2 text-sm" @click="preparerRangement(selection)">Ranger la sélection</button>
          <button type="button" class="rounded-lg border px-3 py-2 text-sm" @click="annulerRangement">Annuler le rangement</button>
          <button type="button" class="rounded-lg border px-3 py-2 text-sm" @click="exporterRapport">Exporter</button>
        </div>

        <div v-if="vue === 'galerie'" class="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <article v-for="element in filtrees" :key="element.video.chemin" class="rounded-2xl border border-[color:var(--trait)] bg-[color:var(--carte)] p-3">
            <ApercuSurvol :miniature="element.video.miniature" :apercu="element.video.apercu" :meta-url="element.video.apercu_meta" :nom="element.video.nom" />
            <div class="mt-2 flex items-center justify-between gap-2">
              <BadgeCategorie :categorie="element.categorie" :a-ranger="element.a_ranger" />
              <span class="text-xs text-[color:var(--muet)]">{{ formaterDuree(element.video.duree) }} · {{ formaterTaille(element.video.taille) }}</span>
            </div>
            <div class="mt-2">
              <CheminFichier :chemin="element.video.chemin" :dossier="element.video.dossier" :nom="element.video.nom" />
            </div>
            <div class="mt-2 flex flex-wrap gap-2">
              <button type="button" class="rounded border px-2 py-1 text-xs" @click="ouvrirComparaison(element)">Comparer les lecteurs</button>
              <button type="button" class="rounded border px-2 py-1 text-xs" @click="garderCelleCi(element)">Garder celle-ci</button>
            </div>
          </article>
        </div>
        <TableauVideos v-else ref="tableau" :lignes="filtrees" @selection="selection = $event" />
      </section>

      <section v-if="comparaison" class="rounded-2xl border border-[color:var(--trait)] bg-[color:var(--carte)] p-4">
        <div class="mb-3 flex items-center gap-2 text-sky-800 dark:text-sky-200">
          <Clapperboard class="h-4 w-4" />
          <h2 class="font-medium">Comparaison côte à côte</h2>
        </div>
        <div class="grid gap-3 md:grid-cols-2">
          <div>
            <LecteurVideo :src="comparaison.gauche.flux" :titre="comparaison.gauche.nom" />
            <CheminFichier class="mt-2" :chemin="comparaison.gauche.chemin" :dossier="comparaison.gauche.dossier" :nom="comparaison.gauche.nom" />
            <p class="text-sm">{{ formaterDuree(comparaison.gauche.duree) }} · {{ comparaison.gauche.largeur }}x{{ comparaison.gauche.hauteur }} · {{ formaterTaille(comparaison.gauche.taille) }}</p>
          </div>
          <div>
            <LecteurVideo :src="comparaison.droite.flux" :titre="comparaison.droite.nom" />
            <CheminFichier class="mt-2" :chemin="comparaison.droite.chemin" :dossier="comparaison.droite.dossier" :nom="comparaison.droite.nom" />
            <p class="text-sm">{{ formaterDuree(comparaison.droite.duree) }} · {{ comparaison.droite.largeur }}x{{ comparaison.droite.hauteur }} · {{ formaterTaille(comparaison.droite.taille) }}</p>
          </div>
        </div>
      </section>

      <section v-if="apercuPlan" class="rounded-2xl border border-amber-300 bg-amber-50 p-4 text-amber-950 dark:bg-amber-950/30 dark:text-amber-50">
        <h2 class="font-medium">Simulation de rangement</h2>
        <p class="text-sm">{{ apercuPlan.nb }} fichier(s), {{ formaterTaille(apercuPlan.octets) }}</p>
        <ul class="mt-2 space-y-2">
          <li v-for="dep in apercuPlan.deplacements" :key="dep.source.chemin" class="grid gap-1 md:grid-cols-2">
            <CheminFichier :chemin="dep.source.chemin" :dossier="dep.source.dossier" :nom="dep.source.nom" />
            <CheminFichier :chemin="dep.destination.chemin" :dossier="dep.destination.dossier" :nom="dep.destination.nom" />
          </li>
        </ul>
        <div class="mt-3 flex gap-2">
          <button type="button" class="rounded-lg bg-amber-700 px-3 py-2 text-white" @click="confirmerRangement">Confirmer le rangement</button>
          <button type="button" class="rounded-lg border px-3 py-2" @click="apercuPlan = null">Fermer</button>
        </div>
      </section>
    </main>
  </div>
</template>
