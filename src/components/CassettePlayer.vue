<script setup>
import { ref } from 'vue';
import { defaultThumbnail } from 'src/statics/consts.js';

const failed = ref(false);

defineProps({
  videoSrc: {
    type: String,
    required: true,
  },
  thumbnail: {
    type: String,
    default: defaultThumbnail,
  },
  label: {
    type: String,
    default: '',
  },
  fallbackLabel: {
    type: String,
    default: 'MP4',
  },
});
</script>

<template>
  <div class="video-wrapper">
    <div class="video-frame">
      <video
        class="cassette-video"
        controls
        playsinline
        webkit-playsinline
        preload="none"
        :src="videoSrc"
        :poster="thumbnail || defaultThumbnail"
        :aria-label="label || undefined"
        @error="failed = true"
        @loadedmetadata="failed = false"
      >
        <a :href="videoSrc">{{ fallbackLabel }}</a>
      </video>
    </div>
    <p v-if="failed" class="video-fallback" role="status">
      <a :href="videoSrc">{{ fallbackLabel }}</a>
    </p>
  </div>
</template>

<style scoped>
.video-wrapper {
  width: 100%;
  max-width: 720px;
  margin: 0 auto;
}

/* Reserve the previous 4:3 player area, including browsers without aspect-ratio. */
.video-frame {
  position: relative;
  width: 100%;
  padding-top: 75%;
  background-color: #000;
}

.cassette-video {
  position: absolute;
  top: 0;
  left: 0;
  display: block;
  width: 100%;
  height: 100%;
  object-fit: contain;
}

.video-fallback {
  margin: 0.5em 0 0;
}

.video-fallback a {
  color: inherit;
  text-decoration: underline;
}
</style>
