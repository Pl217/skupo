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

const PricePoint = z.strictObject({
  date: z.iso.date(),
  price: z.int().positive(),
  size: Size.optional(),
});
export type PricePoint = z.infer<typeof PricePoint>;

const History = z.tuple([PricePoint], PricePoint);
export type History = z.infer<typeof History>;

const Item = z.strictObject({
  id: z.string(),
  name: z.string().transform(latin),
  kind: z.enum(['food', 'drink']),
  section: z.string().transform(latin).optional(),
  gone: z.iso.date().optional(),
  history: History,
});
export type Item = z.infer<typeof Item>;

const Copy = z.strictObject({ date: z.iso.date(), origin: z.enum(['site', 'archive']) });
export type Copy = z.infer<typeof Copy>;

const Menu = z.strictObject({ copies: z.tuple([Copy], Copy), items: z.array(Item) });
export type Menu = z.infer<typeof Menu>;

const Place = z.strictObject({
  slug: z.string().regex(/^[a-z0-9-]+$/u),
  name: z.string(),
  address: z.string(),
  url: z.url({ protocol: /^https$/u }),
  reader: z.string(),
  drinks_start_at: z.array(z.string()).optional(),
  food_starts_at: z.array(z.string()).optional(),
  ends_at: z.string().optional(),
  plain_titles: z.literal(true).optional(),
  sections: z.record(z.string(), z.string()).optional(),
  renamed: z.record(z.string(), z.string()).optional(),
});
export type Place = z.infer<typeof Place>;

/** Reads a JSON file of the site, given its path from the site's root. */
export type ReadJson = (path: string) => Promise<unknown>;

export const loadPlaces = async (read: ReadJson): Promise<Place[]> =>
  z.array(Place).parse(await read('places.json'));

export const loadMenu = async (read: ReadJson, slug: string): Promise<Menu> =>
  Menu.parse(await read(`menus/${slug}.json`));
