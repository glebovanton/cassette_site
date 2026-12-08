import cmsData from './generated/cms.json';
import { HOMEPAGE_QUERY } from './statics/consts.js';
import { createCmsClient } from './cms-client.js';

export const initialCmsData = cmsData;
const loadCms = createCmsClient(cmsData);

export async function request({ query, variables, preview } = {}) {
  if (
    preview ||
    query !== HOMEPAGE_QUERY ||
    variables?.limit !== 50
  ) {
    throw new Error('Unsupported CMS request');
  }

  return loadCms();
}
