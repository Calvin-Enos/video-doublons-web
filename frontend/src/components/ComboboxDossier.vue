<script setup lang="ts">
import { computed, ref } from "vue";
import { Input } from "@/components/ui/input";

const props = defineProps<{
  modelValue: string;
  dossiers: string[];
}>();

const emit = defineEmits<{ "update:modelValue": [valeur: string] }>();

const ouvert = ref(false);
const recherche = ref("");

const libelle = computed(() => props.modelValue === "tous" ? "Tous les dossiers" : props.modelValue);

const filtres = computed(() => {
  const q = recherche.value.trim().toLowerCase();
  const liste = q ? props.dossiers.filter((d) => d.toLowerCase().includes(q)) : props.dossiers;
  return liste;
});

function choisir(valeur: string) {
  emit("update:modelValue", valeur);
  ouvert.value = false;
  recherche.value = "";
}
</script>

<template>
  <div class="relative w-full sm:w-64">
    <button
      type="button"
      class="flex h-9 w-full items-center justify-between border border-[var(--bordure-surface)] bg-[var(--surface)] px-2.5 text-left text-sm text-[var(--texte-surface)]"
      aria-label="Filtrer par dossier"
      :aria-expanded="ouvert"
      @click="ouvert = !ouvert"
    >
      <span class="truncate font-mono">{{ libelle }}</span>
      <span aria-hidden="true">▾</span>
    </button>
    <div
      v-if="ouvert"
      class="absolute z-30 mt-1 max-h-64 w-full overflow-auto border border-[var(--bordure-surface)] bg-[var(--surface-carte)] p-2 text-[var(--texte-surface)]"
    >
      <Input v-model="recherche" class="mb-2 h-9" placeholder="Chercher un dossier" aria-label="Chercher un dossier" />
      <button type="button" class="block w-full px-2 py-1 text-left text-sm hover:bg-[var(--survol)]" @click="choisir('tous')">Tous les dossiers</button>
      <button
        v-for="dossier in filtres"
        :key="dossier"
        type="button"
        class="block w-full truncate px-2 py-1 text-left font-mono text-sm hover:bg-[var(--survol)]"
        @click="choisir(dossier)"
      >
        {{ dossier }}
      </button>
    </div>
  </div>
</template>
