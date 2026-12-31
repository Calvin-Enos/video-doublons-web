<script setup lang="ts">
import { onMounted, ref } from "vue";
import "vidstack/player";
import "vidstack/player/layouts/default";
import "vidstack/player/ui";

defineProps<{ src: string; titre: string }>();
const pret = ref(false);
onMounted(() => {
  pret.value = true;
});
</script>

<template>
  <div class="min-h-[220px] overflow-hidden rounded-xl border border-[color:var(--trait)] bg-black">
    <media-player v-if="pret" :title="titre" :src="src" playsinline class="block min-h-[220px] w-full">
      <media-provider />
      <media-video-layout />
    </media-player>
  </div>
</template>
