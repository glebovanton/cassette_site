<script setup>
import SocialIcon from './SocialIcon.vue';
import { socials } from '../site/socials.js';
</script>

<template>
  <footer bordered class="footer text-white">
    <q-tabs
      no-caps
      active-color="primary"
      indicator-color="transparent"
      class="text-white on-right"
    >
      Вы можете нас найти здесь:
      <a
        v-for="(social, index) in socials"
        :key="`social-${index}`"
        class="social-icon"
        :href="social.href"
        target="_blank"
        rel="noopener noreferrer"
        :aria-label="social.label"
      >
        <SocialIcon :name="social.id" />
      </a>
    </q-tabs>
    <p class="text-caption text-weight-thin float-right on-left">
      ©2020 Glebov Anton, All Rights Reserved
    </p>
  </footer>
</template>

<style lang="scss" scoped>
.footer {
  @include at-break($break--base) {
    background-color: transparent;
  }
  .social-icon {
    padding: 0 calc($spacer/2);
  }
}
</style>
