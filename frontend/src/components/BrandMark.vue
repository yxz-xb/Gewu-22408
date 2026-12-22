<script setup>
defineProps({
  size: { type: Number, default: 38 },
  dark: { type: Boolean, default: false },
  compact: { type: Boolean, default: false },
})
</script>

<template>
  <div class="brand" :class="{ dark, compact }">
    <div class="seal" :style="{ width: size + 'px', height: size + 'px', borderRadius: Math.round(size * 0.28) + 'px' }">
      <svg viewBox="0 0 40 40" :width="size * 0.72" :height="size * 0.72" fill="none">
        <rect x="5" y="5" width="30" height="30" rx="7" stroke="currentColor" stroke-width="1.8" opacity=".55" />
        <path d="M12 14h16M12 20h10M12 26h13" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" />
        <circle cx="28" cy="25.5" r="3" fill="var(--accent, #d9623b)" stroke="none" />
      </svg>
    </div>
    <div v-if="!compact" class="brand-text">
      <div class="brand-name">格物 <span class="brand-num">22408</span></div>
      <div class="brand-sub">计算机考研 · 全科学习工作台</div>
    </div>
  </div>
</template>

<style scoped>
.brand { display: flex; align-items: center; gap: 11px; color: var(--ink); }
.seal {
  flex: none;
  display: grid;
  place-items: center;
  background: var(--ink);
  color: #f3ecdd;
  box-shadow: 0 8px 18px -10px rgba(23, 38, 34, 0.6);
}
.brand.dark { color: #f3ecdd; }
.brand.dark .seal { background: #f3ecdd; color: #172622; --accent: #c9502c; box-shadow: none; }
.brand-name {
  font-family: var(--font-serif);
  font-size: 20px;
  font-weight: 800;
  line-height: 1.15;
  letter-spacing: 0.02em;
  display: flex;
  align-items: baseline;
  gap: 7px;
}
.brand-num {
  font-family: var(--font-display);
  font-style: italic;
  font-weight: 600;
  font-size: 19px;
  letter-spacing: 0.01em;
  color: var(--primary);
}
.brand.dark .brand-num { color: #e2a05a; }
.brand-sub {
  margin-top: 3px;
  font-size: 10.5px;
  letter-spacing: 0.08em;
  color: var(--ink-3);
}
.brand.dark .brand-sub { color: rgba(243, 236, 221, 0.55); }
</style>
