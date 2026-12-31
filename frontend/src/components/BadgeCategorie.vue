<script setup lang="ts">
import { couleurCategorie } from "@/lib/utils";

const props = defineProps<{ categorie: string; aRanger?: boolean }>();

const classes: Record<string, string> = {
  vert: "border-[var(--ink)] bg-[var(--badge-conserve)] text-[var(--badge-conserve-texte)]",
  jaune: "border-[var(--ink)] bg-[var(--badge-coupe)] text-[var(--badge-coupe-texte)]",
  orange: "border-[var(--badge-doublon-bordure)] bg-[var(--badge-doublon)] text-[var(--badge-doublon-texte)]",
  rouge: "border-[var(--ink)] bg-[var(--badge-exacte)] text-[var(--badge-exacte-texte)]",
  bleu: "border-[var(--ink)] bg-[var(--ivory)] text-[var(--ink)]",
};
</script>

<template>
  <span
    class="inline-flex rounded-[var(--rayon-pilule)] border px-2 py-0.5 font-mono text-[12px] uppercase"
    :class="classes[couleurCategorie(props.categorie, props.aRanger)]"
  >
    {{ categorie }}
  </span>
</template>
