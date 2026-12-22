import {directory,inspect,removalError} from './shared.mjs';
const inside=x=>['JOINED',2].includes(x);
const admin=x=>['ADMIN',1].includes(x);
const deputy=x=>['CO_ADMIN',2].includes(x);
const ordinary=x=>['MEMBER',10].includes(x);
const wait=ms=>new Promise(r=>setTimeout(r,ms));
const check=(ok,msg)=>{if(!ok)throw new Problem(msg)};
class Problem extends Error{}
export function explain(e){
 if(e?.message==='MEMBERSHIP_NOT_AUTHORIZED')return '未確認已加入該聊天室或社群，未載入名單。';
 if(e?.message==='PAGE_ERROR'||e?.message==='FORMAT')return '分頁或資料異常，名單未完成。';
 if(e instanceof Problem)return e.message;
 return removalError(e).replace('移除操作回報','LINE 回應').replace('移除參數','請求參數');
}
export const community=g=>g.parent||g.id;
function permitted(g,role,a){
 return Boolean((admin(role)||deputy(role))&&a?.squareMid===community(g)&&
  (deputy(a.removeSquareMember)||admin(role)&&admin(a.removeSquareMember)));
}
export const showFullPmid=role=>admin(role)||deputy(role);
export async function membership(api,g){
 const {me,role,authority}=await inspect(api,g,false);
 return {me,fullPmid:showFullPmid(role),canRemove:permitted(g,role,authority)};
}
export const scope=g=>g.parent?'子群':g.mainChatId?'主聊天室':'整個社群';
export async function groups(api,report){
 report('正在讀取已加入的社群與聊天室…');
 return directory(api,report);
}
export async function roster(api,group,report,stop=()=>false){
 check(group,'請選擇聊天室。');
 const data=await inspect(api,group,true,(n,total)=>report(
  scope(group)+' · 已讀取 '+n+(total?' / '+total:'')+' 人，正在分頁…'),undefined,stop);
 const {role,authority:a,me,rows,expected:total,status,pageCount}=data;
 const canRemove=permitted(group,role,a);
 return {g:{...group,me,canRemove,fullPmid:showFullPmid(role)},rows,total,status,pageCount};
}
export async function run(api,list,ids,attempted,stop,report,sleep=wait){
 check(Array.isArray(ids)&&ids.length&&new Set(ids).size===ids.length&&ids.every(id=>list.rows.get(id)?.allowed&&!attempted.has(id)),'選取名單無效或已處理，請重新載入。');
 const {g}=list;
 check(g.canRemove,'沒有移除權限。');
 // The cached room is the selection source. Authorization and the individual
 // community membership are checked live below, without paging through the room.
 if(g.parent)check(!list.total||list.rows.size===list.total,'原始名單人數不符，請更新名單。');
 for(const id of ids){
  if(stop())return '已停止';
  const row=list.rows.get(id);
  const send=(state,note='')=>report({id,state,note});
  send('核對中');
  let sent=false,stage='核對管理權限與聊天室';
  try{
   const current=await membership(api,g);
   check(current.canRemove&&current.me===g.me,'管理權限或社群已變更。');
   const read=async()=>{
    const {squareMember:m}=await api.getSquareMember({squareMemberMid:id});
    check(m?.squareMid===community(g)&&m.squareMemberMid===id,'成員識別碼不符。');
    return m;
   };
   stage='核對社群成員';
   const t=await read();
   if(!inside(t.membershipState)||!ordinary(t.role)||t.displayName!==row.name||id===g.me){
    send('略過','已離群、改名或身分變更');continue;
   }
   check((Number.isSafeInteger(t.revision)||typeof t.revision==='bigint')&&t.revision>=0,'成員版本無效。');
   if(stop()){send('未送出');return '已停止'}
   attempted.add(id);sent=true;send('送出中');
   let failure;
   try{await api.updateSquareMember({request:{updatedAttrs:[5],updatedPreferenceAttrs:[],squareMember:{...t,membershipState:'KICK_OUT'}}});}
   catch(e){failure=explain(e)}
   stage='回查退出狀態';
   let state;
   for(const delay of [800,2000]){
    await sleep(delay);
    state=(await read()).membershipState;
    if(['KICK_OUT','BANNED',5,6].includes(state))break;
   }
   if(['KICK_OUT','BANNED',5,6].includes(state))send('已退出','已回查確認');
   else {send(inside(state)?'仍在群內':'待確認',failure||'未確認強制退出');return '已暫停，請核對結果'}
   if(failure)return '已暫停，'+failure;
  }catch(e){
   const detail=stage+'時，'+explain(e);
   send(sent?'待確認':'未送出',detail);
   return '已暫停，'+detail;
  }
 }
 return '處理完成';
}
