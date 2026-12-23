import { svg } from './dom.ts';
import { type TrendPoint, yearOf } from './prices.ts';
import { dateText, percentText } from './text.ts';

const WIDTH = 360;
const HEIGHT = 200;
const LEFT = 44;
const RIGHT = 16;
const TOP = 26;
const BOTTOM = 24;
const STEPS = [0.05, 0.1, 0.2, 0.25, 0.5, 1, 2];
const MOST_LINES = 4;
const MOST_YEARS = 6;

/** Round values for the horizontal lines, from the lowest change to the highest. */
const levels = (low: number, high: number): number[] => {
  const step = STEPS.find((size) => (high - low) / size <= MOST_LINES) ?? high - low;
  const first = Math.floor(low / step);
  const count = Math.ceil(high / step) - first;
  return [...Array(count + 1).keys()].map((index) => (first + index) * step);
};

/** A line chart of the typical change at each copy of the menu; needs two copies or more. */
export const trendChart = (points: readonly TrendPoint[]): SVGSVGElement => {
  const changes = points.map((point) => point.change);
  const lines = levels(Math.min(0, ...changes), Math.max(0.05, ...changes));
  const bottom = Math.min(...lines);
  const top = Math.max(...lines);
  const times = points.map((point) => yearOf(point.date));
  const start = Math.min(...times);
  const end = Math.max(...times);
  const x = (time: number): number =>
    LEFT + ((time - start) / (end - start)) * (WIDTH - LEFT - RIGHT);
  const y = (value: number): number =>
    HEIGHT - BOTTOM - ((value - bottom) / (top - bottom)) * (HEIGHT - TOP - BOTTOM);

  const grid = lines.flatMap((value) => [
    svg('line', {
      class: 'grid',
      x1: `${LEFT}`,
      x2: `${WIDTH - RIGHT}`,
      y1: `${y(value)}`,
      y2: `${y(value)}`,
    }),
    svg(
      'text',
      { class: 'tick', x: `${LEFT - 6}`, y: `${y(value) + 4}`, 'text-anchor': 'end' },
      percentText(value),
    ),
  ]);

  const firstYear = Math.ceil(start);
  const years = [...Array(Math.floor(end) - firstYear + 1).keys()].map((at) => firstYear + at);
  const every = Math.ceil(years.length / MOST_YEARS);
  const axis = years
    .filter((_, at) => at % every === 0)
    .map((year) =>
      svg(
        'text',
        { class: 'tick', x: `${x(year)}`, y: `${HEIGHT - 6}`, 'text-anchor': 'middle' },
        `${year}.`,
      ),
    );

  const marks = points.map((point) => {
    const at = { x: x(yearOf(point.date)), y: y(point.change) };
    const label = `${percentText(point.change)}, ${dateText(point.date)}`;
    return svg(
      'g',
      { class: 'point', tabindex: '0', role: 'img', 'aria-label': label },
      svg('circle', { class: 'target', cx: `${at.x}`, cy: `${at.y}`, r: '14' }),
      svg('circle', { class: 'dot', cx: `${at.x}`, cy: `${at.y}`, r: '4.5' }),
      svg(
        'text',
        {
          x: `${at.x}`,
          y: `${at.y - 12}`,
          'text-anchor': at.x < WIDTH / 2 ? 'start' : 'end',
        },
        label,
      ),
    );
  });

  return svg(
    'svg',
    { class: 'trend', viewBox: `0 0 ${WIDTH} ${HEIGHT}`, role: 'group' },
    svg('title', {}, 'Tipična promena cene hrane od prvog sačuvanog jelovnika'),
    ...grid,
    ...axis,
    svg('polyline', {
      class: 'line',
      points: points.map((p) => `${x(yearOf(p.date))},${y(p.change)}`).join(' '),
    }),
    ...marks,
  );
};
