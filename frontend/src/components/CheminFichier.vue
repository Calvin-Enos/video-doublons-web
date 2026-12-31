<script setup lang="ts">
import { Copy } from "lucide-vue-next";
import { toast } from "vue-sonner";
import { Button } from "@/components/ui/button";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { tronquerMilieu } from "@/lib/utils";

const props = defineProps<{
  chemin: string;
  dossier: string;
  nom: string;
  affiche?: string;
}>();

async function copier() {
  await navigator.clipboard.writeText(props.chemin);
  toast.success("Chemin copié");
}
</script>

<template>
  <Tooltip>
    <TooltipTrigger as-child>
      <div class="flex min-w-0 items-center gap-1">
        <p class="min-w-0 truncate font-mono text-sm font-medium text-[var(--texte-surface)]" :title="chemin">
          {{ affiche || tronquerMilieu(chemin, 72) }}
        </p>
        <Button type="button" variant="ghost" size="icon-xs" :aria-label="`Copier ${chemin}`" @click.stop="copier">
          <Copy />
        </Button>
      </div>
    </TooltipTrigger>
    <TooltipContent class="max-w-lg font-mono text-xs">{{ chemin }}</TooltipContent>
  </Tooltip>
</template>
