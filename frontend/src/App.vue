<script setup>
import { onMounted, onBeforeUnmount } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import ToastHost from '@/components/ToastHost.vue'
import StudyPet from '@/components/StudyPet.vue'

const router = useRouter()
const route = useRoute()
const auth = useAuthStore()

function onUnauthorized() {
  auth.logout()
  if (router.currentRoute.value.name !== 'login') {
    router.replace({ path: '/login', query: { redirect: router.currentRoute.value.fullPath } })
  }
}

onMounted(() => window.addEventListener('yantu:unauthorized', onUnauthorized))
onBeforeUnmount(() => window.removeEventListener('yantu:unauthorized', onUnauthorized))
</script>

<template>
  <router-view v-slot="{ Component, route }">
    <transition name="fade" mode="out-in">
      <component :is="Component" :key="route.name === 'practice' ? route.fullPath : route.name" />
    </transition>
  </router-view>
  <StudyPet v-if="auth.isLoggedIn && route.name !== 'login'" />
  <ToastHost />
</template>
