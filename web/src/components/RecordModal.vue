<script setup lang="ts">
import Modal from '@/components/Modal.vue'

export type RecordField = { label: string; value: string }

defineProps<{ title: string; fields: RecordField[] }>()
defineEmits<{ close: [] }>()
</script>

<template>
  <Modal :title="title" @close="$emit('close')">
    <dl class="grid gap-3 sm:grid-cols-2">
      <div v-for="field in fields" :key="field.label" class="rounded-xl bg-paper px-3 py-2">
        <dt class="text-sm text-muted">{{ field.label }}</dt>
        <dd class="mt-1 break-words font-medium">{{ field.value || '—' }}</dd>
      </div>
    </dl>
    <div v-if="$slots.default" class="mt-4">
      <slot />
    </div>
  </Modal>
</template>
