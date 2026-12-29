<script setup>
defineProps({ name: { type: String, required: true } });
</script>

<template>
  <img class="cassette-social-icon" :src="`/media/icons/${name}.svg`" width="18" height="18" alt="" aria-hidden="true" />
</template>

<style scoped>
.cassette-social-icon { display: inline-block; object-fit: contain; vertical-align: middle; }
</style>
