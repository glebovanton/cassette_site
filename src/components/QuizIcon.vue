<script setup>
defineProps({ name: { type: String, required: true } });
const paths = {
  vocal: 'M8 6a4 4 0 0 1 8 0v5a4 4 0 0 1-8 0z M5 10v1a7 7 0 0 0 14 0v-1 M12 18v4 M9 22h6',
  guitar: 'M13 8l5-5 3-1 1 1-1 3-5 5c.7 2.7-.4 4.7-3.3 5.3-.5.1-1 .6-1.1 1.1C11 22.1 6.5 23 3.5 20s-2.1-7.5 2.6-8.1c.5-.1 1-.6 1.1-1.1C7.8 8 10 7 13 8z M10 14l10-10 M5 16l3 3 M16 5l2 2 M18 9l2 2',
  choir: 'M8.8 6.5a3.2 3.2 0 1 0 6.4 0 3.2 3.2 0 1 0-6.4 0 M6 20v-2a6 6 0 0 1 12 0v2z M6 5a3 3 0 0 0 0 6 M18 5a3 3 0 0 1 0 6 M4 13q-3 1-3 6h2 M20 13q3 1 3 6h-2',
  piano: 'M4 4h16a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z M6 4v9h3V4 M15 4v9h3V4 M7.5 13v7 M16.5 13v7 M12 4v16',
  ukulele: 'M12 8l6-6 4 4-6 6q.5 3-3 3.5Q12 23 6 21q-6-3-3-8 1-1.5 4-2 1-4 5-3z M9 14l11-11 M5 16l3 3',
  violin: 'M11 7l5-6 2 2-6 6 M8 8q-4-1-4 3 5 0 2 3-8 3-1 7 4 3 6-4-2-3 2-3 4-1 1-4 M5 18l8-11 M4 15l4 4 M15 22l7-16',
  ensemble: 'M2 20v-3a5 5 0 0 1 10 0v3 M4 6a3 3 0 1 0 6 0 3 3 0 0 0-6 0 M14 6a3 3 0 1 0 6 0 3 3 0 0 0-6 0 M14 13a5 5 0 0 1 8 4v3',
  band: 'M8 17a3 3 0 1 0 0 .1V5l12-2v12a3 3 0 1 0 0 .1 M8 9l12-2',
  beginner: 'M3 14h4v7H3z M10 9h4v12h-4z M17 3h4v18h-4z',
  amateur: 'M2 14c2-5 4-8 6-8 4 0 4 12 8 12 2 0 4-3 6-8',
  advanced: 'M12 2l3 6.5 7 1-5 5 1.2 7-6.2-3.4-6.2 3.4 1.2-7-5-5 7-1z',
  song: 'M10 17a4 3.5 0 1 1-4-3.5q4 0 4 3.5V3q2 3 6 4t3 6',
  stage: 'M2 3h20v18h-4q-3-4-3-9M2 3v18h4q3-4 3-9 M2 15q8-4 8-12 M22 15q-8-4-8-12 M10 3v3h4V3',
  skill: 'M2 7h4m6 0h10M2 17h11m6 0h3 M6 7a3 3 0 1 0 6 0 3 3 0 0 0-6 0 M13 17a3 3 0 1 0 6 0 3 3 0 0 0-6 0',
  joy: 'M12 21C11 20 2 14 2 8.4 2 3 8 1 12 6c4-5 10-3 10 2.4C22 14 13 20 12 21Z',
  calendar: 'M5 5h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V7q0-2 2-2z M7 2v6 M17 2v6 M3 11h18 M8 15h.1 M12 15h.1 M16 15h.1 M8 18h.1 M12 18h.1',
  bolt: 'M13 2 4 14h7l-1 8 10-13h-8z',
  arrow: 'M4 12h16m-6-6 6 6-6 6',
  down: 'M5 9l7 7 7-7',
  question: 'M2 12a10 10 0 1 1 20 0 10 10 0 1 1-20 0 M9 9a3 3 0 1 1 5 2.2q-2 1-2 3 M12 17h.01',
  check: 'M4 12l5 5L20 6',
};
</script>

<template>
  <svg width="21" height="21" viewBox="0 0 24 24" aria-hidden="true" fill="none"
       stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
    <path :d="paths[name]" />
  </svg>
</template>
