export function createDraftGuard(confirmDiscard) {
  const entries = new Map();
  return {
    set(key, dirty, busy) { if (dirty || busy) entries.set(key, {dirty,busy}); else entries.delete(key); },
    remove(key) { entries.delete(key); },
    pending() { return entries.size > 0; },
    allow() {
      if ([...entries.values()].some(e=>e.busy)) return false;
      return !entries.size || confirmDiscard();
    }
  };
}
