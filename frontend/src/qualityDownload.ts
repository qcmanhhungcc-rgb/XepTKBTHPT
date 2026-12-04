import {API,errorDetail} from './apiErrors963';
export async function qualityDownload(path:string, ids?:string[]){
 const r=await fetch(API+path+'?download=true',{cache:'no-store',...(ids?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(ids)}:{})});
 if(!r.ok){let message='Không xuất được báo cáo (HTTP '+r.status+')';try{message=errorDetail((await r.json()).detail)||message}catch{}throw Error(message)}
 const url=URL.createObjectURL(await r.blob());const a=document.createElement('a');a.href=url;a.download='Bao_cao_chat_luong_TKB.xlsx';document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
