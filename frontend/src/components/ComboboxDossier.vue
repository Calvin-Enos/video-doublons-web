<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from "vue";
import { ChevronDownIcon } from "@lucide/vue";
import { Input } from "@/components/ui/input";

const props = withDefaults(defineProps<{
  modelValue: string;
  dossiers: string[];
  ariaLabel?: string;
  avecTous?: boolean;
  pleineLargeur?: boolean;
}>(), {
  ariaLabel: "Filtrer par dossier",
  avecTous: true,
  pleineLargeur: false,
});

const emit = defineEmits<{ "update:modelValue": [valeur: string] }>();

const ouvert = ref(false);
const recherche = ref("");
const racine = ref<HTMLElement | null>(null);

const libelle = computed(() => props.modelValue === "tous" ? "Tous les dossiers" : (props.modelValue || "Choisir"));

const filtres = computed(() => {
  const q = recherche.value.trim().toLowerCase();
  return q ? props.dossiers.filter((d) => d.toLowerCase().includes(q)) : props.dossiers;
});

function choisir(valeur: string) {
  emit("update:modelValue", valeur);
  ouvert.value = false;
  recherche.value = "";
}

function horsZone(ev: MouseEvent) {
  if (racine.value && !racine.value.contains(ev.target as Node)) ouvert.value = false;
}

onMounted(() => window.addEventListener("mousedown", horsZone));
onBeforeUnmount(() => window.removeEventListener("mousedown", horsZone));
</script>

<template>
  <div ref="racine" class="relative w-full" :class="pleineLargeur ? '' : 'sm:w-64'">
    <button
      type="button"
      data-slot="select-trigger"
      class="flex h-9 w-full items-center justify-between gap-1.5 rounded-lg border border-[var(--bordure-surface)] bg-[var(--champ)] py-2 pr-2 pl-2.5 text-left text-sm text-[var(--texte-surface)]"
      :aria-label="ariaLabel"
      :aria-expanded="ouvert"
      @click="ouvert = !ouvert"
    >
      <span class="truncate font-mono">{{ libelle }}</span>
      <ChevronDownIcon class="size-4 shrink-0 text-[var(--texte-surface)]" />
    </button>
    <div
      v-if="ouvert"
      class="absolute z-30 mt-1 max-h-64 w-full overflow-auto rounded-lg border border-[var(--bordure-surface)] bg-[var(--surface-carte)] p-2 text-[var(--texte-surface)]"
    >
      <Input v-model="recherche" class="mb-2 h-9" placeholder="Chercher un dossier" aria-label="Chercher un dossier" />
      <button v-if="avecTous" type="button" class="block w-full px-2 py-1 text-left text-sm hover:bg-[var(--survol)]" @click="choisir('tous')">Tous les dossiers</button>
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
