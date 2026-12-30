<script setup>
import { defineAsyncComponent, computed, nextTick, reactive, ref } from 'vue';
import { site } from '../site/pages.js';
import { useStore } from 'vuex';
import { usePricingRate } from '../site/use-pricing-rate.js';
import { directionsFor } from '../site/unified-pricing.js';
import { makePlan, scheduleFor } from '../site/music-plan.js';
import { questionsFor } from '../site/music-questions.js';
import QuizIcon from './QuizIcon.vue';

const CassetteForm = defineAsyncComponent(() => import('./CassetteForm.vue'));
const props = defineProps({ locale: { type: String, required: true } });
const locale = computed(() => props.locale);
const t = (ru, be) => locale.value === 'ru' ? ru : be;
const store = useStore();
const directions = computed(() => directionsFor(store.state.StoreCassette.requestData?.allPrices));
const rate = usePricingRate();

const screen = ref('choose');
const expanded = ref(false);
const panel = ref(null);
const question = ref(0);
const rehearsal = ref('');
const booked = ref(false);
const answers = reactive({ direction: 'vocal', level: 'beginner', goal: 'song', frequency: undefined });
const plan = computed(() => makePlan(answers, locale.value, rate.value, directions.value));
const topic = ref('');
const questions = computed(() => questionsFor(topic.value, locale.value,
  scheduleFor(directions.value.find(d => d.id === topic.value), '', null, rate.value)));
const doubt = computed(() => questionsFor(answers.direction, locale.value, plan.value)[0][0]);
const screens = computed(() => ({
  choose: t('Подбор занятий', 'Падбор заняткаў'),
  plan: t('Мой план', 'Мой план'),
  questions: t('Частые вопросы', 'Частыя пытанні'),
}));
const reminders = computed(() => ({
  morning: t('После завтрака', 'Пасля сняданку'),
  day: t('После работы', 'Пасля працы'),
  evening: t('После ужина', 'Пасля вячэры'),
}));
const headline = computed(() => {
  if (screen.value === 'book') return t('Давай подберём время для встречи', 'Давай падбяром час для сустрэчы');
  if (screen.value === 'done') return t('Заявка отправлена', 'Заяўка адпраўлена');
  if (screen.value === 'questions') return t('О чём ты хочешь узнать?', 'Пра што ты хочаш даведацца?');
  if (screen.value === 'plan') return t('Твой первый месяц в Cassette', 'Твой першы месяц у Cassette');
  const suffix = answers.level === 'beginner' && answers.goal === 'song' && plan.value.selected
    ? t(' с нуля', ' з нуля') : '';
  return plan.value.title + suffix + '?';
});
const intro = computed(() => ({
  choose: t('Выбери, что тебе ближе. Получи план на месяц и узнай стоимость занятий.', 'Выберы, што табе бліжэй. Атрымай план на месяц і даведайся пра кошт заняткаў.'),
  plan: plan.value.advice,
  questions: t('Выбери направление, чтобы посмотреть ответы студии. Твой план останется под рукой.', 'Выберы кірунак, каб паглядзець адказы студыі. Твой план застанецца пад рукой.'),
  book: t('Оставь телефон. Передадим твой план в студию, чтобы обсудить расписание и стоимость.', 'Пакінь тэлефон. Перададзім твой план у студыю, каб абмеркаваць расклад і кошт.'),
  done: t('Спасибо! Студия свяжется с тобой, чтобы согласовать время занятия.', 'Дзякуй! Студыя звяжацца з табой, каб узгадніць час заняткаў.'),
})[screen.value]);
const featured = ['vocal', 'guitar', 'choir'];
const choices = computed(() => {
  const options = [...featured, ...directions.value.map(d => d.id).filter(id => !featured.includes(id)), ''];
  const current = answers.direction;
  const compact = featured.includes(current) ? featured : ['vocal', 'guitar', current];
  const ids = expanded.value ? options : compact;
  return ids.map(id => {
    const name = directions.value.find(d => d.id === id)?.[locale.value];
    return { id, label: id === 'ensemble' ? 'Ансамбль' : name || t('Не знаю', 'Не ведаю') };
  });
});
const groups = computed(() => [
  { id: 'direction', title: t('Чему хочешь научиться?', 'Чаму хочаш навучыцца?'), items: choices.value },
  { id: 'level', title: t('Твой уровень?', 'Твой узровень?'), items: options(plan.value.levels) },
  { id: 'goal', title: t('Твоя цель?', 'Твая мэта?'), items: options(plan.value.goals) },
  { id: 'frequency', title: t('Сколько занятий в неделю?', 'Колькі заняткаў на тыдзень?'),
    items: (plan.value.selected ? plan.value.options : [1, 2, 3]).map(id => ({ id, label: String(id) })) },
]);
function options(labels) {
  return Object.entries(labels).map(([id, label]) => ({ id, label }));
}
function active(id) {
  if (id === 'frequency' && answers.frequency === undefined) return plan.value.selected ? plan.value.weekly : null;
  return answers[id];
}
function choose(id, value) {
  // undefined follows the suggested tempo. null explicitly skips this question.
  const cleared = id === 'frequency' ? null : '';
  answers[id] = active(id) === value ? cleared : value;
  if (id === 'direction' && value && answers.direction && answers.frequency && !plan.value.options.includes(answers.frequency)) {
    answers.frequency = undefined;
  }
}
async function show(view) {
  if (view === 'questions') {
    topic.value = answers.direction;
    question.value = 0;
  }
  screen.value = view;
  expanded.value = false;
  await nextTick();
  const el = panel.value;
  if (!el) return;
  el.focus({ preventScroll: true });
  el.closest('.music-quiz')?.scrollIntoView({ block: 'start' });
}
function submitted() {
  booked.value = false;
  show('done');
}
function openBooking() {
  booked.value = true;
  show('book');
}
</script>

<template>
  <div class="music-quiz" :lang="locale">
    <div class="quiz-content">
      <section class="pitch" aria-labelledby="music-quiz-title">
        <div class="eyebrow">{{ t('Твой музыкальный путь', 'Твой музычны шлях') }}</div>
        <h2 id="music-quiz-title" :key="headline">{{ headline }}</h2>
        <p>{{ intro }}</p>
        <button v-if="screen === 'choose' || screen === 'plan'" type="button" class="doubt" @click="show('questions')">
          <QuizIcon name="question" />{{ doubt }}
        </button>
      </section>

      <div ref="panel" class="quiz-panel" tabindex="-1" role="region"
           :aria-label="screens[screen] || headline">
        <section v-if="screen === 'choose'" class="quiz-page">
          <div class="panel-label panel-top">
            <span class="eyebrow">{{ t('Музыкальный калькулятор', 'Музычны калькулятар') }}</span>
            <button type="button" class="faq-link" @click="show('questions')">
              <QuizIcon name="question" />{{ t('Вопросы', 'Пытанні') }}
            </button>
          </div>
          <fieldset v-for="group in groups" :key="group.id" :class="group.id">
            <legend>{{ group.title }}</legend>
            <button v-if="group.id === 'direction'" class="more" type="button"
                    aria-controls="quiz-direction" :aria-expanded="expanded" @click="expanded = !expanded">
              {{ expanded ? t('Свернуть', 'Згарнуць') : t('Ещё', 'Яшчэ') + ' ' + (directions.length - featured.length + Number(!answers.direction)) }}
              <QuizIcon name="down" />
            </button>
            <div class="options" :id="'quiz-' + group.id" :style="{ '--cols': Math.min(3, group.items.length) }">
              <button v-for="item in group.items" :key="item.id" class="option" type="button"
                      :data-choice="item.id" :aria-pressed="active(group.id) === item.id"
                      @click="choose(group.id, item.id)">
                <QuizIcon v-if="group.id !== 'frequency'" :name="item.id || 'question'" />
                {{ item.label }}
              </button>
            </div>
          </fieldset>
          <div class="quote" aria-live="polite" aria-atomic="true">
            <template v-if="plan.tariff">
              <span>{{ answers.frequency === null ? t('Пример', 'Прыклад') + ' · ' : '' }}{{ plan.bundle }}</span>
              <strong>≈ {{ plan.price }} BYN<span>{{ t(' / мес.', ' / мес.') }}</span></strong>
            </template>
            <span v-else>{{ t('Поможем выбрать направление и уточним цену', 'Дапаможам выбраць кірунак і ўдакладнім кошт') }}</span>
          </div>
          <button class="primary" type="button" @click="show('plan')">
            {{ t('Получить мой план', 'Атрымаць мой план') }} <QuizIcon name="arrow" />
          </button>
          <p class="hint">{{ t('Любой ответ можно снять повторным нажатием', 'Любы адказ можна зняць паўторным націскам') }}</p>
        </section>

        <section v-else-if="screen === 'questions'" class="quiz-page">
          <label class="eyebrow" for="quiz-topic">{{ screens.questions }}</label>
          <select id="quiz-topic" v-model="topic" @change="question = 0">
            <option value="">{{ t('Пока выбираю', 'Пакуль выбіраю') }}</option>
            <option v-for="d in directions" :key="d.id" :value="d.id">{{ d[locale] }}</option>
          </select>
          <div v-for="([title, text], index) in questions" :key="index" class="faq">
            <button type="button" :aria-expanded="question === index" :aria-controls="'answer-' + index"
                    @click="question = question === index ? -1 : index">
              {{ title }} <QuizIcon name="down" />
            </button>
            <p v-show="question === index" :id="'answer-' + index">{{ text }}</p>
          </div>
          <button v-if="topic && topic !== answers.direction" class="primary" type="button"
                  @click="choose('direction', topic); show('choose')">
            {{ t('Выбрать это направление', 'Выбраць гэты кірунак') }} <QuizIcon name="arrow" />
          </button>
          <button type="button" class="secondary" @click="show('choose')">{{ t('К подбору занятий', 'Да падбору заняткаў') }}</button>
          <button type="button" class="secondary" @click="show('plan')">{{ t('К моему плану', 'Да майго плана') }}</button>
        </section>

        <section v-else-if="screen === 'plan'" class="quiz-page plan">
          <div class="panel-label eyebrow">{{ plan.selected?.[locale] || screens.plan }}</div>
          <div class="recap">{{ [plan.levels[answers.level], plan.goals[answers.goal]].filter(Boolean).join(' · ') }}</div>
          <ol>
            <li v-for="([title, text], i) in [
              [t('Первое занятие', 'Першы занятак'), plan.firstLesson],
              [t('Между занятиями', 'Паміж заняткамі'), plan.practice],
              [t('Цель на месяц', 'Мэта на месяц'), plan.milestone],
            ]" :key="title">
              <span aria-hidden="true">0{{ i + 1 }}</span>
              <div><strong>{{ title }}</strong><p>{{ text }}</p></div>
            </li>
          </ol>
          <fieldset class="habit">
            <legend>{{ t('Когда найдутся 5 минут на музыку?', 'Калі знойдуцца 5 хвілін на музыку?') }}</legend>
            <div class="options">
              <button v-for="(label, id) in reminders" :key="id" type="button" class="option"
                      :aria-pressed="rehearsal === id" @click="rehearsal = rehearsal === id ? '' : id">{{ label }}</button>
            </div>
            <p v-if="rehearsal" class="cue" role="status">{{ reminders[rehearsal] }}{{ t(' включи любимый трек и повтори одну фразу. Пусть это будет твоим первым шагом.', ' уключы любімы трэк і паўтары адну фразу. Няхай гэта будзе тваім першым крокам.') }}</p>
          </fieldset>
          <template v-if="plan.tariff">
            <div class="quote">
              <span>{{ plan.bundle }}</span>
              <strong>≈ {{ plan.price }} BYN<span> / мес.</span></strong>
            </div>
            <p class="fine">{{ plan.first.id === 'trial' ? t('Пробное занятие', 'Пробны занятак') : t('Разовое занятие', 'Разавы занятак') }} ≈ {{ plan.firstPrice }} BYN. {{ t('Цены уточним при записи.', 'Цэны ўдакладнім пры запісе.') }}</p>
          </template>
          <button class="primary" type="button" @click="openBooking">
            {{ plan.selected ? t('Записаться на занятие', 'Запісацца на занятак') : t('Хочу совет педагога', 'Хачу параду педагога') }}
            <QuizIcon name="arrow" />
          </button>
          <button type="button" class="secondary" @click="show('choose')">{{ t('Изменить ответы', 'Змяніць адказы') }}</button>
        </section>

        <section v-else-if="screen === 'done'" class="quiz-page done">
          <QuizIcon name="check" />
          <p>{{ plan.summary }}</p>
          <button class="primary" type="button" @click="show('choose')">{{ t('Подобрать другие занятия', 'Падабраць іншыя заняткі') }}</button>
        </section>

        <section v-if="booked" v-show="screen === 'book'" class="quiz-page booking">
          <div class="panel-label eyebrow">{{ t('Запись в студию', 'Запіс у студыю') }}</div>
          <p>{{ plan.summary }}</p>
          <CassetteForm :calculator-summary="plan.summary" @submitted="submitted" />
          <p class="fine">{{ t('Достаточно телефона. Имя и сообщение по желанию.', 'Дастаткова тэлефона. Імя і паведамленне па жаданні.') }}</p>
          <button type="button" class="secondary" @click="show('plan')">{{ t('К моему плану', 'Да майго плана') }}</button>
          <a class="contact" :href="'https://t.me/' + site.telephone" target="_blank" rel="noopener noreferrer">
            {{ t('Написать студии в Telegram', 'Напісаць студыі ў Telegram') }}
          </a>
        </section>
      </div>
    </div>
    <ul class="benefits" v-if="screen === 'choose'">
      <li><QuizIcon name="calendar" />{{ t('План на первый месяц', 'План на першы месяц') }}</li>
      <li><QuizIcon name="skill" />{{ t('Советы для практики', 'Парады для практыкі') }}</li>
      <li><QuizIcon name="bolt" />{{ t('Стоимость занятий', 'Кошт заняткаў') }}</li>
    </ul>
  </div>
</template>

<style scoped lang="scss">
.music-quiz {
  --cream: #fff4e8;
  --gold: #f9cf98;
  --muted: #dfd3c8;
  --hairline: rgba(255, 235, 214, .34);
  --lit: linear-gradient(158deg, #ffe2b3, #efbc86 65%, #e5a770);
  isolation: isolate;
  position: relative;
  scroll-margin-top: 24px;
  font: 400 16px/1.45 Roboto, Arial, sans-serif;
  color: var(--cream);
  button, select, a {
    font: inherit;
    color: inherit;
    background: none;
    cursor: pointer;
    border: none;
    padding: 0;
    -webkit-tap-highlight-color: transparent;
    touch-action: manipulation;
    &:focus-visible { outline: 2px solid var(--gold); outline-offset: 3px; }
  }
  p, span { font: inherit; color: inherit; }
  strong { font-weight: 500; }
  svg { flex-shrink: 0; }
}
.quiz-content {
  display: grid;
  grid-template-columns: minmax(0, 1fr) var(--quiz-column, 48%);
  align-items: start;
  gap: clamp(24px, 4.2vw, 84px);
  margin: 0 auto;
}
.music-quiz .eyebrow {
  text-transform: uppercase;
  font-size: 12px;
  letter-spacing: .18em;
  line-height: 1.5;
  font-weight: 500;
  color: #f3dbc3;
}
.pitch {
  padding-top: clamp(32px, 6vh, 74px);
  padding-left: min(3vw, 40px);
  max-width: 510px;
  text-shadow: 0 1px 14px #210d04b8;
  h2 {
    margin: 20px 0 18px;
    color: var(--cream);
    font-weight: 300;
    font-size: clamp(36px, 4.35vw, 62px);
    letter-spacing: -.025em;
    line-height: 1.1;
    text-wrap: balance;
  }
  p { font-size: clamp(16px, 1.52vw, 20px); color: #f5e8db; line-height: 1.42; max-width: 410px; }
  .doubt {
    display: inline-flex;
    align-items: center;
    gap: 9px;
    margin-top: 20px;
    min-height: 44px;
    font-size: 15px;
    text-align: left;
    color: #ffdfb6;
    text-shadow: 0 1px 8px #170901;
    &:hover { text-decoration: underline; text-underline-offset: .25em; }
  }
}
.quiz-panel {
  width: 100%;
  max-width: 576px;
  justify-self: end;
  padding: clamp(24px, 2.8vw, 38px);
  border: 1px solid rgba(255, 239, 225, .43);
  border-radius: 23px;
  background: rgba(20, 16, 14, .86);
  box-shadow: 0 16px 64px #0b050218;
  &:focus { outline: none; }
}
.panel-label { margin-bottom: 22px; }
.panel-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  .faq-link {
    color: var(--gold);
    font-size: 13px;
    display: inline-flex;
    align-items: center;
    gap: 6px;
    min-height: 44px;
    margin-block: -10px;
    svg { width: 17px; }
    &:hover { color: #fff; }
  }
}
fieldset {
  padding: 0;
  margin: 0;
  min-width: 0;
  position: relative;
  & + fieldset { margin-top: clamp(18px, 2.65vh, 29px); }
}
legend { padding: 0; font-size: 16px; font-weight: 400; line-height: 1.35; margin: 0 0 10px; }
.direction {
  legend { max-width: calc(100% - 75px); }
  .more {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    position: absolute;
    right: 0;
    top: -42px;
    font-size: 13px;
    color: var(--gold);
    min-height: 41px;
    svg { width: 14px; }
    &:hover { color: #fff; }
  }
}
[aria-expanded="true"] svg { transform: rotate(180deg); }
.options {
  display: grid;
  grid-template-columns: repeat(var(--cols, 3), minmax(0, 1fr));
  grid-auto-rows: 1fr;
  gap: 10px;
}
.goal .options { grid-template-columns: repeat(2, minmax(0, 1fr)); }
.music-quiz .option {
  min-height: 47px;
  padding: 8px 5px;
  background-color: #0e0b0947;
  border: 1px solid var(--hairline);
  border-radius: 11px;
  color: var(--cream);
  font-size: 14px;
  line-height: 1.22;
  text-align: center;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 9px;
  overflow-wrap: anywhere;
  svg { color: #e7d9c8; }
  &[aria-pressed="true"] {
    background: var(--lit);
    border-color: #ffd7a7;
    box-shadow: inset 0 1px 1px #fff5;
    color: #211508;
    font-weight: 500;
    svg { color: inherit; }
  }
  &:active { transform: scale(.97); }
}
.frequency .option { font-size: 16px; }
.quote {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 3px 10px;
  flex-wrap: wrap;
  color: var(--muted);
  font-size: 14px;
  margin-top: 20px;
  strong { color: var(--gold); font-size: 18px; font-variant-numeric: tabular-nums; }
  strong span { font-weight: 400; font-size: 13px; }
}
.music-quiz .primary, .booking :deep(.cassette-form button.btn) {
  width: 100%;
  margin: 18px 0 0;
  padding: 12px 18px;
  min-height: 56px;
  height: auto;
  border: 0;
  border-radius: 50px;
  background: var(--lit);
  color: #24170b;
  font: 500 18px/1.3 Roboto, Arial, sans-serif;
  text-transform: none;
  letter-spacing: normal;
  white-space: normal;
  display: flex;
  gap: 10px;
  align-items: center;
  justify-content: center;
}
.music-quiz .hint, .music-quiz .fine {
  color: #c7b9ae;
  margin: 10px 0 0;
  font-size: 13px;
  line-height: 1.4;
}
.music-quiz .hint { text-align: center; font-size: 12px; }
.benefits {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: clamp(40px, 7vw, 105px);
  color: #f5e6d7;
  padding-top: 40px;
  li { display: flex; align-items: center; font: 400 14px/1.3 Roboto, sans-serif; gap: 12px; max-width: 150px; }
  svg { width: 30px; height: 30px; stroke-width: 1.2; color: #f5dcbf; }
}
.music-quiz select {
  margin: 16px 0;
  padding: 10px;
  width: 100%;
  border-radius: 10px;
  border: 1px solid var(--hairline);
  background: #211b16;
}
.faq {
  border-bottom: 1px solid var(--hairline);
  button { text-align: left; display: flex; align-items: center; gap: 12px; width: 100%; padding: 15px 0; justify-content: space-between; }
  svg { color: var(--gold); }
  p { color: var(--muted); margin-bottom: 18px; font-size: 15px; }
}
.plan {
  .panel-label { margin: 0; color: var(--gold); }
  .recap { font-size: 21px; margin: 6px 0 0; }
  ol { list-style: none; margin: 16px 0 22px; }
  li { display: flex; gap: 16px; margin: 15px 0 0; }
  li span { color: var(--gold); font-size: 14px; padding-top: 2px; }
  li p, .cue { font-size: 15px; color: var(--muted); margin-top: 3px; }
  .cue { margin-top: 12px; }
  .quote { border-top: 1px solid var(--hairline); padding-top: 15px; }
}
.music-quiz .secondary, .music-quiz .contact {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 14px;
  min-height: 44px;
  color: var(--gold);
  text-decoration: underline;
  text-underline-offset: 4px;
}
.booking {
  p { line-height: 1.6; }
  :deep(.cassette-form) { padding: 6px 0 0; max-width: none !important; }
  :deep(.q-form) { display: grid; margin: 0; }
  :deep(.q-form > *) { margin: 8px 0 0; min-width: 0; }
  :deep(.mask) { display: none; }
  :deep(.q-field__control) { color: var(--gold); }
  :deep(.q-field__native) { font-size: 16px; }
  :deep(.q-textarea .q-field__native) { height: 94px; }
  :deep(button.btn:focus-visible) { outline: 2px solid var(--gold); outline-offset: 3px; }
}
.done > svg { width: 50px; height: 50px; color: var(--gold); margin-bottom: 16px; }
@media (hover: hover) {
  .music-quiz .option:hover { border-color: var(--gold); background-color: #edb4701f; }
  .music-quiz .primary:hover, .booking :deep(button.btn:hover) { filter: brightness(1.08); }
  .primary:hover svg { transform: translateX(4px); }
}
@media (prefers-reduced-motion: no-preference) {
  .pitch h2, .faq p, .cue, .plan, .booking, .done { animation: quiz-enter .23s ease-out; }
  .option, .primary, svg { transition: transform .2s ease, border-color .2s ease, background-color .2s ease; }
}
@keyframes quiz-enter { from { opacity: .45; transform: translateY(5px); } }
@media (min-width: 780px) and (max-height: 850px) {

  .quiz-panel { padding: 20px 28px; }
  .panel-label { margin-bottom: 15px; }
  fieldset + fieldset { margin-top: 14px; }
  legend { margin-bottom: 7px; }
  .music-quiz .option { min-height: 44px; }
  .quote, .music-quiz .primary { margin-top: 12px; }
  .music-quiz .primary { min-height: 50px; }
}
@media (min-width: 780px) and (max-width: 950px) {

  .quiz-content { gap: 22px; }
  .quiz-panel { padding: 24px 20px; }
  .pitch h2 { font-size: clamp(29px, 3.8vw, 36px); }
}
@media (max-width: 779px) {
  .quiz-content { grid-template-columns: 1fr; gap: 20px; max-width: 555px; width: 100%; margin: 0 auto; }
  .pitch {
    padding: 0;
    .eyebrow, .doubt { display: none; }
    h2 { font-size: clamp(27px, 7.4vw, 37px); margin: 0 0 8px; line-height: 1.12; }
    p { font-size: 15px; }
  }
  .quiz-panel { padding: clamp(15px, 4.8vw, 27px); border-radius: 18px; }
  .music-quiz .eyebrow { font-size: 11px; letter-spacing: .12em; }
  .panel-label { margin-bottom: 16px; }
  .benefits { gap: 12px; padding-top: 20px; justify-content: space-around; }
  .benefits li { font-size: 12px; flex-direction: column; text-align: center; max-width: 95px; gap: 6px; }
  .benefits svg { width: 25px; height: 25px; }
  legend { font-size: 15px; margin-bottom: 8px; }
  fieldset + fieldset { margin-top: 16px; }
  .options { gap: 7px; }
  .music-quiz .option { padding: 6px 3px; gap: 5px; font-size: 13px; min-height: 44px; }
  .option svg { width: 19px; height: 19px; }
  .music-quiz .primary { font-size: 16px; min-height: 50px; }
  .booking { padding-bottom: 26px; }
  .quote { margin-top: 14px; font-size: 13px; }
  .quote strong { font-size: 16px; }
}
@media (max-width: 505px) {
  .direction .option, .level .option { flex-direction: column; }
  .direction .option, .level .option, .habit .option { font-size: clamp(11px, 3.35vw, 14px); }
  .panel-top .faq-link { font-size: 12px; gap: 4px; }
}
@media (max-width: 360px) {
  .options { gap: 5px; }
  .panel-top .faq-link svg { display: none; }
  .goal .option { flex-direction: column; }
  .pitch p { font-size: 14px; }
  .quote { font-size: 12px; }
  .quote strong { font-size: 14px; }
  .quiz-panel { padding: 14px 11px; }
}
</style>
