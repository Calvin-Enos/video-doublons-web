<script setup lang="ts">
import { onBeforeUnmount, ref } from "vue";

const props = defineProps<{ miniature: string; apercu: string; metaUrl: string; nom: string }>();
const actif = ref(false);
const index = ref(0);
const meta = ref<{ colonnes: number; lignes: number; cases: number; largeur_case: number; hauteur_case: number } | null>(null);
let timer: number | undefined;

async function entrer() {
  actif.value = true;
  if (!meta.value) {
    try {
      const data = await fetch(props.metaUrl).then((r) => r.json());
      meta.value = data.apercu;
    } catch {
      meta.value = null;
    }
  }
  timer = window.setInterval(() => {
    const cases = meta.value?.cases || 1;
    index.value = (index.value + 1) % cases;
  }, 450);
}

function sortir() {
  actif.value = false;
  index.value = 0;
  if (timer) window.clearInterval(timer);
}

onBeforeUnmount(() => {
  if (timer) window.clearInterval(timer);
});
</script>

<template>
  <div
    class="relative aspect-video overflow-hidden rounded-lg bg-black/80"
    @mouseenter="entrer"
    @mouseleave="sortir"
  >
    <img v-if="!actif || !meta" :src="miniature" :alt="nom" class="h-full w-full object-cover" />
    <div
      v-else
      class="h-full w-full bg-no-repeat"
      :style="{
        backgroundImage: `url(${apercu})`,
        backgroundSize: `${meta.colonnes * 100}% ${meta.lignes * 100}%`,
        backgroundPosition: `${(index % meta.colonnes) * (100 / Math.max(meta.colonnes - 1, 1))}% ${Math.floor(index / meta.colonnes) * (100 / Math.max(meta.lignes - 1, 1))}%`,
      }"
      role="img"
      :aria-label="`Aperçu de ${nom}`"
    />
  </div>
</template>
