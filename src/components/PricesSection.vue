<script setup>
import {
  computed,
  toRefs,
} from 'vue';
import { useStore } from 'vuex';
import { pricingFor, tariffText } from '../site/unified-pricing.js';
import { usePricingRate } from '../site/use-pricing-rate.js';
import MusicCalculator from './MusicCalculator.vue';

const store = useStore();
const rate = usePricingRate();
const props = defineProps({
  isInfoOpened: {
    type: Boolean,
  },
});
const { isInfoOpened } = toRefs(props);

const selectedLanguageIndex = computed(() => store.state.StoreCassette.selectedLanguageIndex);
const requestData = computed(() => store.getters['StoreCassette/requestData']);
const selectedLanguage = computed(() => store.getters['StoreCassette/selectedLanguage']);

const prices = computed(() => {
  const records = requestData.value?.requestData?.allPrices || [];
  const ru = selectedLanguage.value === 'Ru';
  return records.map(price => {
    const value = pricingFor(records, price.code);
    const title = price._allTitleLocales?.[selectedLanguageIndex.value]?.value;
    const tariffs = price._allTariffsLocales?.[selectedLanguageIndex.value]?.value;
    if (!value || value.onRequest) return { title, tariffs };
    return {
      title: price.code === 'individual' ? (ru ? 'Индивидуальные занятия' : 'Індывідуальныя заняткі') : title,
      tariffs: [ ...value.tariffs.map(p => tariffText(p, value.currency, ru ? 'ru' : 'be', rate.value)),
        ...(value.subscriptionValidity === 'month' ? [ru ? 'Абонемент действует месяц' : 'Абанемент дзейнічае месяц'] : []) ],
    };
  });
});
</script>

<template>
  <section
    id="cassette-prices"
    class="container-fluid align-center text-left animated sec-pad-top about-sec"
    :class="{ fadeInLeft: isInfoOpened }"
  >
    <div class="row">
      <div class="col-lg-12">
        <h2 class="header3">
          {{ selectedLanguage === "Ru" ? "Стоимость занятий" : "Кошт заняткаў" }}
        </h2>
        <MusicCalculator />
        <div
          v-for="(priceSection, index) in prices"
          :key="`priceSection-${index}`"
        >
          <div class="devider"></div>
          <p class="text1">
            {{ priceSection.title }}
          </p>
          <div
            v-for="(tariff, index) in priceSection.tariffs"
            :key="`price-${index}`"
            class="event-detail price"
          >
            <span class="icon fa fa-chevron-circle-right"></span>
            <p class="title">{{ tariff }}</p>
          </div>
        </div>
      </div>
    </div>
  </section>
</template>

<style scoped>

</style>
