import {batchPacer} from './shared.mjs'
import {randomUUID} from 'node:crypto'

const requireValid=x=>{if(!x)throw Error('INVALID_LIST')}
const pause=()=>new Promise(r=>setTimeout(r,900))
const label=s=>typeof s==='string'?s.replace(/[\p{Cc}\u202a-\u202e\u2066-\u2069]/gu,' ').trim():''
export function personal(base,pace=batchPacer(),delay=pause){
 const talk=base.talk,me=base.profile.mid
 const cache=new Map()
 async function ids(kind){
  await pace()
  const arr=kind==='groups'?(await talk.getAllChatMids({request:{withMemberChats:true,withInvitedChats:false},syncReason:'INTERNAL'})).memberChatMids:
    kind==='blocked'?await talk.getBlockedContactIds({syncReason:'INTERNAL'}):await talk.getAllContactIds({syncReason:'INTERNAL'})
  requireValid(Array.isArray(arr))
  return new Set(arr.filter(x=>typeof x==='string'&&x!==me&&x.startsWith(kind==='groups'?'c':'u')))
 }
 async function details(kind,mids){
  await pace()
  const group=kind==='groups',result=new Map()
  const rows=group?(await talk.getChats({chatMids:mids,withMembers:true,withInvitees:false})).chats:await talk.getContacts({mids})
  requireValid(Array.isArray(rows))
  for(const r of rows){
   if(!r)continue
   const mid=group?r.chatMid:r.mid
   requireValid(mids.includes(mid)&&!result.has(mid))
   const name=group?label(r.chatName):label(r.displayNameOverridden)||label(r.displayName)
   const members=r.extra?.groupExtra?.memberMids
   const count=members&&typeof members==='object'?Object.keys(members).length:null
   result.set(mid,{name,count:count||null,tag:mid.slice(-6)})
  }
  return result
 }
 return async function handle({kind,action,keys,groupKey},emit,stop){
  if(kind==='members'){
   const group=cache.get('groups')?.get(groupKey)
   requireValid(me&&group&&action==='load'&&Array.isArray(keys)&&!keys.length)
   await pace()
   const chats=(await talk.getChats({chatMids:[group.mid],withMembers:true,withInvitees:false})).chats
   const chat=chats?.[0],members=chat?.extra?.groupExtra?.memberMids
   requireValid(chats?.length===1&&chat.chatMid===group.mid&&label(chat.chatName)===group.name&&members&&Object.hasOwn(members,me))
   const mids=Object.keys(members).filter(id=>id!==me),rows=[]
   for(let i=0;i<mids.length;i+=80){
    if(stop())return
    const batch=mids.slice(i,i+80),info=await details('friends',batch)
    // Member IDs stay in this lookup. Only send the suffix to the public UI.
    for(const mid of batch){
     const name=(info.get(mid)?.name||'無法核對名稱').replace(/u[0-9a-f]{32}/gi,id=>id.slice(-6))
     rows.push({key:randomUUID(),name,tag:mid.slice(-6),enabled:false})
    }
    emit({progress:rows.length,total:mids.length})
   }
   if(!stop())emit({rows,count:mids.length+1})
   return
  }
  requireValid(me&&['groups','friends'].includes(kind))
  if(action==='load'){
   const all=await ids(kind),blocked=kind==='friends'?await ids('blocked'):new Set()
   const mids=[...all].filter(i=>!blocked.has(i)),fresh=new Map(),rows=[]
   for(let i=0;i<mids.length;i+=80){
    if(stop())return
    const batch=mids.slice(i,i+80),info=await details(kind,batch)
    for(const mid of batch){
     const item=info.get(mid),key=randomUUID()
     if(item?.name)fresh.set(key,{mid,name:item.name})
     rows.push({key,mid,tag:mid.slice(-6),...item,name:item?.name||'無法核對名稱',enabled:fresh.has(key)})
    }
    emit({progress:rows.length,total:mids.length})
   }
   if(!stop()){cache.set(kind,fresh);emit({rows})}
   return
  }
  const list=cache.get(kind)
  requireValid(list&&Array.isArray(keys)&&keys.length&&keys.length===new Set(keys).size&&keys.every(i=>list.has(i)))
  requireValid(action==='recent'||(kind==='groups'?action==='leave':['block','delete'].includes(action)))
  for(const key of keys){
   if(stop())return
   const {mid,name}=list.get(key)
   if(action==='recent'){
    await pace()
    if(stop())return
    try{
     const messages=await talk.getRecentMessagesV2({messageBoxId:mid,messagesCount:1})
     const t=Number(messages?.[0]?.createdTime)
     emit({key,recent:Number.isSafeInteger(t)&&t>1250000000000&&t<=Date.now()+60000?t:0})
    }catch{emit({key,recent:0});throw Error('READ_FAILED')}
    continue
   }
   // Only the current session's own roster can supply a target.
   const joined=await ids(kind)
   if(stop())return
   if(!joined.has(mid)||(kind==='friends'&&(await ids('blocked')).has(mid))||
      (await details(kind,[mid])).get(mid)?.name!==name){
    list.delete(key);emit({key,result:'資料有變，已略過'});continue
   }
   if(stop())return
   await delay()
   const reqSeq=await base.getReqseq()
   if(stop())return
   list.delete(key)
   let verified=false
   try{
    if(action==='leave')await talk.deleteSelfFromChat({request:{chatMid:mid,reqSeq}})
    else if(action==='block')await talk.blockContact({reqSeq,id:mid})
    else await talk.updateContactSetting({reqSeq,mid,flag:'CONTACT_SETTING_DELETE',value:'true'})
    const current=await ids(action==='block'?'blocked':kind)
    verified=action==='block'?current.has(mid):!current.has(mid)
   }catch{}
   emit({key,result:verified?({leave:'已退出',block:'已封鎖',delete:'已刪除'})[action]:'結果未確認，請至 LINE 核對'})
   if(!verified)return
  }
 }
}

export function demoBase(){
 const friends=new Map(),groups=new Map(),blocked=new Set()
 for(let i=1;i<=16;i++){
  const n=String(i).padStart(32,'0')
  friends.set('u'+n,{mid:'u'+n,displayName:'測試好友 '+i})
  groups.set('c'+n,{chatMid:'c'+n,chatName:['同學會','讀書會','健行社','旅遊團'][i%4]+' '+i,extra:{groupExtra:{memberMids:Object.fromEntries([['u-self',1],...Array.from({length:i},(_,j)=>['u'+String(j+1).padStart(32,'0'),1])])}}})
 }
 return {profile:{mid:'u-self'},getReqseq:async()=>1,
  relation:{getContactsV3:async({mids})=>({responses:mids.map(targetUserMid=>({targetUserMid,userType:'USER'}))})},
  talk:{
  sendMessage:async({to,text})=>({id:'demo',to,from:'u-self',text}),
  getAllChatMids:async()=>({memberChatMids:[...groups.keys()]}),
  getAllContactIds:async()=>[...friends.keys()],getBlockedContactIds:async()=>[...blocked],
  getContacts:async({mids})=>mids.map(i=>friends.get(i)),
  getChats:async({chatMids})=>({chats:chatMids.map(i=>groups.get(i))}),
  getRecentMessagesV2:async({messageBoxId:i})=>i.endsWith('6')?[]:[{createdTime:Date.now()-Number(i.slice(1))*35*86400000}],
  deleteSelfFromChat:async({request})=>groups.delete(request.chatMid),
  blockContact:async({id})=>blocked.add(id),
  updateContactSetting:async({mid})=>friends.delete(mid)
 }}
}
