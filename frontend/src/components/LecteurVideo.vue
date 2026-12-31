<script setup lang="ts">
import { ref } from "vue";
import "vidstack/player";
import "vidstack/player/layouts/default";
import "vidstack/player/ui";

defineProps<{ src: string; titre: string; poster?: string }>();
const lecture = ref(false);
</script>

<template>
  <div class="relative aspect-video w-full overflow-hidden rounded-xl border bg-black">
    <img v-if="poster && !lecture" :src="poster" :alt="titre" class="h-full w-full object-contain" />
    <button
      v-if="!lecture"
      type="button"
      class="absolute inset-0 flex items-center justify-center bg-black/20 text-sm font-medium text-white"
      @click="lecture = true"
    >
      Lire la vidéo
    </button>
    <media-player v-else :title="titre" :src="src" :poster="poster" playsinline autoplay class="absolute inset-0 h-full w-full">
      <media-provider />
      <media-video-layout />
    </media-player>
  </div>
</template>
