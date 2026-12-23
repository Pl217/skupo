import { trendChart } from './chart.ts';
import { type Item, loadMenu, loadPlaces, type Menu, type Place, type ReadJson } from './data.ts';
import { dishRow, itemChange } from './dish.ts';
import { el } from './dom.ts';
import { perYear, type TrendPoint, trend } from './prices.ts';
import { dateText, fold, monthText, percentText } from './text.ts';

const HIDE_DRINKS = 'bez-pica';
const SHORTEST_SEARCH = 2;
const MOST_RESULTS = 100;

type Site = { url: URL; read: ReadJson; storage: Storage };
type Known = { place: Place; menu: Menu };

const shown = (items: readonly Item[], hideDrinks: boolean): Item[] =>
  items.filter((item) => !(hideDrinks && item.kind === 'drink'));

/** The switch that hides drinks; the choice is remembered in this browser. */
const drinksSwitch = (storage: Storage, onChange: () => void) => {
  const box = el('input', { type: 'checkbox' });
  box.checked = storage.getItem(HIDE_DRINKS) === 'da';
  box.addEventListener('change', () => {
    storage.setItem(HIDE_DRINKS, box.checked ? 'da' : 'ne');
    onChange();
  });
  return { box, label: el('label', { class: 'switch' }, box, 'Sakrij pića') };
};

/** "+81% od juna 2018., prosečno +7% godišnje" */
const summary = (points: readonly TrendPoint[], copies: Menu['copies']): (Node | string)[] => {
  const last = points.at(-1);
  const start = copies[0].date;
  if (last === undefined || last.date === start) {
    return [`Cene se prate od ${dateText(start)}`];
  }
  const rate = percentText(perYear(last.change, start, last.date));
  return [
    el('b', {}, percentText(last.change)),
    ` od ${monthText(start)}, prosečno ${rate} godišnje`,
  ];
};

const card = ({ place, menu }: Known, hideDrinks: boolean): HTMLLIElement => {
  const items = shown(menu.items, hideDrinks);
  return el(
    'li',
    { class: 'card' },
    el('h2', {}, el('a', { href: `?m=${place.slug}` }, place.name)),
    el('p', { class: 'muted' }, place.address),
    el('p', { class: 'change' }, ...summary(trend(menu.copies, items), menu.copies)),
  );
};

const results = (known: readonly Known[], words: string, hideDrinks: boolean): Node[] => {
  const found = known.flatMap(({ place, menu }) =>
    shown(menu.items, hideDrinks)
      .filter((item) => item.gone === undefined && fold(item.name).includes(words))
      .map((item) => ({ item, place })),
  );
  if (found.length === 0) {
    return [el('p', {}, 'Nema takvog jela.')];
  }
  const count =
    found.length > MOST_RESULTS
      ? `Prvih ${MOST_RESULTS} od ${found.length} rezultata`
      : `Rezultata: ${found.length}`;
  const rows = found.slice(0, MOST_RESULTS).map(({ item, place }) => dishRow(item, place.name));
  return [el('p', { class: 'muted' }, count), el('ul', { class: 'dishes' }, ...rows)];
};

const homePage = async (places: readonly Place[], site: Site): Promise<Node[]> => {
  const known = await Promise.all(
    places.map(async (place) => ({ place, menu: await loadMenu(site.read, place.slug) })),
  );
  const list = el('div', { 'aria-live': 'polite' });
  const search = el('input', { type: 'search', placeholder: 'npr. ćevapi', autocomplete: 'off' });
  const draw = (): void => {
    const words = fold(search.value.trim());
    list.replaceChildren(
      ...(words.length < SHORTEST_SEARCH
        ? [el('ul', { class: 'cards' }, ...known.map((one) => card(one, drinks.box.checked)))]
        : results(known, words, drinks.box.checked)),
    );
  };
  const drinks = drinksSwitch(site.storage, draw);
  search.addEventListener('input', draw);
  draw();
  return [
    el('h1', {}, 'Koliko su poskupeli niški restorani'),
    el(
      'p',
      { class: 'lead' },
      'Cene iz jelovnika na sajtovima restorana, sada i ranije. ',
      'Procenat je tipična promena cene stavki koje su sve vreme na jelovniku.',
    ),
    el(
      'div',
      { class: 'controls' },
      el('label', { class: 'search' }, 'Traži jelo u svim mestima', search),
      drinks.label,
    ),
    list,
  ];
};

const section = (title: string, items: readonly Item[]): Node[] =>
  items.length === 0
    ? []
    : [el('h2', {}, title), el('ul', { class: 'dishes' }, ...items.map((item) => dishRow(item)))];

const trendSection = (points: readonly TrendPoint[]): Node[] => {
  if (points.length < 2) {
    return [];
  }
  const rows = points.map((point) =>
    el(
      'tr',
      {},
      el('td', {}, dateText(point.date)),
      el('td', {}, percentText(point.change)),
      el('td', {}, `${point.dishes}`),
    ),
  );
  const head = ['Datum jelovnika', 'Tipična promena', 'Upoređeno stavki'];
  return [
    el(
      'figure',
      {},
      el('figcaption', {}, 'Tipična promena cena od prvog sačuvanog jelovnika'),
      trendChart(points),
      el(
        'details',
        { class: 'numbers' },
        el('summary', {}, 'Prikaži brojeve'),
        el(
          'table',
          {},
          el('thead', {}, el('tr', {}, ...head.map((text) => el('th', { scope: 'col' }, text)))),
          el('tbody', {}, ...rows),
        ),
      ),
    ),
  ];
};

const placePage = async (place: Place, site: Site): Promise<Node[]> => {
  const menu = await loadMenu(site.read, place.slug);
  const list = el('div');
  const order = el(
    'select',
    {},
    el('option', { value: 'menu' }, 'kao u jelovniku'),
    el('option', { value: 'change' }, 'najviše poskupelo'),
  );
  const draw = (): void => {
    const items = shown(menu.items, drinks.box.checked);
    const sorted =
      order.value === 'change' ? items.toSorted((a, b) => itemChange(b) - itemChange(a)) : items;
    const groups = Object.groupBy(sorted, (item) => (item.gone === undefined ? item.kind : 'gone'));
    const points = trend(menu.copies, items);
    list.replaceChildren(
      el('p', { class: 'change' }, ...summary(points, menu.copies)),
      ...trendSection(points),
      ...section('Hrana', groups.food ?? []),
      ...section('Piće', groups.drink ?? []),
      ...section('Više nije na jelovniku', groups.gone ?? []),
    );
  };
  const drinks = drinksSwitch(site.storage, draw);
  order.addEventListener('change', draw);
  draw();
  let checked = '';
  for (const copy of menu.copies) {
    checked = copy.date; // the copies are in date order
  }
  return [
    el('p', {}, el('a', { href: './' }, '← Sva mesta')),
    el('h1', {}, place.name),
    el(
      'p',
      { class: 'muted' },
      `${place.address} · `,
      el('a', { href: place.url, rel: 'noreferrer' }, 'jelovnik na sajtu restorana'),
      ` · provereno ${dateText(checked)}`,
    ),
    el('div', { class: 'controls' }, el('label', {}, 'Redosled ', order), drinks.label),
    list,
  ];
};

const content = async (site: Site): Promise<Node[]> => {
  const places = await loadPlaces(site.read);
  const slug = site.url.searchParams.get('m');
  if (slug === null) {
    return homePage(places, site);
  }
  const place = new Map(places.map((one) => [one.slug, one])).get(slug);
  return place === undefined
    ? [el('h1', {}, 'Nema tog mesta'), el('p', {}, el('a', { href: './' }, '← Sva mesta'))]
    : placePage(place, site);
};

/** Fills the page: all places, or the one named in the address (`?m=izvor`). */
export const renderPage = async (root: Element, site: Site): Promise<void> => {
  try {
    root.replaceChildren(...(await content(site)));
  } catch (error) {
    root.replaceChildren(el('p', { role: 'alert' }, 'Podaci trenutno ne mogu da se učitaju.'));
    throw error;
  }
};
