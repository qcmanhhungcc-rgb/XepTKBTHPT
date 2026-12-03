import {useLayoutEffect,useRef} from 'react';
import {createDraftGuard} from './draftGuard.mjs';
const guard=createDraftGuard(()=>window.confirm('Có thay đổi chưa lưu. Bạn có muốn bỏ thay đổi và tiếp tục?'));
export function allowNavigation(){return guard.allow()}
export function useDraftGuard(dirty:boolean,busy=false){
 const key=useRef(Symbol('draft'));
 useLayoutEffect(()=>{const id=key.current;guard.set(id,dirty,busy);return()=>guard.remove(id)},[dirty,busy]);
}
export function installDraftUnload(){
 const handler=(e:BeforeUnloadEvent)=>{if(guard.pending()){e.preventDefault();e.returnValue=''}};
 window.addEventListener('beforeunload',handler);
 return()=>window.removeEventListener('beforeunload',handler);
}
