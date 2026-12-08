<script setup>
import FlipCountdown from '../components/FlipCountdown.vue';
import CustomFooter from '../components/CustomFooter.vue';
import { computed } from 'vue';
import { useRoute } from 'vue-router';
import { pageInfo } from 'src/site/pages.js';
import pianoMp4 from '../statics/piano/piano.mp4?url';
import pianoWebm from '../statics/piano/piano.webm?url';
import pianoOgv from '../statics/piano/piano.ogv?url';
const route = useRoute();
const seo = computed(() => pageInfo('temp', route.meta.locale || 'be'));
</script>

<template>
  <div class="flex flex-center">
    <video autoplay loop muted id="background" class="background">
      <source :src="pianoMp4" type="video/mp4"/>
      <source :src="pianoWebm" type="video/webm"/>
      <source :src="pianoOgv" type="video/ogg"/>
    </video>
    <div class="bgimg">
      <div class="middle">
        <h1>{{ seo.h1 }}</h1>
        <hr/>
        <h6>{{ seo.locale === 'ru' ? 'Осталось:' : 'Засталося:' }}</h6>
        <FlipCountdown class="flip-countdown" deadline="2026-03-01 00:00:00"/>
      </div>
      <div class="bottomleft">
        <a href="tel:+375291777085">+375 29 177-70-85</a>
      </div>
    </div>
    <CustomFooter/>
  </div>
</template>

<style lang="scss" scoped>
.background {
  background-color: $primary;
  display: none;
  position: fixed;
  top: 50%;
  left: 50%;
  min-width: 100%;
  min-height: 100%;
  width: auto;
  height: auto;
  z-index: -1;
  transform: translateX(-50%) translateY(-50%);
  @include at-break($break--base) {
    display: block;
  }
}

.bgimg {
  background-color: #0404044d;
  width: 100%;
  min-height: 100vh;
  color: white;
  font-size: 25px;
}

.topleft {
  position: absolute;
  top: 0;
  left: 16px;
  @include under-break($break--base) {
    font-size: 40px;
    left: 0;
  }

  img {
    font-size: 15rem;
    @include under-break($break--base) {
      font-size: 11rem;
    }
  }
}

.bottomleft {
  position: absolute;
  bottom: 0;
  left: 16px;
}

.middle {
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  text-align: center;
}

h1 {
  margin-top: calc($spacer * 4);
}

h6 {
  margin-top: calc($spacer / 4);
  margin-bottom: calc($spacer / 4);
}

hr {
  margin: auto;
  width: 40%;
}
</style>
