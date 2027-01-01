/** Settings kept in this browser. Private windows can refuse storage, so nothing here throws. */
export function readSetting(key: string): string | null {
  try {
    return localStorage.getItem(`ghost-${key}`);
  } catch {
    return null;
  }
}

export function writeSetting(key: string, value: string | null) {
  try {
    if (value === null) localStorage.removeItem(`ghost-${key}`);
    else localStorage.setItem(`ghost-${key}`, value);
  } catch {
    // The setting then lasts until the page is closed.
  }
}
