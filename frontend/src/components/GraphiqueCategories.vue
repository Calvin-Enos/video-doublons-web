<script setup lang="ts">
import { computed } from "vue";
import VChart from "vue-echarts";
import { use } from "echarts/core";
import { PieChart } from "echarts/charts";
import { TooltipComponent, LegendComponent } from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";

use([PieChart, TooltipComponent, LegendComponent, CanvasRenderer]);

const props = defineProps<{ donnees: Record<string, number>; sombre: boolean }>();

const couleurs: Record<string, string> = {
  "copie exacte": "#991b1b",
  doublon: "#9a3412",
  "peut-être coupée": "#d97706",
  extrait: "#9a3412",
  "à vérifier": "#ca8a04",
};

const option = computed(() => {
  const texte = props.sombre ? "#f4efe6" : "#1c1915";
  const data = Object.entries(props.donnees).map(([name, value]) => ({
    name,
    value,
    itemStyle: { color: couleurs[name] || "#075985" },
  }));
  return {
    animation: true,
    animationDuration: 600,
    tooltip: { trigger: "item" },
    legend: { bottom: 0, textStyle: { color: texte } },
    series: [
      {
        type: "pie",
        radius: ["46%", "68%"],
        center: ["50%", "44%"],
        avoidLabelOverlap: true,
        label: { show: data.length > 1, color: texte, formatter: "{b}\n{c}" },
        data: data.length ? data : [{ name: "aucune", value: 1, itemStyle: { color: "#94a3b8" } }],
      },
    ],
  };
});
</script>

<template>
  <VChart :option="option" autoresize :style="{ height: '240px', width: '100%' }" />
</template>
