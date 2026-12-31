<script setup lang="ts">
import { computed, h, ref } from "vue";
import { ChevronDown, ChevronRight } from "lucide-vue-next";
import {
  FlexRender,
  getCoreRowModel,
  getPaginationRowModel,
  getSortedRowModel,
  useVueTable,
  type ColumnDef,
  type SortingState,
  type VisibilityState,
} from "@tanstack/vue-table";
import { ArrowUpDown, Columns3 } from "lucide-vue-next";
import BadgeCategorie from "./BadgeCategorie.vue";
import CheminFichier from "./CheminFichier.vue";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Checkbox } from "@/components/ui/checkbox";
import {
  DropdownMenu,
  DropdownMenuCheckboxItem,
  DropdownMenuContent,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { formaterDuree, formaterNombre, formaterTaille, pluriel } from "@/lib/utils";
import type { LigneGroupe } from "@/lib/groupes";

const props = defineProps<{ lignes: LigneGroupe[] }>();
const montrerUniques = ref(false);
const lignesTable = computed(() =>
  montrerUniques.value
    ? props.lignes
    : props.lignes.filter((l) => l.categorie !== "unique" && l.categorie !== "à vérifier"),
);
const nbUniques = computed(() => props.lignes.filter((l) => l.categorie === "unique" || l.categorie === "à vérifier").length);
const emit = defineEmits<{ selection: [chemins: string[]]; ranger: [] }>();

const tri = ref<SortingState>([]);
const visibles = ref<VisibilityState>({});
const selection = ref<Record<string, boolean>>({});
const taillePage = ref(50);
const replies = ref<Record<string, boolean>>({});

const groupesTable = computed(() => {
  const ordre: string[] = [];
  const paquets = new Map<string, LigneGroupe[]>();
  for (const ligne of lignesTable.value) {
    const cle = ligne.categorie === "unique" || ligne.categorie === "à vérifier"
      ? "uniques"
      : ligne.reference.chemin;
    if (!paquets.has(cle)) {
      paquets.set(cle, []);
      ordre.push(cle);
    }
    paquets.get(cle)!.push(ligne);
  }
  return ordre.map((cle, index) => ({
    cle,
    titre: cle === "uniques" ? "Vidéos uniques" : `Groupe ${index + 1}`,
    lignes: paquets.get(cle) || [],
  }));
});

function basculerGroupe(cle: string) {
  replies.value = { ...replies.value, [cle]: !replies.value[cle] };
}

const libelles: Record<string, string> = {
  miniature: "Aperçu",
  categorie: "Catégorie",
  fichier: "Fichier",
  duree: "Durée",
  taille: "Poids",
  definition: "Définition",
};

const colonnes: ColumnDef<LigneGroupe>[] = [
  {
    id: "select",
    header: "",
    cell: ({ row }) =>
      h(Checkbox, {
        modelValue: row.getIsSelected(),
        "aria-label": `Sélectionner ${row.original.video.nom}`,
        "onUpdate:modelValue": (v: boolean | "indeterminate") => row.toggleSelected(v === true),
      }),
    enableSorting: false,
    enableHiding: false,
  },
  {
    id: "miniature",
    header: "Aperçu",
    cell: ({ row }) =>
      h("img", {
        src: row.original.video.miniature.replace("taille=160", "taille=80"),
        alt: "",
        class: "h-10 w-16 rounded object-cover",
      }),
    enableSorting: false,
  },
  {
    id: "categorie",
    accessorFn: (l) => l.categorie,
    header: "Catégorie",
    cell: ({ row }) => h(BadgeCategorie, { categorie: row.original.categorie, aRanger: row.original.aRanger }),
  },
  {
    id: "fichier",
    accessorFn: (l) => l.video.chemin,
    header: "Fichier",
    cell: ({ row }) =>
      h(CheminFichier, {
        chemin: row.original.video.chemin,
        dossier: row.original.video.dossier,
        nom: row.original.video.nom,
      }),
  },
  {
    id: "duree",
    accessorFn: (l) => l.video.duree,
    header: "Durée",
    cell: ({ getValue }) => formaterDuree(Number(getValue())),
  },
  {
    id: "taille",
    accessorFn: (l) => l.video.taille,
    header: "Poids",
    cell: ({ getValue }) => formaterTaille(Number(getValue())),
  },
  {
    id: "definition",
    accessorFn: (l) => Math.min(l.video.largeur, l.video.hauteur),
    header: "Définition",
    cell: ({ row }) => `${row.original.video.largeur}×${row.original.video.hauteur}`,
  },
];

const table = useVueTable({
  get data() {
    return lignesTable.value;
  },
  columns: colonnes,
  state: {
    get sorting() { return tri.value; },
    get columnVisibility() { return visibles.value; },
    get rowSelection() { return selection.value; },
  },
  enableRowSelection: true,
  getRowId: (row) => row.video.chemin,
  onSortingChange: (u) => { tri.value = typeof u === "function" ? u(tri.value) : u; },
  onColumnVisibilityChange: (u) => { visibles.value = typeof u === "function" ? u(visibles.value) : u; },
  onRowSelectionChange: (u) => {
    selection.value = typeof u === "function" ? u(selection.value) : u;
    emit("selection", table.getSelectedRowModel().rows.map((r) => r.original.video.chemin));
  },
  getCoreRowModel: getCoreRowModel(),
  getSortedRowModel: getSortedRowModel(),
  getPaginationRowModel: getPaginationRowModel(),
  initialState: { pagination: { pageSize: 50 } },
});

const colonnesMasquables = computed(() => table.getAllLeafColumns().filter((c) => c.getCanHide()));
const nbSelection = computed(() => table.getSelectedRowModel().rows.length);
const debutPage = computed(() => lignesTable.value.length ? table.getState().pagination.pageIndex * table.getState().pagination.pageSize + 1 : 0);
const finPage = computed(() => Math.min(lignesTable.value.length, (table.getState().pagination.pageIndex + 1) * table.getState().pagination.pageSize));

function exporterCsv() {
  const lignes = table.getSortedRowModel().rows.map((r) => r.original);
  const entete = ["categorie", "chemin", "reference", "taille", "duree"];
  const corps = lignes.map((l) =>
    [l.categorie, l.video.chemin, l.reference.chemin, l.video.taille, l.video.duree]
      .map((v) => `"${String(v).replaceAll('"', '""')}"`)
      .join(","),
  );
  const blob = new Blob([[entete.join(","), ...corps].join("\n")], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "doublons.csv";
  a.click();
  URL.revokeObjectURL(url);
}

defineExpose({ exporterCsv });
</script>

<template>
  <div class="space-y-3">
    <div class="flex items-center justify-between gap-2">
      <button
        v-if="nbUniques"
        type="button"
        class="border border-[var(--bordure-surface)] px-2 py-0.5 font-mono text-[12px] text-[var(--texte-surface)]"
        :class="montrerUniques ? 'bg-[var(--amber)] text-[var(--ink)]' : 'bg-[var(--surface-carte)]'"
        @click="montrerUniques = !montrerUniques"
      >
        {{ montrerUniques ? "Masquer les uniques" : "Afficher les uniques" }} · {{ formaterNombre(nbUniques) }}
      </button>
      <DropdownMenu>
        <DropdownMenuTrigger as-child>
          <Button variant="outline" size="sm"><Columns3 /> Colonnes</Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end">
          <DropdownMenuCheckboxItem
            v-for="colonne in colonnesMasquables"
            :key="colonne.id"
            :checked="colonne.getIsVisible()"
            @update:checked="colonne.toggleVisibility(!!$event)"
          >
            {{ libelles[colonne.id] || colonne.id }}
          </DropdownMenuCheckboxItem>
        </DropdownMenuContent>
      </DropdownMenu>
    </div>

    <div v-if="nbSelection" class="sticky top-2 z-20 flex items-center justify-between border border-[var(--bordure-surface)] bg-[var(--surface-carte)] px-3 py-2 text-sm text-[var(--texte-surface)]">
      <span>{{ pluriel(nbSelection, "ligne sélectionnée", "lignes sélectionnées") }}</span>
      <Button size="sm" @click="emit('ranger')">Ranger la sélection</Button>
    </div>

    <div class="overflow-x-auto border border-[var(--bordure-surface)] bg-[var(--surface-carte)] text-[var(--texte-surface)]">
      <table class="w-full text-left text-sm">
        <thead class="sticky top-0 z-10 bg-[var(--ink)] text-[var(--ivory)]">
          <tr v-for="groupe in table.getHeaderGroups()" :key="groupe.id">
            <th v-for="entete in groupe.headers" :key="entete.id" class="px-3 py-2 font-medium">
              <button
                v-if="!entete.isPlaceholder && entete.column.getCanSort()"
                type="button"
                class="inline-flex items-center gap-1"
                @click="entete.column.getToggleSortingHandler()?.($event)"
              >
                <FlexRender :render="entete.column.columnDef.header" :props="entete.getContext()" />
                <ArrowUpDown class="size-3.5" />
              </button>
              <FlexRender v-else-if="!entete.isPlaceholder" :render="entete.column.columnDef.header" :props="entete.getContext()" />
            </th>
          </tr>
        </thead>
        <tbody>
          <template v-for="paquet in groupesTable" :key="paquet.cle">
            <tr class="border-t border-[var(--bordure-surface)] bg-[var(--surface)]">
              <td :colspan="table.getVisibleLeafColumns().length" class="px-3 py-2">
                <button type="button" class="inline-flex items-center gap-2 font-medium" @click="basculerGroupe(paquet.cle)">
                  <ChevronRight v-if="replies[paquet.cle]" class="size-4" />
                  <ChevronDown v-else class="size-4" />
                  {{ paquet.titre }} · {{ pluriel(paquet.lignes.length, "vidéo") }}
                </button>
              </td>
            </tr>
            <tr
              v-for="ligne in replies[paquet.cle] ? [] : table.getRowModel().rows.filter((r) => paquet.lignes.some((l) => l.video.chemin === r.original.video.chemin))"
              :key="ligne.id"
              class="border-t border-[var(--bordure-surface)] hover:bg-[var(--survol)]"
            >
              <td v-for="cellule in ligne.getVisibleCells()" :key="cellule.id" class="px-3 py-2 align-top">
                <FlexRender :render="cellule.column.columnDef.cell" :props="cellule.getContext()" />
              </td>
            </tr>
          </template>
        </tbody>
      </table>
    </div>
    <div class="flex items-center justify-between text-sm">
      <span>{{ formaterNombre(debutPage) }}–{{ formaterNombre(finPage) }} sur {{ formaterNombre(lignesTable.length) }}</span>
      <div class="flex items-center gap-2">
        <Select :model-value="String(taillePage)" @update:model-value="(v) => { taillePage = Number(v); table.setPageSize(Number(v)); }">
          <SelectTrigger class="w-28" aria-label="Taille de page"><SelectValue /></SelectTrigger>
          <SelectContent>
            <SelectItem value="25">25</SelectItem>
            <SelectItem value="50">50</SelectItem>
            <SelectItem value="100">100</SelectItem>
          </SelectContent>
        </Select>
        <Button variant="outline" size="sm" :disabled="!table.getCanPreviousPage()" @click="table.previousPage()">Précédent</Button>
        <Button variant="outline" size="sm" :disabled="!table.getCanNextPage()" @click="table.nextPage()">Suivant</Button>
      </div>
    </div>
  </div>
</template>
