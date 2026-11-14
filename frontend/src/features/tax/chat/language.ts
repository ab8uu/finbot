// Urdu script (the Arabic blocks) reads right to left; Roman Urdu and English do not.
const ARABIC_SCRIPT = new RegExp('[\\u0600-\\u06FF\\u0750-\\u077F\\uFB50-\\uFDFF\\uFE70-\\uFEFC]');

export function isUrduScript(text: string): boolean {
  return ARABIC_SCRIPT.test(text);
}
