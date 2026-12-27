<script setup lang="ts">
withDefaults(
  defineProps<{ cards?: number; charts?: boolean }>(),
  { cards: 4, charts: false },
)
</script>

<template>
  <div class="grid gap-4 md:grid-cols-4">
    <article v-for="card in cards" :key="card" class="rounded-xl border border-line bg-card p-4">
      <span class="skeleton mb-3 block h-3 w-24" />
      <span class="skeleton block h-8 w-32" />
      <span class="skeleton mt-3 block h-3 w-40" />
    </article>
  </div>
  <div v-if="charts" class="mt-6 grid gap-4 lg:grid-cols-2">
    <section v-for="chart in 2" :key="chart" class="rounded-xl border border-line bg-card p-4">
      <span class="skeleton mb-4 block h-4 w-36" />
      <span class="skeleton block h-64 w-full rounded-xl" />
    </section>
  </div>
</template>
