<script setup lang="ts">
defineProps<{ title: string; value: string; note?: string; negative?: boolean }>()
</script>

<template>
  <article class="rounded-xl border border-line border-t-4 border-t-gold bg-card p-4 transition duration-200 hover:-translate-y-0.5 hover:border-gold hover:shadow-md">
    <p class="text-sm text-muted">{{ title }}</p>
    <p class="mt-1 text-2xl font-semibold" :class="negative ? 'text-bad' : 'text-ink'">{{ value }}</p>
    <p v-if="note" class="mt-1 text-sm text-muted">{{ note }}</p>
  </article>
</template>
