<script setup>
defineProps({
  icon: { type: [Object, Function], default: null },
  title: { type: String, default: '暂无内容' },
  text: { type: String, default: '' },
})
</script>

<template>
  <div class="empty-state">
    <div v-if="icon" class="empty-icon"><component :is="icon" :size="24" /></div>
    <h4>{{ title }}</h4>
    <p v-if="text">{{ text }}</p>
    <div v-if="$slots.default" class="mt-8"><slot /></div>
  </div>
</template>
