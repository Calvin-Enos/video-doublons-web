<script setup lang="ts">
import { couleurCategorie } from "@/lib/utils";

const props = defineProps<{ categorie: string; aRanger?: boolean }>();

const classes: Record<string, string> = {
  vert: "bg-emerald-100 text-emerald-900 dark:bg-emerald-900/40 dark:text-emerald-100",
  jaune: "bg-amber-100 text-amber-950 dark:bg-amber-900/40 dark:text-amber-100",
  orange: "bg-orange-100 text-orange-950 dark:bg-orange-900/40 dark:text-orange-100",
  rouge: "bg-red-100 text-red-900 dark:bg-red-900/40 dark:text-red-100",
  bleu: "bg-sky-100 text-sky-950 dark:bg-sky-900/40 dark:text-sky-100",
};
</script>

<template>
  <span
    class="inline-flex rounded-full px-2 py-0.5 text-xs font-medium"
    :class="classes[couleurCategorie(props.categorie, props.aRanger)]"
  >
    {{ categorie }}
  </span>
</template>
