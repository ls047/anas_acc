<script setup lang="ts">
export type FilterOption = { value: string; label: string }
export type FilterField = {
  key: string
  label: string
  type: 'text' | 'select' | 'date' | 'number'
  placeholder?: string
  options?: FilterOption[]
}

const model = defineModel<Record<string, string>>({ required: true })
defineProps<{
  fields: FilterField[]
  shown: number
  total: number
}>()

function clear() {
  const next: Record<string, string> = {}
  for (const key of Object.keys(model.value)) next[key] = ''
  model.value = next
}
</script>

<template>
  <section class="mb-4 rounded-2xl border border-line bg-card p-4">
    <div class="mb-3 flex flex-wrap items-center justify-between gap-2">
      <h2 class="font-semibold">تصفية الجدول</h2>
      <p class="text-sm text-muted">عرض {{ shown }} من {{ total }}</p>
    </div>
    <div class="grid gap-3 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-5">
      <label v-for="field in fields" :key="field.key" class="block text-sm">
        {{ field.label }}
        <input
          v-if="field.type === 'text' || field.type === 'number' || field.type === 'date'"
          :value="model[field.key] ?? ''"
          :type="field.type === 'text' ? 'search' : field.type"
          :placeholder="field.placeholder"
          :step="field.type === 'number' ? '0.01' : undefined"
          class="mt-1 w-full rounded-lg border border-line px-3 py-2"
          @input="model = { ...model, [field.key]: ($event.target as HTMLInputElement).value }"
        />
        <select
          v-else
          :value="model[field.key] ?? ''"
          class="mt-1 w-full rounded-lg border border-line px-3 py-2"
          @change="model = { ...model, [field.key]: ($event.target as HTMLSelectElement).value }"
        >
          <option value="">الكل</option>
          <option v-for="option in field.options" :key="option.value" :value="option.value">
            {{ option.label }}
          </option>
        </select>
      </label>
    </div>
    <button class="mt-3 rounded-full border border-line px-4 py-1.5 text-sm text-forest" type="button" @click="clear">
      مسح التصفية
    </button>
  </section>
</template>
