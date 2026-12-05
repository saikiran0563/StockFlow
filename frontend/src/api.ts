let token = '';
export function setToken(value:string){token=value;}
export class ApiError extends Error {status:number;constructor(status:number,message:string){super(message);this.status=status;}}
export async function api<T>(path:string, options:RequestInit={}):Promise<T>{
 const headers=new Headers(options.headers); if(token)headers.set('Authorization',`Bearer ${token}`);if(options.body && !(options.body instanceof URLSearchParams))headers.set('Content-Type','application/json');
 const res=await fetch('/api'+path,{...options,headers});
 if(!res.ok){const body=await res.json().catch(()=>({}));throw new ApiError(res.status,typeof body.detail==='string'?body.detail:Array.isArray(body.detail)?body.detail.map((x:{msg:string})=>x.msg).join('; '):`Request failed (${res.status})`);}
 return res.json() as Promise<T>;
}
export function post<T>(path:string,data:unknown){return api<T>(path,{method:'POST',body:JSON.stringify(data)});}
export async function downloadInventory(){const r=await fetch('/api/reports/inventory.csv',{headers:{Authorization:`Bearer ${token}`}});if(!r.ok)throw new Error('Export failed');const url=URL.createObjectURL(await r.blob());const a=document.createElement('a');a.href=url;a.download='stockflow-inventory.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
