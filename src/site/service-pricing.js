import { createCmsClient } from '../cms-client.js';
import { readRate, refreshRate } from './calculator-rate.js';
import { pricingFor, tariffText } from './unified-pricing.js';

const list = document.querySelector('[data-pricing-code]');
if (list) {
  const loadCms = createCmsClient(null);
  let rate = readRate().rate;
  let value;
  const render = () => {
    if (!value || !value.tariffs.length) return;
    const labels = value.tariffs.map(tariff => tariffText(tariff, value.currency, list.dataset.pricingLocale, rate));
    if (labels.length === list.children.length && labels.every((label, index) => list.children[index].textContent === label)) return;
    list.replaceChildren(...labels.map(label => {
      const li = document.createElement('li');
      li.textContent = label;
      return li;
    }));
  };
  loadCms().then(cms => {
    value = pricingFor(cms?.allPrices, list.dataset.pricingCode);
    render();
  });
  refreshRate().then(next => {
    rate = next;
    render();
  });
}
