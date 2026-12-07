import js from '@eslint/js';
import pluginVue from 'eslint-plugin-vue';
import globals from 'globals';

export default [
  {
    ignores: [
      '**/node_modules/**',
      '**/.quasar/**',
      '**/dist/**',
      '**/public/**',
      '**/generated/**',
    ],
  },

  js.configs.recommended,
  ...pluginVue.configs['flat/essential'],

  {
    languageOptions: {
      ecmaVersion: 'latest',
      globals: globals.browser,
    },
    rules: {
      'no-unused-vars': 'warn',
      'no-debugger': 'error',
    },
  },

  {
    files: ['quasar.config.js', 'scripts/**/*.mjs'],
    languageOptions: {
      globals: globals.node,
    },
  },
];
