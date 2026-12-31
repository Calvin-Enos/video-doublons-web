<script setup lang="ts">
import { Badge } from "@/components/ui/badge";
import { couleurCategorie } from "@/lib/utils";

const props = defineProps<{ categorie: string; aRanger?: boolean }>();

const classes: Record<string, string> = {
  vert: "border-transparent bg-emerald-800 text-white",
  jaune: "border-transparent bg-amber-300 text-amber-950",
  orange: "border-transparent bg-orange-800 text-white",
  rouge: "border-transparent bg-red-800 text-white",
  bleu: "border-transparent bg-sky-800 text-white",
};
</script>

<template>
  <Badge :class="classes[couleurCategorie(props.categorie, props.aRanger)]">
    {{ categorie }}
  </Badge>
</template>
