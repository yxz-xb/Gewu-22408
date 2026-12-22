<script setup>
const slabs = [
  { key: '408', label: '408', sub: '数据结构 · 组成 · 操作系统 · 计网', cls: 's-amber' },
  { key: 'math', label: '数学二', sub: '高等数学 · 线性代数', cls: 's-green' },
  { key: 'english', label: '英语二', sub: '阅读 · 翻译 · 写作', cls: 's-blue' },
  { key: 'politics', label: '政治', sub: '马原 · 史纲 · 新思想', cls: 's-red' },
]
</script>

<template>
  <div class="hero3d" aria-hidden="true">
    <div class="h3-stage">
      <div class="h3-orbit o1" />
      <div class="h3-orbit o2" />
      <div class="h3-sphere" />
      <div class="h3-stack">
        <div v-for="(s, i) in slabs" :key="s.key" class="h3-slab" :class="s.cls" :style="{ '--i': i }">
          <div class="slab-face top">
            <b class="display">{{ s.label }}</b>
            <span>{{ s.sub }}</span>
          </div>
          <div class="slab-face side" />
          <div class="slab-face front" />
        </div>
      </div>
      <span class="h3-chip c1">目标 · 上岸</span>
      <span class="h3-chip c2">每日精进</span>
      <span class="h3-chip c3">22408</span>
    </div>
  </div>
</template>

<style scoped>
.hero3d { position: absolute; inset: 0; pointer-events: none; overflow: hidden; z-index: 1; }
.h3-stage {
  position: absolute; right: 10px; top: 50%; width: 320px; height: 280px;
  transform: translateY(-50%) scale(0.92); transform-origin: right center;
  perspective: 1000px; opacity: 0.92;
}
.h3-orbit {
  position: absolute; left: 50%; top: 50%; border-radius: 50%;
  border: 1px solid rgba(243, 236, 221, 0.16);
  transform: translate(-50%, -50%) rotateX(68deg);
}
.h3-orbit.o1 { width: 250px; height: 250px; animation: h3spin 26s linear infinite; }
.h3-orbit.o2 { width: 170px; height: 170px; border-style: dashed; border-color: rgba(229, 140, 95, 0.28); animation: h3spin 18s linear infinite reverse; }
.h3-sphere {
  position: absolute; left: 50%; top: 50%; width: 70px; height: 70px; margin: -35px 0 0 -35px;
  border-radius: 50%;
  background: radial-gradient(circle at 32% 28%, rgba(255, 224, 190, 0.85), rgba(201, 80, 44, 0.45) 46%, rgba(27, 47, 41, 0.15) 70%);
  box-shadow: 0 0 46px rgba(229, 140, 95, 0.4), inset -8px -10px 26px rgba(15, 28, 24, 0.55);
  transform: translateZ(10px);
}
.h3-stack {
  position: absolute; left: 50%; top: 50%; width: 0; height: 0;
  transform-style: preserve-3d;
  transform: rotateX(58deg) rotateZ(-38deg) translate(-20px, -10px);
  animation: h3float 7s ease-in-out infinite;
}
.h3-slab {
  position: absolute; width: 124px; height: 88px; left: -62px; top: -44px;
  transform-style: preserve-3d;
  transform: translateZ(calc(var(--i) * 34px + 6px));
  transition: transform 0.5s var(--ease);
}
.h3-slab .slab-face { position: absolute; border-radius: 10px; }
.h3-slab .top {
  inset: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 2px;
  border: 1px solid rgba(255, 250, 240, 0.25); color: #fbf4e6;
  box-shadow: 0 12px 24px -10px rgba(8, 16, 14, 0.5), inset 0 1px 0 rgba(255, 255, 255, 0.18);
  backface-visibility: hidden;
}
.h3-slab .top b { font-size: 22px; line-height: 1; letter-spacing: 0.02em; }
.h3-slab .top span { font-size: 8px; opacity: 0.78; letter-spacing: 0.04em; white-space: nowrap; }
.h3-slab .front {
  left: 0; right: 0; bottom: -14px; height: 14px; border-radius: 0 0 10px 10px;
  transform: rotateX(-90deg); transform-origin: top center;
  background: rgba(10, 20, 18, 0.55);
}
.h3-slab .side {
  top: 0; bottom: 0; right: -14px; width: 14px; border-radius: 0 10px 10px 0;
  transform: rotateY(90deg); transform-origin: left center;
  background: rgba(10, 20, 18, 0.32);
}
.h3-slab.s-amber .top { background: linear-gradient(135deg, #c98a3a, #8a5a1c); }
.h3-slab.s-green .top { background: linear-gradient(135deg, #3f8a72, #22503f); }
.h3-slab.s-blue .top { background: linear-gradient(135deg, #54739c, #2d4260); }
.h3-slab.s-red .top { background: linear-gradient(135deg, #d0643f, #8f3a20); }
.h3-chip {
  position: absolute; padding: 3px 9px; border-radius: 99px; font-size: 9.5px; font-weight: 600;
  color: #fbf4e6; background: rgba(243, 236, 221, 0.1); border: 1px solid rgba(243, 236, 221, 0.18);
  backdrop-filter: blur(4px); animation: h3float 6s ease-in-out infinite;
}
.h3-chip.c1 { right: 8px; top: 24px; animation-delay: -1s; }
.h3-chip.c2 { left: 12px; bottom: 34px; animation-delay: -2.6s; }
.h3-chip.c3 { right: 28px; bottom: 18px; color: #f0b07c; border-color: rgba(240, 176, 124, 0.35); animation-delay: -4s; }
@keyframes h3spin { from { transform: translate(-50%, -50%) rotateX(68deg) rotateZ(0deg); } to { transform: translate(-50%, -50%) rotateX(68deg) rotateZ(360deg); } }
@keyframes h3float { 0%, 100% { transform: translateY(0); } 50% { transform: translateY(-6px); } }
.h3-stack { animation-name: h3stackFloat; }
@keyframes h3stackFloat {
  0%, 100% { transform: rotateX(58deg) rotateZ(-38deg) translate(-20px, -12px); }
  50% { transform: rotateX(58deg) rotateZ(-34deg) translate(-20px, -22px); }
}
@media (max-width: 1240px) { .h3-stage { right: -40px; opacity: 0.55; } }
@media (max-width: 860px) { .h3-stage { display: none; } }
</style>
