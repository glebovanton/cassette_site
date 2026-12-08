<script setup>
import { computed, onMounted, watch } from 'vue';
import { useStore } from 'vuex';
import { useRoute } from 'vue-router';
import LanguageButton from 'src/components/LanguageButton.vue';
import { initialCmsData, request } from 'src/datocms';
import { HOMEPAGE_QUERY } from 'src/statics/consts.js';
import { site, localeCodes, pagePath, defaultLocale } from './site/pages.js';

const route = useRoute();
const store = useStore();
const locale = computed(() => route.meta.locale || defaultLocale);
const languages = computed(() => localeCodes.map((code) => ({
  code,
  label: site.locales[code].label,
  isSelected: locale.value === code,
  to: { path: pagePath(route.meta.pageId || 'home', code), query: route.query, hash: route.hash },
})));

// The URL is the single source of truth for language, including direct entry,
// the back button and links copied to another device.
watch(locale, (code) => {
  store.commit('StoreCassette/setSelectedLanguageIndex', site.locales[code].storeIndex);
}, { immediate: true, flush: 'sync' });

store.commit('StoreCassette/updateRequestData', initialCmsData);
onMounted(async () => {
  try {
    store.commit('StoreCassette/updateRequestData', await request({ query: HOMEPAGE_QUERY, variables: { limit: 50 } }));
  } catch { /* The build snapshot remains available. */ }
});
</script>

<template>
  <div translate="no" class="notranslate">
    <LanguageButton :languages="languages" :aria-label="site.locales[locale].language" />
    <main>
      <router-view />
    </main>
  </div>
</template>
