export function createDraftGuard(confirmDiscard:()=>boolean): {set(key: symbol, dirty:boolean, busy:boolean):void; remove(key:symbol):void; pending():boolean; allow():boolean};
