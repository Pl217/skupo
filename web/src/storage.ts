/** Where the browser remembers choices; nothing when the visitor blocks that. */
export const openStorage = (page: Pick<Window, 'localStorage'>): Storage | null => {
  try {
    return page.localStorage;
  } catch {
    return null; // only reading `localStorage` already fails when cookies are blocked
  }
};
