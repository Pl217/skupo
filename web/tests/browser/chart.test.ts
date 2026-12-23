import { expect, test } from 'vitest';
import { trendChart } from '../../src/chart.ts';

const texts = (chart: Element, selector: string): string[] =>
  [...chart.querySelectorAll(selector)].map((element) => `${element.textContent}`);

test('labels the lines, the years and every point', () => {
  const chart = trendChart([
    { date: '2018-06-19', change: 0, dishes: 5 },
    { date: '2022-05-20', change: 0.4, dishes: 4 },
    { date: '2026-12-23', change: 0.81, dishes: 3 },
  ]);

  expect(texts(chart, '.tick')).toEqual([
    ...['0%', '+25%', '+50%', '+75%', '+100%'],
    ...['2019.', '2021.', '2023.', '2025.'],
  ]);
  expect(texts(chart, '.point')).toEqual([
    '0%, 19. juna 2018.',
    '+40%, 20. maja 2022.',
    '+81%, 23. decembra 2026.',
  ]);
});

test('makes room for cheaper and for extreme changes', () => {
  const chart = trendChart([
    { date: '2024-02-01', change: 0, dishes: 5 },
    { date: '2024-06-01', change: -0.5, dishes: 5 },
    { date: '2025-02-01', change: 11.5, dishes: 5 },
  ]);

  expect(texts(chart, '.tick')).toEqual(['−1.200%', '0%', '+1.200%', '2025.']);
  const heights = [...chart.querySelectorAll('.dot')].map((dot) => Number(dot.getAttribute('cy')));
  expect(heights.every((height) => height > 0 && height < 200)).toBe(true);
});
