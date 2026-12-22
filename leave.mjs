import {joined} from './shared.mjs'
import {randomUUID} from 'node:crypto'

export function leaveDirectory(options,scope){
 return options.map(g=>({name:g.name,parent:g.parentName||'',kind:scope(g),sub:!!g.parent,
  size:g.sizeHint||null,tag:(g.mainChatId||g.id).slice(-8),
  token:g.exitUnknown?null:randomUUID(),locked:!!g.exitUnknown,
  children:g.parent?0:options.filter(x=>x.parent===g.id).length}))
}

async function bounded(p){
 let timer
 try{return await Promise.race([p,new Promise((_,reject)=>{
  timer=setTimeout(()=>reject(Error('LEAVE_TIMEOUT')),12000)
 })])}finally{clearTimeout(timer)}
}

// A child room uses only its own chat membership. Never promote this to a parent exit.
async function chatMembership(api,g){
 if(!g.parent||!g.parentName||g.id===g.parent)return {status:'invalid'}
 const {square,myMembership:me}=await bounded(api.getSquare({squareMid:g.parent}))
 if(square?.mid!==g.parent||square.name!==g.parentName||me?.squareMid!==g.parent||
    !me.squareMemberMid||![2,'JOINED'].includes(me.membershipState))return {status:'changed'}
 const {squareChat:room,squareChatMember:m}=await bounded(api.getSquareChat({squareChatMid:g.id}))
 if(room?.squareMid!==g.parent||room.squareChatMid!==g.id||room.name!==g.name||
    ![1,2,'OPEN','SECRET'].includes(room.type)||![undefined,0,'ALIVE'].includes(room.state)||
    m?.squareMemberMid!==me.squareMemberMid||m.squareChatMid!==g.id||
    ![1,'JOINED'].includes(m.membershipState))return {status:'changed'}
 if(m.revision==null||!/^\d+$/.test(String(m.revision)))return {status:'revision'}
 return {status:'child',member:me.squareMemberMid,revision:m.revision}
}

async function leaveChild(api,g,approved,stop){
 if(approved!=='child')return 'invalid'
 let fresh
 try{fresh=await chatMembership(api,g)}catch{return 'lookup'}
 if(fresh.status!=='child')return fresh.status
 if(stop())return 'stopped'
 let received=false
 try{
  await bounded(api.leaveSquareChat({request:{squareChatMid:g.id,squareChatMemberRevision:fresh.revision,sayGoodbye:false}}))
  received=true
 }catch(e){
  const code=String(e?.data?.errorCode??e?.data?.code??'')
  if(['REVISION_MISMATCH','409'].includes(code))return 'changed'
  if(['FORBIDDEN','MEMBERSHIP_NOT_AUTHORIZED','PERMISSION_DENIED','PRECONDITION_FAILED','ILLEGAL_ARGUMENT','400','403','410'].includes(code))return 'denied'
 }
 return verifyExit(received,stop,async attempt=>{
  const {square,myMembership:me}=await bounded(api.getSquare({squareMid:g.parent}))
  if(square?.mid!==g.parent||me?.squareMid!==g.parent||me.squareMemberMid!==fresh.member||
     ![2,'JOINED'].includes(me.membershipState))return false
  const direct=attempt===1&&typeof api.getSquareChatMember==='function'
  const {squareChat:r,squareChatMember:m}=direct?
   await bounded(api.getSquareChatMember({request:{squareChatMid:g.id,squareMemberMid:fresh.member}})):
   await bounded(api.getSquareChat({squareChatMid:g.id}))
  return (direct||r?.squareMid===g.parent&&r.squareChatMid===g.id)&&m?.squareChatMid===g.id&&
     m.squareMemberMid===fresh.member&&[2,'LEFT'].includes(m.membershipState)
 })
}

// Writes run once. A successful empty RPC response and verified absence are separate outcomes.
async function verifyExit(received,stop,read){
 const delays=[0,500,1300]
 for(const [i,delay] of delays.entries()){
  if(delay)await new Promise(resolve=>setTimeout(resolve,delay))
  if(i&&stop())break
  try{if(await read(i))return 'left'}catch(e){if(e?.message==='LEAVE_TIMEOUT')break}
  if(stop())break
 }
 return received?'accepted':'unknown'
}

// Verify the whole community, not the selected main chat or a cached count.
export async function inspectExit(api,g){
 if(!g?.id||!g.name)return 'invalid'
 try{
  if(g.parent)return (await chatMembership(api,g)).status
  const {square,myMembership:me,squareStatus}=await bounded(api.getSquare({squareMid:g.id}))
  if(square?.mid!==g.id||square.name!==g.name||me?.squareMid!==g.id||!me.squareMemberMid||
     ![2,'JOINED'].includes(me.membershipState))return 'changed'
  if([2,10,'CO_ADMIN','MEMBER'].includes(me.role))return 'ready'
  if(![1,'ADMIN'].includes(me.role))return 'changed'
  if(Number(squareStatus?.memberCount)>1)return 'owner'
  const page=await bounded(api.searchSquareMembers({request:{squareMid:g.id,
   searchOption:{membershipState:'JOINED',includingMe:true},limit:2}}))
  if(page?.members?.length>1||Number(page?.totalCount)>1)return 'owner'
  const only=page?.members?.[0]
  if(page?.continuationToken||page?.members?.length!==1||only?.squareMemberMid!==me.squareMemberMid||
    only.squareMid!==g.id||![2,'JOINED'].includes(only.membershipState)||
    (page.totalCount!=null&&Number(page.totalCount)!==1)||
    (squareStatus?.memberCount!=null&&Number(squareStatus.memberCount)!==1))return 'count'
  return 'solo'
 }catch(e){return e?.message==='LEAVE_TIMEOUT'?'timeout':'lookup'}
}

export async function leaveSelf(api,g,approved='ready',stop=()=>false){
 if(g?.parent)return leaveChild(api,g,approved,stop)
 const status=await inspectExit(api,g)
 if(!['ready','solo'].includes(status))return status
 if(status!==approved)return 'changed'
 if(stop())return 'stopped'
 let received=false
 try{
  await bounded(api.leaveSquare({request:{squareMid:g.id}}))
  received=true
 }catch(e){
  const code=String(e?.data?.errorCode??e?.data?.code??'')
  if(['FORBIDDEN','MEMBERSHIP_NOT_AUTHORIZED','PERMISSION_DENIED','PRECONDITION_FAILED','ILLEGAL_ARGUMENT'].includes(code))return 'denied'
 }
 return verifyExit(received,stop,async()=>!(await bounded(joined(api))).some(row=>row.id===g.id))
}

export function exitSelection(options,entries,tokens){
 if(!Array.isArray(tokens)||!tokens.length||new Set(tokens).size!==tokens.length)return []
 const ids=tokens.map(token=>token?entries.findIndex(e=>e.token===token):-1)
 return ids.every(i=>i>=0&&options[i]&&entries[i].sub===!!options[i].parent)?ids:[]
}
