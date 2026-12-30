<script setup>
import { computed, ref, watch, nextTick, defineAsyncComponent } from 'vue';
import { useStore } from 'vuex';
import { tariffByn } from '../site/calculator-pricing.js';
import { usePricingRate } from '../site/use-pricing-rate.js';
import { directionsFor } from '../site/unified-pricing.js';
const CassetteForm = defineAsyncComponent(() => import('./CassetteForm.vue'));
const store = useStore();
const ru = computed(() => store.getters['StoreCassette/selectedLanguage'] === 'Ru');
const t = (a,b) => ru.value ? a : b;
const directions = computed(() => directionsFor(store.state.StoreCassette.requestData?.allPrices));
const direction = ref('vocal');
const selected = computed(() => directions.value.find(d => d.id === direction.value));
const tariffId = ref('4');
const level = ref('');
const rate = usePricingRate();
const opened = ref(false);
const formArea = ref(null);
watch(direction, () => { tariffId.value = '4'; level.value = ''; });
const tariff = computed(() => selected.value.tariffs.find(p => p.id === tariffId.value) || selected.value.tariffs.find(p => p.id === '4'));
const price = computed(() => tariffByn(tariff.value, rate.value));
const single = computed(() => selected.value.tariffs.find(p => p.id === (tariff.value.minutes === 60 ? 'single60' : 'single')));
const saving = computed(() => tariff.value.count > 1 ? Math.max(0, tariffByn(single.value, rate.value) * tariff.value.count - price.value) : 0);
const label = (p) => {
  const name = p.id === 'trial' ? t('Пробное','Пробны') : p.count === 1 ? t('Разовое','Разавы') : `${p.count} ${t('занятий','заняткаў')}`;
  return p.minutes ? `${name} · ${p.minutes} ${t('мин','хв')}` : name;
};
const recommendation = computed(() => {
  if (direction.value === 'choir') return t('Можно начать без опыта и прослушивания.','Можна пачаць без вопыту і праслухоўвання.');
  if (direction.value === 'vocal' && level.value === 'beginner') return t('Для эффективного старта рекомендуем 8 занятий в месяц.','Для эфектыўнага старту раім 8 заняткаў у месяц.');
  if (direction.value === 'vocal' && level.value === 'advanced') return t('Рекомендуем заниматься с педагогом хотя бы раз в неделю.','Раім займацца з педагогам хаця б раз на тыдзень.');
  if (direction.value === 'guitar') return t('Гитару предоставляем на занятиях.','Гітару даём на занятках.');
  return t('Педагог поможет подобрать программу под ваши цели.','Педагог дапаможа падабраць праграму пад вашы мэты.');
});
const summary = computed(() => `Калькулятор Cassette: ${selected.value.ru}; ${tariff.value.id === 'trial' ? 'пробное' : `${tariff.value.count} занят.`}; ${tariff.value.minutes ? `${tariff.value.minutes} мин; ` : ''}ориентир ${price.value} BYN; курс ${rate.value}; уровень: ${level.value || 'не указан'}.`);
const openForm = async () => { opened.value = true; await nextTick(); formArea.value?.focus(); };

</script>
<template>
  <section class="music-calculator" aria-labelledby="music-calculator-title">
    <h3 id="music-calculator-title">{{ t('Подберите занятия','Падбярыце заняткі') }}</h3>
    <p>{{ t('Выберите направление и узнайте стоимость.','Выберыце кірунак і даведайцеся кошт.') }}</p>
    <fieldset>
      <legend>{{ t('Направление','Кірунак') }}</legend>
      <div class="choices">
        <label v-for="d in directions" :key="d.id"><input v-model="direction" type="radio" name="music-direction" :value="d.id"><span>{{ ru ? d.ru : d.be }}</span></label>
      </div>
    </fieldset>
    <label class="select-label" for="music-tariff">{{ t('Занятия','Заняткі') }}</label>
    <select id="music-tariff" v-model="tariffId"><option v-for="p in selected.tariffs" :key="p.id" :value="p.id">{{ label(p) }}</option></select>
    <fieldset v-if="direction === 'vocal'">
      <legend>{{ t('Уровень (необязательно)','Узровень (неабавязкова)') }}</legend>
      <div class="choices">
        <label v-for="item in [['',t('Любой','Любы')],['beginner',t('С нуля','З нуля')],['amateur',t('Любитель','Аматар')],['advanced',t('Опытный','Дасведчаны')]]" :key="item[0]"><input v-model="level" type="radio" name="music-level" :value="item[0]"><span>{{ item[1] }}</span></label>
      </div>
    </fieldset>
    <div class="estimate" aria-live="polite">
      <span>{{ t('Ориентировочная стоимость','Арыенціровачны кошт') }}</span>
      <strong>{{ price }} BYN</strong>
      <span v-if="saving">{{ t('Экономия относительно разовых занятий','Эканомія ў параўнанні з разавымі заняткамі') }}: {{ saving }} BYN</span>
      <small>{{ t('Итоговую цену подтвердит студия.','Канчатковы кошт пацвердзіць студыя.') }}</small>
    </div>
    <p>{{ recommendation }}</p>
    <button v-if="!opened" type="button" class="calculator-cta" @click="openForm">{{ t('Хочу попробовать','Хачу паспрабаваць') }}</button>
    <div v-if="opened" ref="formArea" tabindex="-1"><CassetteForm :calculator-summary="summary" /></div>
  </section>
</template>
<style scoped>
.music-calculator { box-sizing:border-box; width:100%; max-width:38rem; margin:1.25rem 0 2rem; padding:clamp(12px,3vw,24px); border:1px solid #777; color:#fff; background:#252525; font-weight:400; text-align:left; overflow-wrap:anywhere; }
.music-calculator h3 {font-size:clamp(20px,3vw,26px); line-height:1.3; margin:0 0 8px; padding:0; font-weight:300;}
.music-calculator p {font-size:14px; line-height:1.5; margin:0 0 14px;}
fieldset {border:0; padding:0; margin:0 0 14px; min-width:0;}
legend,.select-label {display:block; font-size:14px; margin-bottom:7px; color:#eee;}
.choices {display:flex; flex-wrap:wrap; gap:6px;}
.choices label {position:relative; display:flex; flex:1 1 95px; min-width:0; cursor:pointer;}
.choices input {position:absolute; opacity:0; width:1px; height:1px;}
.choices span {display:flex; align-items:center; justify-content:center; width:100%; min-height:44px; padding:6px; border:1px solid #888; text-align:center; font-size:14px; line-height:1.3;}
.choices input:checked + span {background:#eee; color:#222; border-color:#eee;}
.choices input:focus-visible + span,select:focus-visible,button:focus-visible {outline:2px solid #e6b77d; outline-offset:3px;}
select {width:100%; min-height:44px; padding:8px; margin-bottom:14px; background:#252525; color:#fff; border:1px solid #888; font:inherit; font-size:16px;}
.estimate {display:grid; gap:5px; padding:14px 0; margin-bottom:12px; border-block:1px solid #777; font-size:14px;}
.estimate strong {font-size:32px; font-weight:400; line-height:1.2; font-variant-numeric:tabular-nums;}
.estimate small {color:#ccc; font-size:12px;}
.calculator-cta {width:100%; min-height:48px; padding:10px; background:#eee; color:#222; border:1px solid #eee; font:inherit; cursor:pointer;}
</style>
