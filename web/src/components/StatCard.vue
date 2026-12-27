<script setup lang="ts">
defineProps<{ title: string; value: string; note?: string; negative?: boolean }>()
</script>

<template>
  <article class="rounded-xl border border-line bg-card p-4 border-t-4 border-t-gold">
    <p class="text-sm text-muted">{{ title }}</p>
    <p class="mt-1 text-2xl font-semibold" :class="negative ? 'text-bad' : 'text-ink'">{{ value }}</p>
    <p v-if="note" class="mt-1 text-sm text-muted">{{ note }}</p>
  </article>
</template>
