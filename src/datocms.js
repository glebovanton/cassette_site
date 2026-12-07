import cmsData from './generated/cms.json';
import { HOMEPAGE_QUERY } from './statics/consts.js';

export async function request({ query, variables, preview } = {}) {
  if (
    preview ||
    query !== HOMEPAGE_QUERY ||
    variables?.limit !== 50
  ) {
    throw new Error('Unsupported CMS request');
  }

  return cmsData;
}
