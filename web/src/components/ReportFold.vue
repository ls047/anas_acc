<script setup lang="ts">
defineProps<{
  title: string
  count: number
  open: boolean
  loading?: boolean
}>()
defineEmits<{ toggle: [] }>()
</script>

<template>
  <section class="rounded-xl border border-line bg-card">
    <button
      class="flex w-full items-center justify-between gap-3 px-4 py-4 text-right hover:bg-[#f6f1e7]"
      type="button"
      @click="$emit('toggle')"
    >
      <span class="font-semibold">{{ title }}</span>
      <span class="shrink-0 text-sm text-muted">{{ count }} صف · {{ open ? 'إخفاء' : 'عرض' }}</span>
    </button>
    <div v-if="open" class="border-t border-line p-4">
      <slot v-if="!loading" />
      <slot v-else name="loading" />
    </div>
  </section>
</template>
