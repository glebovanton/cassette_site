import { spaIds, localeCodes, defaultLocale, pagePath } from '../site/pages.js';
import IndexPage from 'pages/IndexPage.vue';

const components = {
  home: IndexPage,
  students: () => import('pages/StudentsPage.vue'),
  feedback: () => import('pages/FeedbackPage.vue'),
  temp: () => import('pages/TempPage.vue'),
};

const routes = spaIds.flatMap((id) => localeCodes.map((locale) => ({
  path: pagePath(id, locale),
  name: `${id === 'home' ? 'main' : id}${locale === defaultLocale ? '' : `-${locale}`}`,
  component: components[id],
  meta: { pageId: id, locale },
})));
routes.push({ path: '/:catchAll(.*)*', component: () => import('pages/ErrorNotFound.vue') });
export default routes;
