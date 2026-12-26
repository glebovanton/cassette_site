<script setup>
import { computed, nextTick, ref } from 'vue';
import axios from 'axios';
import { useQuasar } from 'quasar';
import { useStore } from 'vuex';

const props = defineProps({ calculatorSummary: { type: String, default: '' } });
const emit = defineEmits(['submitted']);
const store = useStore();
const selectedLanguage = computed(() => store.getters['StoreCassette/selectedLanguage']);
const name = ref(null);
const phone = ref(null);
const message = ref(null);
const submitting = ref(false);
const $q = useQuasar();
const cassetteForm = ref(null);
const cassetteFormWrap = ref(null);
const phoneField = ref(null);

const validPhone = (value) => {
  const text = String(value ?? '').trim();
  const digits = text.replace(/\D/g, '');
  return text.length <= 64 && /^\+?[0-9(). -]+$/.test(text)
    && digits.length >= 7 && digits.length <= 15;
};

const phoneError = () => selectedLanguage.value === 'Ru'
  ? 'Введите корректный номер телефона'
  : 'Увядзіце карэктны нумар тэлефона';

const onSubmit = async () => {
  if (submitting.value) return;

  const payload = {
    name: String(name.value ?? '').trim(),
    phone: String(phone.value ?? '').trim(),
    message: [props.calculatorSummary, String(message.value ?? '').trim()].filter(Boolean).join('\n'),
  };
  const isRu = selectedLanguage.value === 'Ru';
  if (!validPhone(payload.phone)) {
    $q.notify({ type: 'negative', message: phoneError() });
    return;
  }

  submitting.value = true;
  try {
    const response = await axios.post('/sendmail.php', new URLSearchParams(payload), {
      timeout: 15000,
      headers: { 'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8' },
    });
    if (response.data?.ok !== true) throw new Error('Mail submission failed');
  } catch (error) {
    const status = error.response?.status;
    const text = status === 429
      ? (isRu ? 'Слишком много попыток. Попробуйте позже.' : 'Занадта шмат спроб. Паспрабуйце пазней.')
      : status === 422
        ? (isRu ? 'Проверьте номер телефона и заполненные поля.' : 'Праверце нумар тэлефона і запоўненыя палі.')
        : (isRu ? 'Не удалось отправить. Попробуйте позже.' : 'Не ўдалося адправіць. Паспрабуйце пазней.');
    $q.notify({ type: 'negative', message: text });
    return;
  } finally {
    submitting.value = false;
  }

  // No form fields or response payload are sent to analytics.
  window.CassetteAnalytics?.lead?.();
  name.value = null;
  phone.value = null;
  message.value = null;
  await nextTick();
  cassetteForm.value?.resetValidation();
  phoneField.value?.focus();
  emit('submitted');
  $q.notify({ type: 'positive', message: isRu ? 'Отправлено' : 'Адпраўлена' });
};
</script>

<template>
  <div
    class="cassette-form q-pa-md"
    style="max-width: 400px;"
    ref="cassetteFormWrap"
  >
    <q-form
      greedy
      class="q-gutter-md"
      ref="cassetteForm"
      @submit.prevent="onSubmit"
    >
      <q-input
        dark
        v-model="name"
        maxlength="120"
        autocomplete="name"
        :label="selectedLanguage === 'Ru' ? 'Ваше имя' : 'Вашае імя'"
      />
      <q-input
        dark
        v-model="phone"
        type="tel"
        autocomplete="tel"
        maxlength="64"
        :label="selectedLanguage === 'Ru' ? 'Ваш телефон *' : 'Ваш тэлефон *'"
        aria-required="true"
        lazy-rules
        :rules="[(val) => validPhone(val) || phoneError()]"
        ref="phoneField"
      />
      <q-input
        dark
        v-model="message"
        :maxlength="Math.max(0, 3000 - (props.calculatorSummary ? props.calculatorSummary.length + 1 : 0))"
        :label="selectedLanguage === 'Ru' ? 'Сообщение' : 'Паведамленне'"
        type="textarea"
      />
      <button type="submit" class="btn btn-default" :disabled="submitting" :aria-busy="submitting">
        <span class="mask"></span>
        {{ selectedLanguage === "Ru" ? "Записаться" : "Запісацца" }}
      </button>
    </q-form>
  </div>
</template>

<style lang="scss" scoped>
.cassette-form {
  .btn {
    margin-top: 18px;
    padding: 6px 55px;
    color: #fff;
    font-size: 16px;
    letter-spacing: 1px;
    overflow: hidden;
    position: relative;
    text-transform: uppercase;
    border: 2px solid #fff;
    border-radius: 0;
    height: 57px;
    background: transparent;
    box-shadow: none;
    transition: all 0.9s cubic-bezier(0.19, 1, 0.22, 1) 0s;
    display: inline-block;
    margin-bottom: 0;
    font-weight: 400;
    line-height: 1.42857143;
    text-align: center;
    white-space: nowrap;
    vertical-align: middle;
    -ms-touch-action: manipulation;
    touch-action: manipulation;
    cursor: pointer;
    user-select: none;
    &:hover {
      border-color: #fff;
      color: #000;
      .mask {
        width: 100%;
      }
    }
    .mask {
      background: #fff;
      width: 0;
      display: block;
      height: 100%;
      left: 0;
      position: absolute;
      top: 0;
      z-index: -1;
      transition: all 1.1s cubic-bezier(0.19, 1, 0.22, 1) 0s;
    }
  }
}
</style>
