import type { ReadJson } from './data.ts';

/** Downloads one of the site's own files. */
export const readJson: ReadJson = async (path) => {
  const reply = await fetch(new URL(path, document.baseURI));
  if (!reply.ok) {
    throw new Error(`${path}: ${reply.status}`);
  }
  return reply.json();
};
