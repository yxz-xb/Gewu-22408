<script setup>
import { useRouter } from 'vue-router'
import { NotebookPen, ClipboardList, Sparkles } from 'lucide-vue-next'
import WrongBook from '@/components/WrongBook.vue'

const router = useRouter()
</script>

<template>
  <div class="page wrongs-page">
    <div class="page-head">
      <div>
        <div class="kicker">WRONG BOOK · 错题复盘</div>
        <h1>我的错题</h1>
        <p class="lead">做过的错题会自动收录在这里：按科目分组、从易到难排列，记录出错次数与练习次数，并保留答案对照、解题思路、解题过程与难点解析。连续答对 2 次自动标记为已掌握。</p>
      </div>
      <div class="head-actions">
        <button class="btn btn-soft btn-sm" @click="router.push({ path: '/notes', query: { tab: 'wrongs' } })"><NotebookPen :size="14" /> 在个人笔记中查看</button>
        <button class="btn btn-primary btn-sm" @click="router.push('/papers')"><Sparkles :size="14" /> 去刷题积累错题</button>
      </div>
    </div>
    <WrongBook />
  </div>
</template>

<style scoped>
.wrongs-page .page-head { align-items: flex-start; }
.head-actions { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; padding-top: 8px; }
@media (max-width: 720px) {
  .head-actions { padding-top: 0; }
}
</style>
