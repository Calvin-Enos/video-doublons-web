<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { toast } from "vue-sonner";
import { Upload } from "lucide-vue-next";
import ComboboxDossier from "@/components/ComboboxDossier.vue";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Progress } from "@/components/ui/progress";
import { formaterNombre, formaterTaille } from "@/lib/utils";
import {
  TAILLE_MORCEAU,
  lignesDepuisFichiers,
  lireEntree,
  majProgression,
  totalFile,
  type LigneImport,
} from "@/lib/importVideos";

const props = defineProps<{ racines: { chemin: string; nom: string }[] }>();
const emit = defineEmits<{ analyse: [dossier: string] }>();

const racine = ref("");
const urls = ref("");
const analyseApres = ref(true);
const file = ref<LigneImport[]>([]);
const dossierImport = ref("");
const overlay = ref(false);
const inputFichiers = ref<HTMLInputElement | null>(null);
const inputDossier = ref<HTMLInputElement | null>(null);
const annulations = new Map<string, boolean>();

const totaux = computed(() => totalFile(file.value));
const enCours = computed(() => file.value.some((l) => l.statut === "en_cours" || l.statut === "en_attente"));
const urlsVides = computed(() => !urls.value.split(/\n/).some((u) => u.trim()));
const dossierImportAffiche = computed(() => {
  const dossier = (dossierImport.value || cheminImportPrevu()).replace(/[\\/]?$/, "");
  const sep = (racine.value || dossier).includes("\\") ? "\\" : "/";
  return dossier ? `${dossier}${sep}` : "";
});

function cheminImportPrevu() {
  const base = (racine.value || props.racines[0]?.chemin || "").replace(/[\\/]$/, "");
  if (!base) return "";
  const maintenant = new Date();
  const jour = [
    maintenant.getFullYear(),
    String(maintenant.getMonth() + 1).padStart(2, "0"),
    String(maintenant.getDate()).padStart(2, "0"),
  ].join("-");
  const sep = base.includes("\\") ? "\\" : "/";
  return `${base}${sep}imports${sep}${jour}`;
}

function ouvrirFichiers() {
  inputFichiers.value?.click();
}

function surToucheZone(ev: KeyboardEvent) {
  if (ev.key === "Enter" || ev.key === " ") {
    ev.preventDefault();
    ouvrirFichiers();
  }
}

function maj(id: string, patch: Partial<LigneImport>) {
  file.value = file.value.map((l) => (l.id === id ? { ...l, ...patch } : l));
}

async function envoyerFichier(ligne: LigneImport) {
  if (!ligne.fichier) return;
  annulations.set(ligne.id, false);
  maj(ligne.id, { statut: "en_cours", erreur: "" });
  const creation = await fetch("/api/imports", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      nom: ligne.fichier.name,
      taille: ligne.fichier.size,
      racine: racine.value || props.racines[0]?.chemin,
      relatif: ligne.relatif || "",
    }),
  });
  if (!creation.ok) throw new Error((await creation.json()).detail || "import refusé");
  const session = await creation.json();
  maj(ligne.id, { importId: session.id });
  dossierImport.value = session.dossier.chemin;
  let offset = 0;
  let precedent = performance.now();
  while (offset < ligne.fichier.size) {
    if (annulations.get(ligne.id)) {
      await fetch(`/api/imports/${session.id}`, { method: "DELETE" });
      maj(ligne.id, { statut: "annule" });
      return;
    }
    const morceau = ligne.fichier.slice(offset, offset + (session.morceau || TAILLE_MORCEAU));
    const envoi = await fetch(`/api/imports/${session.id}`, {
      method: "PATCH",
      headers: { "Upload-Offset": String(offset), "Content-Type": "application/octet-stream" },
      body: morceau,
    });
    if (envoi.status === 409) {
      const etat = await fetch(`/api/imports/${session.id}`).then((r) => r.json());
      offset = etat.offset;
      continue;
    }
    if (!envoi.ok) throw new Error((await envoi.json()).detail || "envoi interrompu");
    const data = await envoi.json();
    offset = data.offset;
    const maintenant = performance.now();
    const courant = file.value.find((l) => l.id === ligne.id) || ligne;
    maj(ligne.id, majProgression(courant, offset, maintenant, precedent));
    precedent = maintenant;
  }
  const fin = await fetch(`/api/imports/${session.id}/terminer`, { method: "POST" });
  if (!fin.ok) throw new Error((await fin.json()).detail || "fichier refusé");
  const data = await fin.json();
  dossierImport.value = data.dossier.chemin;
  maj(ligne.id, { statut: "termine", recu: ligne.fichier.size });
}

async function lancerFile(lignes: LigneImport[]) {
  file.value = [...file.value, ...lignes];
  for (const ligne of lignes) {
    try {
      await envoyerFichier(ligne);
    } catch (e) {
      maj(ligne.id, { statut: "erreur", erreur: e instanceof Error ? e.message : "erreur" });
    }
  }
  await terminerLot();
}

async function importerUrls() {
  const liste = urls.value.split(/\n/).map((u) => u.trim()).filter(Boolean);
  if (!liste.length) return;
  const lignes: LigneImport[] = liste.map((url, index) => ({
    id: `url-${Date.now()}-${index}`,
    nom: url,
    taille: 0,
    recu: 0,
    debit: 0,
    statut: "en_cours",
    url,
  }));
  file.value = [...file.value, ...lignes];
  const rep = await fetch("/api/imports/url", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ urls: liste, racine: racine.value || props.racines[0]?.chemin }),
  });
  if (!rep.ok) {
    const detail = (await rep.json()).detail || "URL refusée";
    for (const ligne of lignes) maj(ligne.id, { statut: "erreur", erreur: String(detail) });
    toast.error(String(detail));
    return;
  }
  const job = await rep.json();
  await new Promise<void>((resolve) => {
    const source = new EventSource(`/api/imports/url/${job.id}/evenements`);
    source.addEventListener("progression", (ev) => {
      const data = JSON.parse((ev as MessageEvent).data);
      const ligne = lignes[data.fichier - 1];
      if (!ligne) return;
      maj(ligne.id, { nom: data.nom || ligne.nom, taille: data.total || ligne.taille, recu: data.actuel, statut: "en_cours" });
    });
    source.addEventListener("fin", (ev) => {
      const data = JSON.parse((ev as MessageEvent).data);
      source.close();
      if (data.statut === "termine") {
        for (const ligne of lignes) maj(ligne.id, { statut: "termine", recu: file.value.find((l) => l.id === ligne.id)?.taille || ligne.taille });
        if (data.fichiers?.[0]?.dossier) dossierImport.value = data.fichiers[0].dossier;
      } else {
        for (const ligne of lignes) maj(ligne.id, { statut: "erreur", erreur: data.erreur || "échec" });
      }
      resolve();
    });
    source.onerror = () => {
      source.close();
      resolve();
    };
  });
  await terminerLot();
}

async function terminerLot() {
  const total = totalFile(file.value);
  if (!total.total) return;
  if (file.value.some((l) => l.statut === "en_cours" || l.statut === "en_attente")) return;
  toast.success(`Import terminé : ${formaterNombre(total.termines)} / ${formaterNombre(total.total)}`);
  if (analyseApres.value && total.termines && dossierImport.value) emit("analyse", dossierImport.value);
}

function ajouterFichiers(liste: FileList | File[], relatifs?: string[]) {
  const items = [...liste].map((file, i) => ({
    file,
    relatif: relatifs?.[i] || (file as File & { webkitRelativePath?: string }).webkitRelativePath || file.name,
  }));
  void lancerFile(lignesDepuisFichiers(items));
}

async function deposer(ev: DragEvent) {
  ev.preventDefault();
  overlay.value = false;
  const items = [...(ev.dataTransfer?.items || [])];
  const fichiers: { file: File; relatif: string }[] = [];
  for (const item of items) {
    const entry = item.webkitGetAsEntry?.();
    if (entry) fichiers.push(...await lireEntree(entry));
    else if (item.kind === "file") {
      const file = item.getAsFile();
      if (file) fichiers.push({ file, relatif: file.name });
    }
  }
  if (fichiers.length) void lancerFile(lignesDepuisFichiers(fichiers));
}

function survol(ev: DragEvent) {
  ev.preventDefault();
  overlay.value = true;
}

function quitter(ev: DragEvent) {
  if (ev.relatedTarget) return;
  overlay.value = false;
}

async function annuler(ligne: LigneImport) {
  annulations.set(ligne.id, true);
  if (ligne.importId) await fetch(`/api/imports/${ligne.importId}`, { method: "DELETE" });
  maj(ligne.id, { statut: "annule" });
}

async function reessayer(ligne: LigneImport) {
  maj(ligne.id, { statut: "en_attente", recu: 0, erreur: "" });
  try {
    if (ligne.url) {
      urls.value = ligne.url;
      await importerUrls();
    } else {
      await envoyerFichier(ligne);
      await terminerLot();
    }
  } catch (e) {
    maj(ligne.id, { statut: "erreur", erreur: e instanceof Error ? e.message : "erreur" });
  }
}

watch(() => props.racines, (liste) => {
  if (!racine.value && liste[0]) racine.value = liste[0].chemin;
}, { immediate: true });
onMounted(() => {
  if (!racine.value && props.racines[0]) racine.value = props.racines[0].chemin;
  window.addEventListener("dragenter", survol);
  window.addEventListener("dragover", survol);
  window.addEventListener("dragleave", quitter);
  window.addEventListener("drop", deposer);
});
onBeforeUnmount(() => {
  window.removeEventListener("dragenter", survol);
  window.removeEventListener("dragover", survol);
  window.removeEventListener("dragleave", quitter);
  window.removeEventListener("drop", deposer);
});

const libelles: Record<string, string> = {
  en_attente: "en attente",
  en_cours: "en cours",
  termine: "terminé",
  erreur: "erreur",
  annule: "annulé",
};
</script>

<template>
  <div class="space-y-3">
    <div class="space-y-1">
      <p class="text-sm">Destination</p>
      <ComboboxDossier
        v-model="racine"
        :dossiers="racines.map((r) => r.chemin)"
        aria-label="Racine de destination"
        :avec-tous="false"
        pleine-largeur
      />
      <p class="text-sm">Les fichiers vont dans imports / date du jour.</p>
      <p class="chemin-mono text-sm">{{ dossierImportAffiche }}</p>
    </div>
    <div
      class="zone-depot cursor-pointer border border-dashed border-[var(--amber)] bg-[var(--ivory)] px-4 py-10 text-center text-sm hover:bg-[color-mix(in_srgb,var(--apricot)_32%,var(--ivory))] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--ink)]"
      role="button"
      tabindex="0"
      aria-label="Glisse tes vidéos ou un dossier ici, ou clique pour parcourir"
      @click="ouvrirFichiers"
      @keydown="surToucheZone"
      @dragover.prevent
      @drop="deposer"
    >
      <Upload class="mx-auto mb-2 size-8 text-[var(--ink)]" aria-hidden="true" />
      <p>Glisse tes vidéos ou un dossier ici, ou clique pour parcourir</p>
      <button type="button" class="mt-2 underline" @click.stop="inputDossier?.click()" @keydown.stop>ou choisir un dossier</button>
      <input ref="inputFichiers" class="hidden" type="file" multiple accept="video/*,.mp4,.mkv,.mov,.avi,.webm,.m4v,.mpg,.mpeg,.ts,.m2ts,.wmv,.flv,.vob" @click.stop @change="(e) => { const t = e.target as HTMLInputElement; if (t.files) ajouterFichiers(t.files); t.value = ''; }" />
      <input ref="inputDossier" class="hidden" type="file" multiple webkitdirectory @click.stop @change="(e) => { const t = e.target as HTMLInputElement; if (t.files) ajouterFichiers(t.files); t.value = ''; }" />
    </div>
    <label class="block text-sm">
      URL directes, une par ligne
      <textarea v-model="urls" class="mt-1 min-h-20 w-full border border-[var(--bordure-surface)] bg-[var(--champ)] p-2 font-mono text-sm" aria-label="URL des vidéos" />
    </label>
    <Button variant="secondary" :disabled="urlsVides" @click="importerUrls">Importer les URL</Button>
    <label class="flex items-center gap-2 text-sm">
      <Checkbox :model-value="analyseApres" @update:model-value="(v) => analyseApres = v === true" />
      Lancer l’analyse une fois l’import terminé
    </label>
    <div v-if="file.length" class="space-y-2">
      <p class="text-sm">
        {{ formaterNombre(totaux.termines) }} / {{ formaterNombre(totaux.total) }} · {{ formaterTaille(totaux.recu) }} / {{ formaterTaille(totaux.taille) }}
      </p>
      <article v-for="ligne in file" :key="ligne.id" class="border border-[var(--bordure-surface)]">
        <div class="grid gap-2 p-2 md:grid-cols-[1fr_8rem_auto]">
          <div class="min-w-0">
            <p class="truncate font-mono text-sm" :title="ligne.nom">{{ ligne.nom }}</p>
            <p class="text-sm">{{ formaterTaille(ligne.recu) }} / {{ formaterTaille(ligne.taille) }} · {{ formaterTaille(Math.round(ligne.debit)) }}/s</p>
            <p v-if="ligne.erreur" class="text-sm">{{ ligne.erreur }}</p>
          </div>
          <span class="badge-statut inline-flex h-fit rounded-[var(--rayon-pilule)] border border-[var(--bordure-surface)] px-2 py-0.5 font-mono text-[12px] uppercase">{{ libelles[ligne.statut] }}</span>
          <div class="flex gap-1">
            <Button v-if="ligne.statut === 'en_cours' || ligne.statut === 'en_attente'" variant="outline" size="sm" @click="annuler(ligne)">Annuler</Button>
            <Button v-if="ligne.statut === 'erreur' || ligne.statut === 'annule'" variant="outline" size="sm" @click="reessayer(ligne)">Réessayer</Button>
          </div>
        </div>
        <Progress :model-value="ligne.taille ? (100 * ligne.recu) / ligne.taille : 0" class="h-2 w-full rounded-none" />
      </article>
    </div>
    <p v-if="enCours" class="sr-only">Import en cours</p>
    <div v-if="overlay" class="pointer-events-none fixed inset-0 z-50 border-4 border-dashed border-[var(--amber)] bg-[color-mix(in_srgb,var(--ivory)_82%,transparent)]" />
  </div>
</template>
