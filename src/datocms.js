import cmsData from './generated/cms.json';
import { HOMEPAGE_QUERY } from './statics/consts.js';
import { validatePricingRecords } from './site/unified-pricing.js';
import { createCmsClient } from './cms-client.js';
import { localizeCmsImages, readCmsMediaMap } from './site/cms-media.js';

const mediaMap = readCmsMediaMap();
export const initialCmsData = localizeCmsImages(cmsData, mediaMap);
const loadCms = createCmsClient(cmsData);

export async function request({ query, variables, preview } = {}) {
  if (
    preview ||
    query !== HOMEPAGE_QUERY ||
    variables?.limit !== 50
  ) {
    throw new Error('Unsupported CMS request');
  }

  const live = await loadCms();
  return localizeCmsImages(validatePricingRecords(live?.allPrices) ? live : { ...live, allPrices: cmsData.allPrices }, mediaMap);
}
