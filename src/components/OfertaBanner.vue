<script setup>
import { computed } from 'vue';
import { useStore } from 'vuex';

defineEmits(['trigerOferta']);

defineOptions({
  name: 'OfertaBanner',
});

const store = useStore();
const selectedLanguageIndex = computed(() => store.state.StoreCassette.selectedLanguageIndex);
</script>

<template>
  <Teleport to="#cassette-banners">
    <div class="cassette-banner cassette-banner--offer">
      <p v-if="selectedLanguageIndex === 1" class="cassette-banner__text">
        Ажыццяўляючы заказ паслугі Выканаўца, Заказчык прымае і згаджаецца з
        усімі ўмовамі, выкладзенымі ў сапраўдным
        <br />
        <a
          class="cassette-banner__link"
          href="/LLC_merger_agreement.html"
          target="_blank"
          ><strong>дагаворы далучэння</strong></a
        >, з
        <a class="cassette-banner__link" href="/privacy_policy_ooo.html" target="_blank"
          ><strong>палітыкай прыватнасці</strong></a
        >
        <br />
        і з інфармацыяй, размешчанай на сайце Выканаўца ў момант прыняцця
        Выканаўцам заказу.
      </p>
      <p v-else class="cassette-banner__text">
        Осуществляя заказ услуги Исполнителя, Заказчик принимает и соглашается
        со всеми условиями, изложенными в настоящем
        <br />
        <a
          class="cassette-banner__link"
          href="/LLC_merger_agreement.html"
          target="_blank"
          ><strong>договоре присоединения</strong></a
        >, с
        <a class="cassette-banner__link" href="/privacy_policy_ooo.html" target="_blank"
          ><strong>политикой конфиденциальности</strong></a
        >
        <br />
        и с информацией, размещенной на сайте Исполнителя в момент принятия
        Исполнителем заказа.
      </p>
      <button type="button" class="cassette-banner__close" :aria-label="selectedLanguageIndex === 1 ? 'Зачыніць' : 'Закрыть'" @click="$emit('trigerOferta')">✕</button>
    </div>
  </Teleport>
</template>
