<template>
  <div :class="['app-shell', { 'with-sidebar': showSidebar }]">
    <Sidebar v-if="showSidebar" />
    <main :class="['main-content', { 'full-bleed': isFullBleed }]">
      <router-view />
    </main>
  </div>
</template>

<script>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import Sidebar from './components/Sidebar.vue'

export default {
  name: 'App',
  components: {
    Sidebar,
  },
  setup() {
    const route = useRoute()
    const isFullBleed = computed(() => route.path === '/login')
    const showSidebar = computed(() => route.path !== '/login' && route.name !== 'public-calendar')

    return {
      showSidebar,
      isFullBleed,
    }
  },
}
</script>

<style>
html,
body {
  margin: 0;
  padding: 0;
  width: 100%;
  min-height: 100%;
  overflow-x: hidden;
  background-color: var(--bg-app);
  color: var(--text-primary);
}

.app-shell {
  min-height: 100vh;
  width: 100%;
  display: flex;
  flex-direction: column;
  background-color: var(--bg-app);
  color: var(--text-primary);
}

.app-shell.with-sidebar {
  flex-direction: row;
}

.main-content {
  flex: 1;
  min-width: 0;
  width: 100%;
  max-width: 1440px;
  margin: 0 auto;
  padding: 1.5rem 1.75rem;
}

.main-content.full-bleed {
  max-width: none;
  padding: 0;
}

@media (max-width: 960px) {
  .app-shell.with-sidebar {
    flex-direction: column;
  }

  .main-content {
    padding: 1rem;
  }

  .main-content.full-bleed {
    padding: 0;
  }
}
</style>
