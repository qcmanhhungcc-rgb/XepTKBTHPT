export const APP_VERSION = '1.0.0-alpha.5-final.2';
export const API = (import.meta.env.DEV ? 'http://127.0.0.1:8000/api' : '/api');
export function errorDetail(detail: unknown): string {
 if(typeof detail==='string') return detail;
 if(Array.isArray(detail)) return detail.map(x=>{if(x&&typeof x==='object'){const r=x as {loc?:unknown[],msg?:string};return `${(r.loc||[]).filter(v=>v!=='body').join('.')}: ${r.msg||'Dữ liệu không hợp lệ'}`;}return String(x)}).join('; ');
 if(detail&&typeof detail==='object') return JSON.stringify(detail);
 return '';
}
export async function request(path:string,options?:RequestInit){
 let r:Response;
 try{r=await fetch(API+path,{cache:'no-store',...options})}catch(e){if(e instanceof Error&&e.name==='AbortError')throw Error('Yêu cầu đã bị hủy.');throw Error('Không kết nối được Backend . Hãy kiểm tra phần mềm đã khởi động.');}
 const raw=await r.text();let d:any;
 try{d=JSON.parse(raw)}catch{throw Error(`Backend trả về phản hồi không hợp lệ (HTTP ${r.status}). Hãy kiểm tra Terminal.`)}
 if(!r.ok){const fallback:Record<number,string>={400:'Dữ liệu không hợp lệ',404:'Không tìm thấy dữ liệu hoặc chức năng',409:'Dữ liệu bị trùng hoặc đang được liên kết',422:'Dữ liệu nhập chưa hợp lệ',500:'Backend gặp lỗi. Hãy kiểm tra Terminal'};throw Error(errorDetail(d?.detail)||fallback[r.status]||`Yêu cầu không thành công (HTTP ${r.status})`)}
 return d;
}
