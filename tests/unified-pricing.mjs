import assert from 'node:assert/strict';
import { pricingFor, amountByn, directionsFor, migrationRate, tariffText } from '../src/site/unified-pricing.js';
import { toByn, tariffByn } from '../src/site/calculator-pricing.js';
import { pageInfo } from '../src/site/pages.js';
import { renderService } from '../scripts/render-site.mjs';
const entries = [35,60,80,215,285,395,525,580,770,795,40,145,270,30,98,250,300,350,100,370,690,35,115];
const usd = [11.6079,19.8992,26.5322,71.3054,94.5211,131.0029,174.1178,192.3587,255.3728,263.6641,13.2661,48.0897,89.5463,9.9496,32.502,82.9132,99.4959,116.0785,33.1653,122.7116,228.8405,11.6079,38.1401];
assert.deepEqual(usd.map(price => amountByn({price}, 'USD')), entries);
const choir = { code:'choir', pricing:{currency:'USD',tariffs:[{type:'single',sessions:1,price:9.9496},{type:'subscription',sessions:4,price:32.502}]} };
assert.equal(pricingFor([choir,choir], 'choir'), null);
assert.equal(pricingFor([{...choir,pricing:'bad'}], 'choir'), null);
assert.equal(pricingFor([{...choir,pricing:{currency:'USD',tariffs:[{type:'single',sessions:1,price:-1}]}}], 'choir'), null);
assert.equal(pricingFor([{...choir,pricing:JSON.stringify(choir.pricing)}], 'choir').currency,'USD');
const changed = {...choir,pricing:{currency:'BYN',tariffs:[{type:'single',sessions:1,price:31},{type:'subscription',sessions:4,price:99}]}};
assert.deepEqual(directionsFor([changed]).find(d=>d.id==='choir').tariffs.map(p=>toByn(p.usd,migrationRate)),[31,99]);
for (const locale of ['ru','be']) {
  const html = renderService(pageInfo('choir',locale),{allPrices:[choir]});
  assert.match(html,/30 BYN/); assert.match(html,/98 BYN/);
  assert.ok(html.includes(tariffText(choir.pricing.tariffs[0],'USD',locale)));
}
console.log('UNIFIED PRICING: OK (23 amounts, validation, CMS calculator, RU/BE static HTML)');

const live = directionsFor([choir]).find(d => d.id === 'choir').tariffs;
assert.equal(live[0].usd, 9.9496);
assert.equal(live[1].usd, 32.502);
assert.equal(tariffByn(live[1], 3.5), 114);
assert.equal(amountByn(choir.pricing.tariffs[1], 'USD', 3.5), 114);
assert.equal(tariffByn(directionsFor([changed]).find(d => d.id === 'choir').tariffs[1], 3.5), 99);
assert.match(renderService(pageInfo('choir','ru'), {allPrices:[choir]}), /data-pricing-code="choir"/);

const { validatePricingRecords, categoryFor } = await import('../src/site/unified-pricing.js');
const { directions } = await import('../src/site/calculator-pricing.js');
const records = [...new Map(directions.map(d => [categoryFor(d.id), {
  code: categoryFor(d.id), pricing: { currency: 'USD', tariffs: d.tariffs.map(t => ({
    type: t.id === 'trial' ? 'trial' : t.count === 1 ? 'single' : 'subscription', sessions: t.count, duration: t.minutes, price: t.usd
  })) }
}])).values(), { code: 'other', pricing: { currency: 'USD', onRequest: true, tariffs: [] } },
{ code: 'founder', pricing: choir.pricing }, { code: 'combined_vocal', pricing: { currency: 'USD', tariffs: [{ type: 'combined', groupSessions: 4, individualSessions: 2, price: 80 }] } }];
assert.equal(validatePricingRecords(records), true);
records[0].pricing.tariffs.push({ type: 'subscription', sessions: 20, duration: 45, price: 300 });
assert.equal(validatePricingRecords(records), true);
assert.equal(validatePricingRecords([...records, records[0]]), false);
records[0].pricing.tariffs.shift();
assert.equal(validatePricingRecords(records), false);
console.log('FLEXIBLE CMS VALIDATION: OK');

const { HOMEPAGE_QUERY } = await import("../src/statics/consts.js");
assert.doesNotMatch(HOMEPAGE_QUERY, /_allTariffsLocales/);
