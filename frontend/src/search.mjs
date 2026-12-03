export const norm = value => String(value ?? '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/đ/g, 'd').trim();
export function matchesSearch(query, ...fields) {
  const haystack = norm(fields.filter(v => v != null).join(' '));
  return norm(query).split(/\s+/).every(token => haystack.includes(token));
}
