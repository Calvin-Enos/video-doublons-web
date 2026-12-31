<script setup lang="ts">
import { computed } from "vue";
import { couleurSegment, formaterNombre } from "@/lib/utils";

const props = defineProps<{
  comptes: Record<string, number>;
  actif: string;
}>();

const emit = defineEmits<{ filtre: [categorie: string] }>();

const entrees = computed(() =>
  Object.entries(props.comptes)
    .filter(([, n]) => n > 0)
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], "fr")),
);

const total = computed(() => entrees.value.reduce((s, [, n]) => s + n, 0));
const plusieurs = computed(() => entrees.value.length > 1);

function choisir(categorie: string) {
  emit("filtre", props.actif === categorie ? "toutes" : categorie);
}
</script>

<template>
  <div class="w-full space-y-2">
    <div
      v-if="plusieurs"
      class="flex h-[10px] w-full overflow-hidden border border-[var(--ink)]"
      role="img"
      :aria-label="'Répartition par catégorie, ' + formaterNombre(total) + ' éléments'"
    >
      <span
        v-for="[nom, n] in entrees"
        :key="nom"
        class="h-full"
        :style="{ width: (100 * n) / total + '%', backgroundColor: couleurSegment(nom) }"
        :title="nom + ' ' + formaterNombre(n)"
      />
    </div>
    <div class="flex flex-wrap gap-2">
      <button
        v-for="[nom, n] in entrees"
        :key="nom"
        type="button"
        class="border border-[var(--ink)] px-2 py-0.5 font-mono text-[12px]"
        :class="actif === nom ? 'bg-[var(--ink)] text-[var(--ivory)]' : 'bg-[var(--ivory)] text-[var(--ink)] dark:bg-[var(--ink)] dark:text-[var(--ivory)]'"
        :aria-pressed="actif === nom"
        @click="choisir(nom)"
      >
        {{ nom }} {{ formaterNombre(n) }}
      </button>
    </div>
  </div>
</template>
