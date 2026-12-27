<script setup lang="ts">
defineProps<{ title: string; lede: string }>()
</script>

<template>
  <header class="mb-5">
    <h1 class="text-3xl font-semibold text-ink">{{ title }}</h1>
    <p class="mt-1 text-muted">{{ lede }}</p>
  </header>
</template>
