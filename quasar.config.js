import { defineConfig } from '#q-app';
import { resolve } from 'node:path';
import { createRouteEntries } from './scripts/create-route-entries.mjs';

export default defineConfig(ctx => ({
  boot: ['vuex', 'axios'],

  css: ['app.scss'],

  extras: ['roboto-font', 'material-icons'],

  build: {
    // Disable Quasar HTML minification until upstream security fixes.
    minify: false,
    extendViteConf(viteConf) {
      viteConf.build.minify = true;
      viteConf.build.cssMinify = true;
    },
    target: {
      browser: ['es2022', 'firefox115', 'chrome115', 'safari14'],
      node: 'node24',
    },

    vueRouterMode: 'history',
    publicPath: '/',
    async afterBuild() {
      if (ctx.mode.spa) await createRouteEntries(resolve(ctx.appPaths.appDir, 'dist/spa'), {
        cmsPath: resolve(ctx.appPaths.appDir, 'src/generated/cms.json'),
      });
    },
    vueOptionsAPI: true,

    alias: {
      src: ctx.appPaths.srcDir,
      app: ctx.appPaths.appDir,
      components: ctx.appPaths.resolve.src('components'),
      layouts: ctx.appPaths.resolve.src('layouts'),
      pages: ctx.appPaths.resolve.src('pages'),
      assets: ctx.appPaths.resolve.src('assets'),
      boot: ctx.appPaths.resolve.src('boot'),
      store: ctx.appPaths.resolve.src('store'),
      statics: ctx.appPaths.resolve.src('statics'),
    },
  },

  devServer: {
    host: '127.0.0.1',
    open: false,
  },

  framework: {
    plugins: ['Meta', 'Notify'],
    config: {
      notify: {},
    },
  },

  animations: [],
}));
