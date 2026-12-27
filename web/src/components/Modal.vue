<script setup lang="ts">
defineProps<{ title: string }>()
const emit = defineEmits<{ close: [] }>()
</script>

<template>
  <div class="fixed inset-0 z-40 flex items-center justify-center bg-forest/40 p-4" @click.self="emit('close')">
    <section class="max-h-[90vh] w-full max-w-2xl overflow-auto rounded-2xl bg-card p-5 shadow-xl">
      <div class="mb-4 flex items-center justify-between gap-3">
        <h2 class="text-xl font-semibold break-words">{{ title }}</h2>
        <button class="rounded-full border border-forest px-3 py-1 text-forest hover:bg-forest hover:text-[#f6f1e7]" type="button" @click="emit('close')">إغلاق</button>
      </div>
      <slot />
    </section>
  </div>
</template>
