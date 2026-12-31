<script setup lang="ts">
import { computed, h, ref } from "vue";
import {
  FlexRender,
  getCoreRowModel,
  getFilteredRowModel,
  getPaginationRowModel,
  getSortedRowModel,
  useVueTable,
  type ColumnDef,
  type SortingState,
  type VisibilityState,
} from "@tanstack/vue-table";
import BadgeCategorie from "./BadgeCategorie.vue";
import CheminFichier from "./CheminFichier.vue";
import { formaterDuree, formaterTaille } from "@/lib/utils";
import type { Element } from "@/lib/api";

const props = defineProps<{ lignes: Element[] }>();
const emit = defineEmits<{ selection: [chemins: string[]] }>();

const tri = ref<SortingState>([]);
const filtre = ref("");
const visibles = ref<VisibilityState>({});
const selection = ref<Record<string, boolean>>({});

const colonnes: ColumnDef<Element>[] = [
  {
    id: "select",
    header: "Sel.",
    cell: ({ row }) =>
      h("input", {
        type: "checkbox",
        checked: row.getIsSelected(),
        "aria-label": `Sélectionner ${row.original.video.nom}`,
        onChange: row.getToggleSelectedHandler(),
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
    cell: ({ row }) => h(BadgeCategorie, { categorie: row.original.categorie, aRanger: row.original.a_ranger }),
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
    id: "dossier",
    accessorFn: (l) => l.video.dossier,
    header: "Dossier",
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
    cell: ({ row }) => `${row.original.video.largeur}x${row.original.video.hauteur}`,
  },
];

const table = useVueTable({
  get data() {
    return props.lignes;
  },
  columns: colonnes,
  state: {
    get sorting() {
      return tri.value;
    },
    get globalFilter() {
      return filtre.value;
    },
    get columnVisibility() {
      return visibles.value;
    },
    get rowSelection() {
      return selection.value;
    },
  },
  enableRowSelection: true,
  onSortingChange: (u) => {
    tri.value = typeof u === "function" ? u(tri.value) : u;
  },
  onGlobalFilterChange: (u) => {
    filtre.value = typeof u === "function" ? u(filtre.value) : u;
  },
  onColumnVisibilityChange: (u) => {
    visibles.value = typeof u === "function" ? u(visibles.value) : u;
  },
  onRowSelectionChange: (u) => {
    selection.value = typeof u === "function" ? u(selection.value) : u;
    emit(
      "selection",
      table.getSelectedRowModel().rows.map((r) => r.original.video.chemin),
    );
  },
  getCoreRowModel: getCoreRowModel(),
  getSortedRowModel: getSortedRowModel(),
  getFilteredRowModel: getFilteredRowModel(),
  getPaginationRowModel: getPaginationRowModel(),
});

const colonnesMasquables = computed(() => table.getAllLeafColumns().filter((c) => c.getCanHide()));

function exporterCsv() {
  const lignes = table.getFilteredRowModel().rows.map((r) => r.original);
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

defineExpose({ exporterCsv, filtre });
</script>

<template>
  <div class="space-y-3">
    <div class="flex flex-wrap items-center gap-2">
      <input
        v-model="filtre"
        class="min-w-56 flex-1 rounded-lg border border-[color:var(--trait)] bg-[color:var(--carte)] px-3 py-2"
        placeholder="Rechercher un chemin ou un nom"
        aria-label="Rechercher dans le tableau"
      />
      <label v-for="colonne in colonnesMasquables" :key="colonne.id" class="flex items-center gap-1 text-sm">
        <input
          type="checkbox"
          :checked="colonne.getIsVisible()"
          @change="colonne.toggleVisibility()"
        />
        {{ colonne.id }}
      </label>
      <button type="button" class="rounded-lg border border-[color:var(--trait)] px-3 py-2 text-sm" @click="exporterCsv">
        Export CSV
      </button>
    </div>
    <div class="overflow-x-auto rounded-xl border border-[color:var(--trait)]">
      <table class="w-full text-left text-sm">
        <thead class="bg-black/5 dark:bg-white/5">
          <tr v-for="groupe in table.getHeaderGroups()" :key="groupe.id">
            <th v-for="entete in groupe.headers" :key="entete.id" class="px-3 py-2 font-medium">
              <button
                v-if="!entete.isPlaceholder"
                type="button"
                class="inline-flex items-center gap-1"
                @click="entete.column.getToggleSortingHandler()?.($event)"
              >
                <FlexRender :render="entete.column.columnDef.header" :props="entete.getContext()" />
              </button>
            </th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="ligne in table.getRowModel().rows" :key="ligne.id" class="border-t border-[color:var(--trait)]">
            <td v-for="cellule in ligne.getVisibleCells()" :key="cellule.id" class="px-3 py-2 align-top">
              <FlexRender :render="cellule.column.columnDef.cell" :props="cellule.getContext()" />
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <div class="flex items-center justify-between text-sm">
      <span>{{ table.getFilteredRowModel().rows.length }} ligne(s)</span>
      <div class="flex gap-2">
        <button type="button" class="rounded border px-2 py-1" :disabled="!table.getCanPreviousPage()" @click="table.previousPage()">
          Précédent
        </button>
        <button type="button" class="rounded border px-2 py-1" :disabled="!table.getCanNextPage()" @click="table.nextPage()">
          Suivant
        </button>
      </div>
    </div>
  </div>
</template>
