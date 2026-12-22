<script setup>
import AdminPapers from '@/components/admin/AdminPapers.vue'
</script>

<template>
  <div class="admin-page">
    <div class="admin-head">
      <div>
        <div class="admin-kicker">QUESTION BANK · 题库</div>
        <h1 class="admin-title">题库管理</h1>
        <p class="admin-desc">按试卷浏览并维护题干、答案、难度、知识点与解析；修改立即作用于练习判分与 AI 检索。</p>
      </div>
    </div>
    <AdminPapers />
  </div>
</template>
