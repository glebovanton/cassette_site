import { onMounted, readonly, ref } from 'vue';
import { readRate, refreshRate } from './calculator-rate.js';

const rate = ref(readRate().rate);
export function usePricingRate() {
  onMounted(async () => { rate.value = await refreshRate(); });
  return readonly(rate);
}
