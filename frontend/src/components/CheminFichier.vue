<script setup lang="ts">
import { Copy } from "lucide-vue-next";
import { toast } from "vue-sonner";
import { tronquerMilieu } from "@/lib/utils";

const props = defineProps<{
  chemin: string;
  dossier: string;
  nom: string;
}>();

async function copier() {
  await navigator.clipboard.writeText(props.chemin);
  toast.success("Chemin copié");
}
</script>

<template>
  <div class="flex min-w-0 items-start gap-2" :title="chemin">
    <div class="min-w-0 font-mono text-[13px] leading-5">
      <div class="truncate text-[color:var(--muet)]">{{ tronquerMilieu(dossier, 48) }}</div>
      <div class="truncate font-bold text-[color:var(--texte)]">{{ nom }}</div>
    </div>
    <button
      type="button"
      class="mt-0.5 rounded p-1 text-[color:var(--muet)] hover:bg-black/5 dark:hover:bg-white/10"
      :aria-label="`Copier ${chemin}`"
      @click="copier"
    >
      <Copy class="h-3.5 w-3.5" />
    </button>
  </div>
</template>
