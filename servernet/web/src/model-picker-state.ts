// SPDX-License-Identifier: AGPL-3.0-only
import type {Model} from './catalog';

function normalize(value: string) {
  return value.normalize('NFKD').replace(/\p{M}/gu, '').toLowerCase()
    .replace(/ı/g, 'i')
    .replace(/[يى]/g, 'ی').replace(/ك/g, 'ک')
    .replace(/[٠-٩]/g, digit => String(digit.charCodeAt(0) - 0x660))
    .replace(/[۰-۹]/g, digit => String(digit.charCodeAt(0) - 0x6f0))
    .replace(/[\p{P}\p{S}\s]+/gu, ' ').trim();
}

/** Search only the public catalogue fields already supplied to the browser. */
export function pickerMatches(models: readonly Model[], query: string): Model[] {
  const terms = normalize(query).split(' ').filter(Boolean);
  if (!terms.length) return [...models];
  return models.filter(model => {
    const text = normalize([model.id, model.label, model.name, model.provider, model.owned_by]
      .filter((value): value is string => typeof value === 'string').join(' '));
    return terms.every(term => text.includes(term));
  });
}

/** Cursor movement is intentionally independent of model selection. */
export function movePickerCursor(models: readonly Model[], active: string | null,
  movement: 'next' | 'previous' | 'first' | 'last'): string | null {
  if (!models.length) return null;
  const index = models.findIndex(model => model.id === active);
  if (movement === 'first') return models[0].id;
  if (movement === 'last') return models[models.length - 1].id;
  if (movement === 'next') return models[(index + 1) % models.length].id;
  return models[index <= 0 ? models.length - 1 : index - 1].id;
}
