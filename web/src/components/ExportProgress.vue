<script setup lang="ts">
defineProps<{
  title: string
  label: string
  percent: number
}>()
defineEmits<{ cancel: [] }>()
</script>

<template>
  <div class="fixed inset-0 z-50 flex items-center justify-center bg-forest/50 p-4">
    <section class="w-full max-w-md rounded-2xl bg-card p-6 shadow-2xl" role="dialog" aria-modal="true" :aria-label="title">
      <h2 class="text-xl font-semibold">{{ title }}</h2>
      <p class="mt-2 min-h-6 text-sm text-muted">{{ label }}</p>
      <div class="mt-4 h-3 overflow-hidden rounded-full bg-line">
        <div
          class="h-full rounded-full bg-forest transition-[width] duration-300 ease-out"
          :style="{ width: `${Math.min(100, Math.max(0, percent))}%` }"
        />
      </div>
      <p class="mt-2 text-center text-sm font-semibold tabular-nums">{{ Math.round(percent) }}%</p>
      <button
        class="mt-5 w-full rounded-full border border-bad px-4 py-2 text-bad hover:bg-bad hover:text-[#f6f1e7]"
        type="button"
        @click="$emit('cancel')"
      >
        إلغاء
      </button>
    </section>
  </div>
</template>
