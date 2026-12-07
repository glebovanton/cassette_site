import { createStore } from 'vuex';
import StoreCassette from './StoreCassette';

export default createStore({
  modules: {
    StoreCassette,
  },
  strict: import.meta.env.QUASAR_DEBUG,
});
