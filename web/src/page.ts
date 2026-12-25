import { ageOf } from './age.ts';
import { trendChart } from './chart.ts';
import { type Item, loadMenu, loadPlaces, type Menu, type Place, type ReadJson } from './data.ts';
import { dishRow, itemChange } from './dish.ts';
import { el } from './dom.ts';
import { perYear, type TrendPoint, trend, yearOf } from './prices.ts';
import { dateText, fold, monthText, percentText } from './text.ts';

const HIDE_DRINKS = 'bez-pica';
const SHORTEST_SEARCH = 2;
const MOST_RESULTS = 100;
const FEWEST_COMPARED = 3; // fewer dishes say little about a whole section
const SHORTEST_TREND = 0.25; // years; a yearly rate from less than that would mislead
const KIND_TITLES = { food: 'Hrana', drink: 'Piće' } as const;

type Site = { url: URL; read: ReadJson; storage: Storage | null; today: string };
type Known = { place: Place; menu: Menu };

const shown = (items: readonly Item[], hideDrinks: boolean): Item[] =>
  items.filter((item) => !(hideDrinks && item.kind === 'drink'));

/** The switch that hides drinks; the choice is remembered in this browser, if it allows that. */
const drinksSwitch = (storage: Storage | null, onChange: () => void) => {
  const box = el('input', { type: 'checkbox' });
  box.checked = storage?.getItem(HIDE_DRINKS) === 'da';
  box.addEventListener('change', () => {
    storage?.setItem(HIDE_DRINKS, box.checked ? 'da' : 'ne');
    onChange();
  });
  return { box, label: el('label', { class: 'switch' }, box, 'Sakrij pića') };
};

/** The day an old menu's prices are from; they say nothing about the time after it. */
const oldSince = (menu: Menu, today: string): string | undefined =>
  ageOf(menu, today) === 'fresh' ? undefined : menu.changed;

/** Warns that a menu has not changed for over six months, and louder when for over a year. */
const ageWarning = (menu: Menu, today: string): Node[] => {
  const age = ageOf(menu, today);
  if (age === 'fresh') {
    return [];
  }
  const unchanged = `nije menjan od ${dateText(menu.changed)}`;
  return age === 'aging'
    ? [el('p', { class: 'aging' }, `Jelovnik ${unchanged} Cene su možda veće.`)]
    : [
        el(
          'p',
          { class: 'outdated' },
          el('strong', {}, 'Zastareo jelovnik: '),
          `${unchanged} Cene su verovatno veće.`,
        ),
      ];
};

/**
 * The days to show in a trend: each change, and the last check, when the prices still applied.
 * An old menu is still there at the last check, but maybe not its prices.
 */
const trendDays = (menu: Menu, today: string): Menu['copies'] =>
  oldSince(menu, today) !== undefined || menu.copies.some(({ date }) => date === menu.checked)
    ? menu.copies
    : [...menu.copies, { date: menu.checked }];

const trendOf = (menu: Menu, kind: Item['kind'], today: string): TrendPoint[] =>
  trend(
    trendDays(menu, today),
    menu.items.filter((item) => item.kind === kind),
  );

/** "+106% od juna 2018., prosečno +9% godišnje" for food, and a smaller line for drinks. */
const summary = (menu: Menu, hideDrinks: boolean, today: string): Node[] => {
  const start = menu.copies[0].date;
  const food = trendOf(menu, 'food', today).at(-1);
  const short = food === undefined || yearOf(food.date) - yearOf(start) < SHORTEST_TREND;
  if (food === undefined || (short && food.change === 0)) {
    return [el('p', { class: 'change' }, `Cene se prate od ${dateText(start)}`)];
  }
  const rate = short
    ? ''
    : `, prosečno ${percentText(perYear(food.change, start, food.date))} godišnje`;
  const end = oldSince(menu, today) === undefined ? '' : ` do ${monthText(food.date)}`;
  const main = el(
    'p',
    { class: 'change' },
    'Hrana ',
    el('b', {}, percentText(food.change)),
    ` od ${monthText(start)}${end}${rate}`,
  );
  const drinks = trendOf(menu, 'drink', today).at(-1);
  return hideDrinks || drinks === undefined
    ? [main]
    : [main, el('p', { class: 'muted' }, `Pića ${percentText(drinks.change)}`)];
};

const card = ({ place, menu }: Known, hideDrinks: boolean, today: string): HTMLLIElement =>
  el(
    'li',
    { class: 'card' },
    el('h2', {}, el('a', { href: `?m=${place.slug}` }, place.name)),
    el('p', { class: 'muted' }, place.address),
    ...summary(menu, hideDrinks, today),
    ...ageWarning(menu, today),
  );

/** Where a dish found by a search is served, and how old that menu is when that matters. */
const foundAt = ({ place, menu }: Known, today: string): string =>
  ageOf(menu, today) === 'fresh'
    ? place.name
    : `${place.name}, jelovnik iz ${monthText(menu.changed)}`;

const results = (
  known: readonly Known[],
  words: string,
  hideDrinks: boolean,
  today: string,
): Node[] => {
  const found = known.flatMap(({ place, menu }) =>
    shown(menu.items, hideDrinks)
      .filter((item) => item.gone === undefined && fold(item.name).includes(words))
      .map((item) => ({ item, place, menu })),
  );
  if (found.length === 0) {
    return [el('p', {}, 'Nema takvog jela.')];
  }
  const count =
    found.length > MOST_RESULTS
      ? `Prvih ${MOST_RESULTS} od ${found.length} rezultata`
      : `Rezultata: ${found.length}`;
  const rows = found
    .slice(0, MOST_RESULTS)
    .map(({ item, ...one }) =>
      dishRow(item, { note: foundAt(one, today), until: oldSince(one.menu, today) }),
    );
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
        ? [
            el(
              'ul',
              { class: 'cards' },
              ...known.map((one) => card(one, drinks.box.checked, site.today)),
            ),
          ]
        : results(known, words, drinks.box.checked, site.today)),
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
      'Cene iz jelovnika restorana, sada i ranije: sa njihovih sajtova, a gde ih nema, ',
      'sa niskimeni.rs i kudanaklopu.com. ',
      'Procenat je tipična promena cene jela koja su sve vreme na jelovniku.',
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

type Section = { title: string; items: readonly Item[] };

/** The sections of one kind, named and ordered as in the restaurant's own menu. */
const sectionsOf = (items: readonly Item[], kind: Item['kind']): Section[] =>
  [
    ...Map.groupBy(
      items.filter((item) => item.kind === kind),
      (item) => item.section ?? KIND_TITLES[kind],
    ),
  ].map(([title, dishes]) => ({ title, items: dishes }));

const sectionList = (
  sections: readonly Section[],
  copies: Menu['copies'],
  until: string | undefined,
): Node[] =>
  sections.flatMap(({ title, items }, at) => {
    const last = trend(copies, items).at(-1);
    const end = until === undefined || last === undefined ? '' : ` do ${monthText(last.date)}`;
    const rise =
      last === undefined || last.date === copies[0].date || last.dishes < FEWEST_COMPARED
        ? ''
        : ` ${percentText(last.change)} od ${monthText(copies[0].date)}${end}`;
    return [
      el('h2', { id: `s${at}` }, title, el('small', {}, rise)),
      el('ul', { class: 'dishes' }, ...items.map((item) => dishRow(item, { until }))),
    ];
  });

const contents = (sections: readonly Section[]): Node[] => {
  if (sections.length < 3) {
    return [];
  }
  const links = sections.map(({ title }, at) => el('li', {}, el('a', { href: `#s${at}` }, title)));
  return [el('nav', { 'aria-label': 'Delovi jelovnika' }, el('ul', {}, ...links))];
};

const trendSection = (menu: Menu, today: string): Node[] => {
  const points = trendOf(menu, 'food', today);
  const changes = points.filter(({ date }) => menu.copies.some((copy) => copy.date === date));
  if (changes.length < 2) {
    return [];
  }
  const rows = changes.map((point) =>
    el(
      'tr',
      {},
      el('td', {}, dateText(point.date)),
      el('td', {}, percentText(point.change)),
      el('td', {}, `${point.dishes}`),
    ),
  );
  const head = ['Datum promene', 'Tipična promena', 'Upoređeno jela'];
  return [
    el(
      'figure',
      {},
      el('figcaption', {}, 'Tipična promena cene hrane od prvog sačuvanog jelovnika'),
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
  const until = oldSince(menu, site.today);
  const list = el('div');
  const order = el(
    'select',
    {},
    el('option', { value: 'menu' }, 'kao u jelovniku'),
    el('option', { value: 'change' }, 'najviše poskupelo'),
  );
  const draw = (): void => {
    const items = shown(menu.items, drinks.box.checked);
    const current = items.filter((item) => item.gone === undefined);
    const byChange = {
      title: 'Najviše poskupelo',
      items: current.toSorted((a, b) => itemChange(b) - itemChange(a)),
    };
    const sections =
      order.value === 'change'
        ? [byChange]
        : [...sectionsOf(current, 'food'), ...sectionsOf(current, 'drink')];
    const gone = items.filter((item) => item.gone !== undefined);
    list.replaceChildren(
      ...summary(menu, drinks.box.checked, site.today),
      ...trendSection(menu, site.today),
      ...contents(sections),
      ...sectionList(sections, menu.copies, until),
      ...(gone.length === 0
        ? []
        : [
            el('h2', {}, 'Više nije na jelovniku'),
            el('ul', { class: 'dishes' }, ...gone.map((item) => dishRow(item, { until }))),
          ]),
    );
  };
  const drinks = drinksSwitch(site.storage, draw);
  order.addEventListener('change', draw);
  draw();
  return [
    el('p', {}, el('a', { href: './' }, '← Sva mesta')),
    el('h1', {}, place.name),
    el(
      'p',
      { class: 'muted' },
      `${place.address} · `,
      el(
        'a',
        { href: place.shown_at ?? place.url, rel: 'noreferrer' },
        `jelovnik na sajtu ${place.source ?? 'restorana'}`,
      ),
      // Another site may still have an old menu, so say how old it is.
      place.source !== undefined && menu.edited !== undefined ? ` od ${dateText(menu.edited)}` : '',
      ` · provereno ${dateText(menu.checked)}`,
    ),
    // The linked menu shows other prices, so say why.
    ...(place.pickup_discount === undefined
      ? []
      : [
          el(
            'p',
            { class: 'muted' },
            `Mesto nema stolove, pa su ovo cene za lično preuzimanje: ${String(place.pickup_discount)}% niže nego na jelovniku.`,
          ),
        ]),
    ...ageWarning(menu, site.today),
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
