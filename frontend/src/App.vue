<template>
  <component :is="layout">
    <router-view />
  </component>
</template>

<script setup lang="ts">
import { useRoute } from 'vue-router';
const route = useRoute();

import { onMounted, computed } from 'vue';
import { useAuthStore } from './stores/auth';
import DefaultLayout from './layouts/DefaultLayout.vue';
import LoginLayout from './layouts/LoginLayout.vue';
import PublicLayout from './layouts/PublicLayout.vue';

const layout = computed(() => {
  if (route.meta.layout === 'LoginLayout') return LoginLayout;
  if (route.meta.layout === 'PublicLayout') return PublicLayout;
  return DefaultLayout;
});

const authStore = useAuthStore();
onMounted(async () => {
  await authStore.initializeAuth();
});
</script>
