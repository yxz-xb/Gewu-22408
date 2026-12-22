<script setup>
import AdminSchools from '@/components/admin/AdminSchools.vue'
</script>

<template>
  <div class="admin-page">
    <div class="admin-head">
      <div>
        <div class="admin-kicker">SCHOOLS · 分数线</div>
        <h1 class="admin-title">院校与分数线</h1>
        <p class="admin-desc">维护 22408 院校的复试线、招生人数与院校标签。修改以补丁形式即时生效，并可随时恢复原始数据。</p>
      </div>
    </div>
    <AdminSchools />
  </div>
</template>
