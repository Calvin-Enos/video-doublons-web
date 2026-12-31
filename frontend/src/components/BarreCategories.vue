<script setup lang="ts">
import { computed } from "vue";
import { ORDRE_CATEGORIES, couleurCategorie, couleurSegment, formaterNombre } from "@/lib/utils";

const props = defineProps<{
  comptes: Record<string, number>;
  actif: string;
}>();

const emit = defineEmits<{ filtre: [categorie: string] }>();

const categories = computed(() =>
  ORDRE_CATEGORIES
    .map((nom) => [nom, props.comptes[nom] || 0] as const)
    .filter(([, n]) => n > 0),
);

const totalBarre = computed(() => categories.value.reduce((s, [, n]) => s + n, 0));
const plusieurs = computed(() => categories.value.length > 1);
const uniques = computed(() => props.comptes.unique || 0);

const classesPilule: Record<string, string> = {
  vert: "bg-[var(--badge-conserve)] text-[var(--badge-conserve-texte)]",
  jaune: "bg-[var(--badge-coupe)] text-[var(--badge-coupe-texte)]",
  orange: "badge-doublon",
  rouge: "bg-[var(--badge-exacte)] text-[var(--badge-exacte-texte)]",
  bleu: "bg-[var(--surface-carte)] text-[var(--texte-surface)]",
};

function choisir(categorie: string) {
  emit("filtre", props.actif === categorie ? "toutes" : categorie);
}
</script>

<template>
  <div class="w-full space-y-2">
    <div
      v-if="plusieurs"
      class="flex h-[10px] w-full overflow-hidden rounded-[var(--rayon-pilule)] border border-[var(--bordure-surface)]"
      role="img"
      :aria-label="'Répartition des vidéos en groupe, ' + formaterNombre(totalBarre) + ' éléments'"
    >
      <span
        v-for="[nom, n] in categories"
        :key="nom"
        class="h-full"
        :style="{ width: (100 * n) / totalBarre + '%', backgroundColor: couleurSegment(nom) }"
        :title="nom + ' ' + formaterNombre(n)"
      />
    </div>
    <div class="flex flex-wrap items-center gap-2">
      <button
        v-for="[nom, n] in categories"
        :key="nom"
        type="button"
        class="rounded-[var(--rayon-pilule)] border border-[var(--bordure-surface)] px-2 py-0.5 font-mono text-[12px]"
        :class="[
          classesPilule[couleurCategorie(nom)],
          actif === nom ? 'ring-2 ring-[var(--amber)] ring-offset-1 ring-offset-[var(--surface)]' : '',
        ]"
        :aria-pressed="actif === nom"
        @click="choisir(nom)"
      >
        {{ nom }} {{ formaterNombre(n) }}
      </button>
      <span v-if="uniques" class="font-mono text-[12px] text-[var(--texte-surface)]">unique {{ formaterNombre(uniques) }}</span>
    </div>
  </div>
</template>
