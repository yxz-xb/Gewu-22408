<script setup>
import AdminUsers from '@/components/admin/AdminUsers.vue'
</script>

<template>
  <div class="admin-page">
    <div class="admin-head">
      <div>
        <div class="admin-kicker">USERS · 用户</div>
        <h1 class="admin-title">用户管理</h1>
        <p class="admin-desc">查看注册用户与学习数据，调整管理员角色。你无法修改自己的角色，避免误操作失去管理权限。</p>
      </div>
    </div>
    <AdminUsers />
  </div>
</template>
