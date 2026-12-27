<script setup lang="ts">
withDefaults(defineProps<{ columns?: number; rows?: number }>(), { columns: 6, rows: 8 })
</script>

<template>
  <table class="ledger" aria-hidden="true">
    <thead>
      <tr>
        <th v-for="column in columns" :key="column">
          <span class="skeleton inline-block h-3 w-20" />
        </th>
      </tr>
    </thead>
    <tbody>
      <tr v-for="row in rows" :key="row">
        <td v-for="column in columns" :key="column">
          <span class="skeleton inline-block h-3" :class="column === 1 ? 'w-36' : 'w-16'" />
        </td>
      </tr>
    </tbody>
  </table>
</template>
