import { dayOf } from './age.ts';
import { el } from './dom.ts';
import { renderPage } from './page.ts';
import { readJson } from './read.ts';
import { openStorage } from './storage.ts';

const main = el('main');
document.body.prepend(main);
await renderPage(main, {
  url: new URL(location.href),
  read: readJson,
  storage: openStorage(window),
  today: dayOf(Date.now()),
});
