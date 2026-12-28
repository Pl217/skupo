import { afterEach, expect, test } from 'vitest';
import type { ReadJson } from '../../src/data.ts';
import { renderPage } from '../../src/page.ts';

const place = (slug: string, name: string) => ({
  slug,
  name,
  address: 'Ulica 1',
  url: `https://${slug}.example/meni`,
  reader: 'price_below',
});

const start = '2020-01-01';
const end = '2024-01-01';
const izvor = {
  copies: [
    { date: start, origin: 'archive' },
    { date: end, origin: 'site' },
  ],
  items: [
    {
      id: 'loza',
      name: 'Loza',
      kind: 'drink',
      history: [
        { date: start, price: 100, size: '30 ml' },
        { date: end, price: 170, size: '30 ml' },
      ],
    },
    {
      id: 'gulas',
      name: 'Gulaš',
      kind: 'food',
      section: 'Kuvana jela',
      history: [{ date: start, price: 500 }],
    },
    {
      id: 'cevapi',
      name: 'Ćevapi <b>10</b>',
      kind: 'food',
      section: 'Roštilj',
      history: [
        { date: start, price: 400 },
        { date: end, price: 800 },
      ],
    },
    {
      id: 'sok',
      name: 'Sok',
      kind: 'food',
      section: 'Kuvana jela',
      history: [
        { date: start, price: 100, size: '200 g' },
        { date: end, price: 120, size: '200 ml' },
      ],
    },
    {
      id: 'riba',
      name: 'Riba',
      kind: 'food',
      gone: end,
      history: [{ date: start, price: 900 }],
    },
  ],
};
const pivnica = {
  copies: [{ date: end, origin: 'site' }],
  items: [...Array(120).keys()].map((at) => ({
    id: `pivo ${at}`,
    name: `Пиво ${at}`,
    kind: 'drink',
    history: [{ date: end, price: 300 }],
  })),
};

const files: Record<string, unknown> = {
  'places.json': [
    place('izvor', 'Izvor'),
    { ...place('pivnica', 'Pivnica'), shown_at: 'https://pivnica.example/' },
  ],
  'menus/izvor.json': izvor,
  'menus/pivnica.json': pivnica,
};
const read: ReadJson = (path) => Promise.resolve(files[path]);

const open = async (address = '', reader = read, today = end): Promise<HTMLElement> => {
  const root = document.createElement('main');
  document.body.replaceChildren(root);
  const url = new URL(address, 'https://skupo.example/');
  await renderPage(root, { url, read: reader, storage: localStorage, today });
  return root;
};

const all = (root: Element, selector: string): string[] =>
  [...root.querySelectorAll(selector)].map((element) => `${element.textContent}`);

const get = <E extends Element>(root: Element, selector: string, type: new () => E): E => {
  const found = root.querySelector(selector);
  if (!(found instanceof type)) {
    throw new TypeError(`no ${selector}`);
  }
  return found;
};

const search = (root: Element, words: string): void => {
  const box = get(root, 'input[type=search]', HTMLInputElement);
  box.value = words;
  box.dispatchEvent(new Event('input'));
};

afterEach(() => {
  localStorage.clear();
});

test('the first page lists places with their typical change', async () => {
  const root = await open();

  expect(all(root, '.card h2')).toEqual(['Izvor', 'Pivnica']);
  expect(all(root, '.card .change')).toEqual([
    'Hrana +20% od januara 2020., prosečno +5% godišnje',
    'Cene se prate od 1. januara 2024.',
  ]);
  expect(get(root, '.card a', HTMLAnchorElement).getAttribute('href')).toBe('?m=izvor');
});

test('a search ignores accents and script, and names the place', async () => {
  const root = await open();

  search(root, 'cevapi');
  expect(all(root, '.dish .line')).toEqual(['Ćevapi <b>10</b> 800 din.']);
  expect(all(root, '.dish .about')).toEqual(['Izvor+100% od januara 2020.']);

  search(root, 'pivo');
  expect(all(root, '.dish')).toHaveLength(100);
  expect(all(root, '[aria-live] > .muted')).toEqual(['Prvih 100 od 120 rezultata']);

  search(root, 'riba');
  expect(all(root, '[aria-live]')).toEqual(['Nema takvog jela.']);

  search(root, 'x');
  expect(all(root, '.card')).toHaveLength(2);
});

test('hiding drinks applies at once and is remembered', async () => {
  const root = await open('?m=izvor');
  expect(all(root, 'h2')).toEqual(['Kuvana jela', 'Roštilj', 'Piće', 'Više nije na jelovniku']);

  get(root, 'input[type=checkbox]', HTMLInputElement).click();
  expect(all(root, 'h2')).toEqual(['Kuvana jela', 'Roštilj', 'Više nije na jelovniku']);

  const again = await open('?m=izvor');
  expect(all(again, 'h2')).toEqual(['Kuvana jela', 'Roštilj', 'Više nije na jelovniku']);

  get(again, 'input[type=checkbox]', HTMLInputElement).click();
  expect(all(again, 'h2')).toContain('Piće');
});

test.each([
  ['izvor', 'https://izvor.example/meni'],
  ['pivnica', 'https://pivnica.example/'],
])('%s links to the page for visitors', async (slug, address) => {
  const root = await open(`?m=${slug}`);

  expect(get(root, 'main > .muted a', HTMLAnchorElement).href).toBe(address);
});

test('a place shows its menu, history and what is gone', async () => {
  const root = await open('?m=izvor');

  expect(all(root, 'h1')).toEqual(['Izvor']);
  expect(all(root, 'main > .muted')).toEqual([
    'Ulica 1 · jelovnik na sajtu restorana · provereno 1. januara 2024.',
  ]);
  expect(all(root, '.dish .about')).toEqual([
    'ista cena od januara 2020.',
    '+20% od januara 2020.',
    '+100% od januara 2020.',
    '+70% od januara 2020.',
    'ista cena od januara 2020., skinuto do januara 2024.',
  ]);
  expect(all(root, '.dish ol')[2]).toBe(
    '1. januara 2020. 100 din. 30 mlizmeđu 1. januara 2020. i 1. januara 2024. 170 din. 30 ml',
  );
  expect(all(root, 'tbody tr')).toEqual(['1. januara 2020.0%4', '1. januara 2024.+20%3']);
});

test('a dish that came later may have had its price before that copy', async () => {
  const items = [{ ...izvor.items[1], history: [{ date: end, price: 500 }] }];

  const root = await open('?m=izvor', (path) =>
    Promise.resolve(path === 'places.json' ? files[path] : { ...izvor, items }),
  );

  expect(all(root, '.dish .about')).toEqual(['ista cena bar od januara 2024.']);
});

test('a dish from a photo says so, and claims nothing about the time after it', async () => {
  const items = [
    { ...izvor.items[1], photo: end, history: [{ date: end, price: 500 }] },
    { ...izvor.items[2], photo: end },
  ];

  const root = await open('?m=izvor', (path) =>
    Promise.resolve(path === 'places.json' ? files[path] : { ...izvor, items }),
  );

  expect(all(root, '.dish .about')).toEqual([
    'cena iz januara 2024., sa fotografije jelovnika',
    '+100% od januara 2020. do januara 2024., sa fotografije jelovnika',
  ]);
});

test('a menu can be sorted by the biggest rise', async () => {
  const root = await open('?m=izvor');
  const order = get(root, 'select', HTMLSelectElement);

  order.value = 'change';
  order.dispatchEvent(new Event('change'));

  expect(all(root, 'h2')[0]).toBe('Najviše poskupelo +45% od januara 2020.');
  expect(all(root, '.name').slice(0, 3)).toEqual(['Ćevapi <b>10</b> ', 'Loza 30 ml', 'Sok 200 ml']);
  expect(all(root, 'nav')).toEqual([]);
});

test('drinks have their own figure, gone when they are hidden', async () => {
  const root = await open();
  expect(all(root, '.card .muted')).toEqual(['Ulica 1', 'Pića +70%', 'Ulica 1']);

  get(root, 'input[type=checkbox]', HTMLInputElement).click();

  expect(all(root, '.card .muted')).toEqual(['Ulica 1', 'Ulica 1']);
  expect(all(root, '.card .change')[0]).toContain('Hrana +20%');
});

test('a menu without drinks has no figure for them', async () => {
  const items = izvor.items.filter((item) => item.kind === 'food');
  const menus = { ...files, 'menus/izvor.json': { ...izvor, items } };

  const root = await open('?m=izvor', (path) =>
    Promise.resolve(new Map(Object.entries(menus)).get(path)),
  );

  expect(all(root, '.change')).toHaveLength(1);
  expect(root.textContent).not.toContain('Pića +');
});

test('the sections are linked at the top, food first', async () => {
  const root = await open('?m=izvor');

  const links = [...root.querySelectorAll('nav a')];
  expect(links.map((link) => link.textContent)).toEqual(['Kuvana jela', 'Roštilj', 'Piće']);
  expect(links.map((link) => root.querySelector(`${link.getAttribute('href')}`))).toEqual([
    ...root.querySelectorAll('h2[id]'),
  ]);
});

test('the chart goes on to the last check, but only changes are listed', async () => {
  const [first, second] = izvor.copies;
  const menu = { ...izvor, copies: [first, { ...second, last_seen: '2024-07-01' }] };

  const root = await open('?m=izvor', (path) =>
    Promise.resolve(path === 'places.json' ? files[path] : menu),
  );

  expect(all(root, 'svg .point text')).toEqual([
    '0%, 1. januara 2020.',
    '+20%, 1. januara 2024.',
    '+20%, 1. jula 2024.',
  ]);
  expect(all(root, 'tbody tr')).toHaveLength(2);
  expect(root.textContent).toContain('provereno 1. jula 2024.');
});

test('a menu from another site says which one and how old it is', async () => {
  const places = [{ ...place('izvor', 'Izvor'), source: 'meni.example' }];
  const openWith = (menu: unknown): Promise<HTMLElement> =>
    open('?m=izvor', (path) => Promise.resolve(path === 'places.json' ? places : menu));
  const [first, second] = izvor.copies;

  const known = await openWith({
    ...izvor,
    copies: [first, { ...second, edited: '2023-12-20' }],
  });
  const unknown = await openWith(izvor);

  expect(all(known, 'main > .muted')).toEqual([
    'Ulica 1 · jelovnik na sajtu meni.example od 20. decembra 2023. · provereno 1. januara 2024.',
  ]);
  expect(all(unknown, 'main > .muted')).toEqual([
    'Ulica 1 · jelovnik na sajtu meni.example · provereno 1. januara 2024.',
  ]);
});

test('a place without tables says that its prices are for pickup', async () => {
  const places = [{ ...place('izvor', 'Izvor'), pickup_discount: 20 }];

  const root = await open('?m=izvor', (path) =>
    Promise.resolve(path === 'places.json' ? places : izvor),
  );

  expect(all(root, 'main > .muted')[1]).toBe(
    'Mesto nema stolove, pa su ovo cene za lično preuzimanje: 20% niže nego na jelovniku.',
  );
});

test('a place with one copy of its menu has no chart', async () => {
  const root = await open('?m=pivnica');

  expect(all(root, 'svg')).toEqual([]);
  expect(all(root, '.change')).toEqual(['Cene se prate od 1. januara 2024.']);
});

test('a yearly rate is not worked out from a few weeks', async () => {
  const menu = { ...izvor, copies: [{ ...izvor.copies[0], last_seen: '2020-03-01' }] };
  const items = [{ ...izvor.items[0], history: [{ date: start, price: 100 }] }];

  const root = await open(
    '?m=izvor',
    (path) => Promise.resolve(path === 'places.json' ? files[path] : { ...menu, items }),
    '2020-03-01',
  );

  expect(all(root, '.change')).toEqual(['Cene se prate od 1. januara 2020.']);
});

test('an unknown place leads back to the list', async () => {
  const root = await open('?m=nema');

  expect(root.textContent).toBe('Nema tog mesta← Sva mesta');
});

test('a failed download is told to the visitor and reported', async () => {
  await expect(open('', () => Promise.reject(new Error('offline')))).rejects.toThrow('offline');

  expect(document.body.textContent).toBe('Podaci trenutno ne mogu da se učitaju.');
});

test('drinks can be hidden when the browser blocks storage', async () => {
  const root = document.createElement('main');
  document.body.replaceChildren(root);
  await renderPage(root, {
    url: new URL('https://skupo.example/?m=pivnica'),
    read,
    storage: null,
    today: end,
  });
  expect(all(root, '.dish')).toHaveLength(120);

  get(root, 'input[type=checkbox]', HTMLInputElement).click();

  expect(all(root, '.dish')).toHaveLength(0);
});

test('a menu older than six months has a warning, louder after a year', async () => {
  const fresh = await open('?m=izvor', read, '2024-07-01');
  expect(all(fresh, '.aging, .outdated')).toEqual([]);

  const aging = await open('?m=izvor', read, '2024-07-02');
  expect(all(aging, '.aging')).toEqual([
    'Jelovnik nije menjan od 1. januara 2024. Cene su možda veće.',
  ]);
  expect(all(aging, '.outdated')).toEqual([]);

  const outdated = await open('?m=izvor', read, '2025-01-02');
  expect(all(outdated, '.aging')).toEqual([]);
  expect(all(outdated, '.outdated')).toEqual([
    'Zastareo jelovnik: nije menjan od 1. januara 2024. Cene su verovatno veće.',
  ]);
});

test('a place known only from photos says so, and claims nothing about the time after them', async () => {
  const places = [{ slug: 'izvor', name: 'Izvor', address: 'Ulica 1', photos: true }];
  const readPhotos: ReadJson = (path) =>
    Promise.resolve(path === 'places.json' ? places : { ...izvor, items: [izvor.items[2]] });

  const fresh = await open('?m=izvor', readPhotos, '2024-02-01');
  expect(all(fresh, 'main > .muted')).toEqual([
    'Ulica 1 · sa fotografije jelovnika od 1. januara 2024.',
  ]);
  expect(all(fresh, '.dish .about')).toEqual(['+100% od januara 2020. do januara 2024.']);
  expect(all(fresh, '.aging, .outdated')).toEqual([]);

  const aging = await open('?m=izvor', readPhotos, '2024-08-01');
  expect(all(aging, '.aging')).toEqual([
    'Jelovnik je sa fotografije od 1. januara 2024. Cene su možda veće.',
  ]);

  const outdated = await open('?m=izvor', readPhotos, '2025-08-01');
  expect(all(outdated, '.outdated')).toEqual([
    'Zastareo jelovnik: sa fotografije od 1. januara 2024. Cene su verovatno veće.',
  ]);

  const found = await open('', readPhotos, '2024-02-01');
  search(found, 'cevapi');
  expect(all(found, '.dish .about')).toEqual([
    'Izvor, jelovnik iz januara 2024.+100% od januara 2020. do januara 2024.',
  ]);
});

test('a place known only from a receipt says so, and that this is not the whole menu', async () => {
  const places = [
    { slug: 'izvor', name: 'Izvor', address: 'Ulica 1', photos: true, receipt: true },
  ];
  const readReceipt: ReadJson = (path) => Promise.resolve(path === 'places.json' ? places : izvor);

  const fresh = await open('?m=izvor', readReceipt);
  expect(all(fresh, 'main > .muted')).toEqual([
    'Ulica 1 · sa računa od 1. januara 2024.',
    'Ovo nije ceo jelovnik, već samo jela sa računa.',
  ]);

  const aging = await open('?m=izvor', readReceipt, '2024-08-01');
  expect(all(aging, '.aging')).toEqual([
    'Jelovnik je sa računa od 1. januara 2024. Cene su možda veće.',
  ]);
});

test('a menu that was photographed only in part says so', async () => {
  const places = [
    { slug: 'izvor', name: 'Izvor', address: 'Ulica 1', photos: true, partial: true },
  ];

  const root = await open('?m=izvor', (path) =>
    Promise.resolve(path === 'places.json' ? places : izvor),
  );

  expect(all(root, 'main > .muted')).toEqual([
    'Ulica 1 · sa fotografije jelovnika od 1. januara 2024.',
    'Ovo je samo deo jelovnika.',
  ]);
});

test('a newer photo with the same prices proves them again', async () => {
  const places = [{ slug: 'izvor', name: 'Izvor', address: 'Ulica 1', photos: true }];
  const openWith = (copy: object): Promise<HTMLElement> => {
    const menu = {
      copies: [{ date: end, origin: 'photo', ...copy }],
      items: [{ ...izvor.items[1], history: [{ date: end, price: 500 }] }],
    };
    return open(
      '?m=izvor',
      (path) => Promise.resolve(path === 'places.json' ? places : menu),
      '2025-02-01',
    );
  };

  const once = await openWith({});
  expect(all(once, '.change')).toEqual(['Prve cene su od 1. januara 2024.']);
  expect(all(once, '.outdated')).toHaveLength(1);

  const root = await openWith({ last_seen: '2025-01-01' });

  expect(all(root, 'main > .muted')).toEqual([
    'Ulica 1 · sa fotografije jelovnika od 1. januara 2025.',
  ]);
  expect(all(root, '.aging, .outdated')).toEqual([]);
  expect(all(root, '.dish .about')).toEqual(['ista cena od januara 2024. do januara 2025.']);
});

test('the list and the search say which menus are old', async () => {
  const aging = await open('', read, '2024-08-01');
  expect(all(aging, '.card .aging')).toHaveLength(2);
  search(aging, 'cevapi');
  expect(all(aging, '.dish .about')).toEqual([
    'Izvor, jelovnik iz januara 2024.+100% od januara 2020. do januara 2024.',
  ]);

  const outdated = await open('', read, '2025-08-01');
  expect(all(outdated, '.card .outdated')).toHaveLength(2);
  search(outdated, 'cevapi');
  expect(all(outdated, '.dish .about')).toEqual([
    'Izvor, jelovnik iz januara 2024.+100% od januara 2020. do januara 2024.',
  ]);
});

test('an old menu claims nothing about the time after it', async () => {
  const [first, second] = izvor.copies;
  const menu = { ...izvor, copies: [first, { ...second, last_seen: '2024-08-01' }] };
  const root = await open(
    '?m=izvor',
    (path) => Promise.resolve(path === 'places.json' ? files[path] : menu),
    '2024-08-01',
  );

  expect(all(root, '.change')[0]).toBe(
    'Hrana +20% od januara 2020. do januara 2024., prosečno +5% godišnje',
  );
  expect(all(root, 'svg .point text')).toEqual(['0%, 1. januara 2020.', '+20%, 1. januara 2024.']);
  expect(all(root, '.dish .about')).toEqual([
    'ista cena od januara 2020. do januara 2024.',
    '+20% od januara 2020. do januara 2024.',
    '+100% od januara 2020. do januara 2024.',
    '+70% od januara 2020. do januara 2024.',
    'ista cena od januara 2020., skinuto do januara 2024.',
  ]);

  const single = await open('?m=pivnica', read, '2024-08-01');
  expect(all(single, '.change')).toEqual(['Cene se prate od 1. januara 2024.']);
  expect(all(single, '.dish .about')[0]).toBe('cena iz januara 2024.');
});

test('the headline of an old menu ends where its comparison does', async () => {
  const dish = (id: string, on: string, gone?: string) => ({
    id,
    name: id,
    kind: 'food',
    ...(gone !== undefined && { gone }),
    history: [
      { date: on, price: 100 },
      ...(on === start ? [{ date: '2020-02-01', price: 110 }] : []),
    ],
  });
  const menu = {
    copies: [start, '2020-02-01', end].map((date) => ({ date, origin: 'archive' })),
    items: [dish('a', start, end), dish('b', start, end), dish('c', end)],
  };
  const openWith = (value: unknown): Promise<HTMLElement> =>
    open(
      '?m=izvor',
      (path) => Promise.resolve(path === 'places.json' ? files[path] : value),
      '2024-08-01',
    );

  // Too short for a yearly rate, but the rise is known.
  expect(all(await openWith(menu), '.change')).toEqual([
    'Hrana +10% od januara 2020. do februara 2020.',
  ]);
});

test('a section of an old menu says until when its rise is known', async () => {
  const root = await open('?m=izvor', read, '2024-08-01');
  const order = get(root, 'select', HTMLSelectElement);

  order.value = 'change';
  order.dispatchEvent(new Event('change'));

  expect(all(root, 'h2')[0]).toBe('Najviše poskupelo +45% od januara 2020. do januara 2024.');
});
