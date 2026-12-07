import { defineBoot } from '#q-app';
import store from '../store/index.js';

export default defineBoot(({ app }) => {
  app.use(store);
});
