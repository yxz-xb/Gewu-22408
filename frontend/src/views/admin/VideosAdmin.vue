<script setup>
import AdminVideos from '@/components/admin/AdminVideos.vue'
</script>

<template>
  <div class="admin-page">
    <div class="admin-head">
      <div>
        <div class="admin-kicker">VIDEOS · 视频</div>
        <h1 class="admin-title">视频管理</h1>
        <p class="admin-desc">维护章节精讲的标题、讲师、难度、简介与标签；修改后用户端立即生效。</p>
      </div>
    </div>
    <AdminVideos />
  </div>
</template>
