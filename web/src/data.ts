import { z } from 'zod';
import { latin } from './script.ts';

// Zod's faster mode compiles code at run time, which the page's security policy forbids.
z.config({ jitless: true });

// Outside data: the files the scraper writes into data/.

const Size = z
  .string()
  .regex(/^\d+(\.\d+)? (g|ml)$/u)
  .transform((text) => ({
    amount: Number.parseFloat(text),
    unit: text.endsWith('ml') ? ('ml' as const) : ('g' as const),
  }));
export type Size = z.infer<typeof Size>;

const SavedPoint = z.strictObject({
  date: z.iso.date(),
  price: z.int().positive(),
  size: Size.optional(),
});

/**
 * When something on a menu changed. With `after`, all that is known is that it was after that day,
 * the last time the menu was still the old one, and at the latest on `date`.
 */
type When = { date: string; after?: string };
export type PricePoint = z.infer<typeof SavedPoint> & When;
export type History = readonly [PricePoint, ...PricePoint[]];

const SavedItem = z.strictObject({
  id: z.string(),
  name: z.string().transform(latin),
  kind: z.enum(['food', 'drink']),
  section: z.string().transform(latin).optional(),
  gone: z.iso.date().optional(),
  photo: z.iso.date().optional(),
  history: z.tuple([SavedPoint], SavedPoint),
});
export type Item = Omit<z.infer<typeof SavedItem>, 'history'> & { history: History };

const SavedCopy = z.strictObject({
  date: z.iso.date(),
  origin: z.enum(['site', 'archive', 'photo']),
  edited: z.iso.date().optional(),
  last_seen: z.iso.date().optional(),
});
type SavedCopy = z.infer<typeof SavedCopy>;

/** When a version of the menu came into use. */
export type Copy = When;

/** The saved files date a change by the copy that showed it; this finds when it happened. */
const changeDates = (copies: readonly SavedCopy[]): ((copyDate: string) => When) => {
  const dates = new Map<string, When>();
  let before: string | undefined;
  for (const { date, edited, last_seen: lastSeen } of copies) {
    dates.set(date, {
      date: edited ?? date,
      ...(edited === undefined && before !== undefined && before < date && { after: before }),
    });
    before = lastSeen ?? date;
  }
  return (copyDate) => {
    const when = dates.get(copyDate);
    if (when === undefined) {
      throw new RangeError(`no copy of the menu on ${copyDate}`);
    }
    return when;
  };
};

const Menu = z
  .strictObject({ copies: z.tuple([SavedCopy], SavedCopy), items: z.array(SavedItem) })
  .transform(({ copies: [first, ...rest], items }) => {
    const when = changeDates([first, ...rest]);
    const dated = (point: z.infer<typeof SavedPoint>): PricePoint => ({
      ...point,
      ...when(point.date),
    });
    const last = rest.at(-1) ?? first;
    const copies: readonly [Copy, ...Copy[]] = [
      when(first.date),
      ...rest.map(({ date }) => when(date)),
    ];
    return {
      /** The day the restaurant's menu was last looked at. */
      checked: last.last_seen ?? last.date,
      /** The day the menu itself was last changed, where it says so. */
      edited: last.edited,
      /** The day of the last known change. The menu may be older when it has only one copy. */
      changed: when(last.date).date,
      copies,
      items: items.map(
        ({ history: [start, ...later], gone, ...item }): Item => ({
          ...item,
          ...(gone !== undefined && { gone: when(gone).date }),
          history: [dated(start), ...later.map(dated)],
        }),
      ),
    };
  });
export type Menu = z.infer<typeof Menu>;

const About = {
  slug: z.string().regex(/^[a-z0-9-]+$/u),
  name: z.string(),
  address: z.string(),
};

/**
 * A place whose menu today is known only from photos: there is nothing to link to or to check.
 * With `receipt`, they show receipts, so only what somebody ordered, and with `partial` only some
 * pages of the menu.
 */
const PhotoPlace = z.strictObject({
  ...About,
  photos: z.literal(true),
  receipt: z.literal(true).optional(),
  partial: z.literal(true).optional(),
});

const ReadPlace = z.strictObject({
  ...About,
  url: z.url({ protocol: /^https$/u }),
  refuses_github: z.literal(true).optional(),
  owner_agreed: z.literal(true).optional(),
  source: z.string().optional(),
  shown_at: z.url({ protocol: /^https$/u }).optional(),
  links: z.array(z.string()).optional(),
  links_host: z.string().optional(),
  script_part: z.tuple([z.string(), z.string()]).optional(),
  more_pages: z.array(z.url({ protocol: /^https$/u })).optional(),
  page_titles: z.array(z.string()).optional(),
  reader: z.string(),
  drinks_start_at: z.array(z.string()).optional(),
  food_starts_at: z.array(z.string()).optional(),
  ends_at: z.string().optional(),
  plain_titles: z.literal(true).optional(),
  dated: z.literal(true).optional(),
  columns: z.array(z.tuple([z.number(), z.number()])).optional(),
  sections: z.record(z.string(), z.string()).optional(),
  mistakes: z.record(z.string(), z.enum(['prices', 'portions'])).optional(),
  renamed: z.record(z.string(), z.string()).optional(),
  script: z.enum(['cyrillic', 'latin']).optional(),
  areas: z
    .array(
      z.strictObject({
        page: z.int().positive(),
        title: z.string().optional(),
        columns: z.array(z.tuple([z.number(), z.number()])).optional(),
        rows: z.array(z.tuple([z.number(), z.number()])).optional(),
        one_dish: z.boolean().optional(),
        dotted: z.boolean().optional(),
        odd_prices: z.boolean().optional(),
        large: z.boolean().optional(),
        sizes: z.boolean().optional(),
      }),
    )
    .optional(),
  names: z
    .record(
      z.string(),
      z.record(z.string(), z.union([z.string(), z.tuple([z.string()], z.string())])),
    )
    .optional(),
  lowest_price: z.int().positive().optional(),
  pickup_discount: z.int().positive().max(99).optional(),
});
const Place = z.union([ReadPlace, PhotoPlace]);
export type Place = z.infer<typeof Place>;

/** Reads a JSON file of the site, given its path from the site's root. */
export type ReadJson = (path: string) => Promise<unknown>;

export const loadPlaces = async (read: ReadJson): Promise<Place[]> =>
  z.array(Place).parse(await read('places.json'));

export const loadMenu = async (read: ReadJson, slug: string): Promise<Menu> =>
  Menu.parse(await read(`menus/${slug}.json`));
