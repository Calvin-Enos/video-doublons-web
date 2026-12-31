<script setup lang="ts">
import { computed } from "vue";
import VChart from "vue-echarts";
import { use } from "echarts/core";
import { BarChart } from "echarts/charts";
import { GridComponent, TooltipComponent } from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";

use([BarChart, GridComponent, TooltipComponent, CanvasRenderer]);

const props = defineProps<{ donnees: Record<string, number>; sombre: boolean }>();

const option = computed(() => {
  const noms = Object.keys(props.donnees);
  const valeurs = Object.values(props.donnees);
  const texte = props.sombre ? "#f4efe6" : "#1c1915";
  return {
    animation: true,
    tooltip: { trigger: "axis" },
    grid: { left: 8, right: 8, top: 16, bottom: 28, containLabel: true },
    xAxis: { type: "category", data: noms, axisLabel: { color: texte, interval: 0, rotate: noms.length > 2 ? 20 : 0 } },
    yAxis: { type: "value", minInterval: 1, axisLabel: { color: texte } },
    series: [{ type: "bar", data: valeurs, itemStyle: { color: "#1f4e79", borderRadius: [6, 6, 0, 0] } }],
  };
});
</script>

<template>
  <VChart :option="option" autoresize :style="{ height: '180px', width: '100%' }" />
</template>
