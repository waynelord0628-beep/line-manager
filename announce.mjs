import {createHash} from 'node:crypto';
import {setTimeout as wait} from 'node:timers/promises';
import {inspect} from './shared.mjs';

import {personal} from './personal.mjs';

// Resolve scheduled destinations again using the current account's own list.
export async function audience(base,kind){
 if(!['groups','friends'].includes(kind))throw Error('BAD_KIND')
 let rows
 await personal(base)({kind,action:'load'},e=>{if(e.rows)rows=e.rows},()=>false)
 return rows.filter(r=>r.enabled).map(({name,mid,tag,count})=>{
  const group=kind==='groups',large=group&&count>50
  const prefix=group?'【一般群組'+(count?' · '+count+' 人':'')+'】':'【好友】'
  return {
   title:prefix+name+' · '+tag,
   target:kind+':'+identity(mid)+':'+(large?identity(mid,name,'large')+':large':identity(mid,name)),mid
  }
 })
}
export function fault(e){
 const code=String(e?.data?.code??e?.cause?.code??e?.code??'')
 if(/^[A-Z][A-Z0-9_]{1,45}$/.test(code)&&/^(?:E2EE_|NOT_|INVALID_|FORBIDDEN|TALK_|REQUEST_|INTERNAL_|MESSAGE_|EXCESSIVE_|ECONN|ETIMEDOUT|ENOTFOUND|UND_ERR_)/.test(code))return code
 if(/^\d{1,5}$/.test(code))return 'LINE_'+code
 if(/E2EE|encrypt|group key/i.test(e?.message||''))return 'ENCRYPTION'
 if(/fetch failed|network|timeout/i.test(e?.message||''))return 'NETWORK'
 return 'EXCEPTION'
}
// Only inspect active members of this destination. Do not persist contact data.
async function checkGroupMembers(base,mids,report){
 if(!mids.length)return true
 const expected=new Set(mids),confirmed=new Set()
 let timer
 try{
  const result=await Promise.race([
   base.relation.getContactsV3({mids}),
   new Promise((_,reject)=>{timer=setTimeout(()=>reject(new Error('timeout')),3000)})
  ])
  for(const member of Array.isArray(result?.responses)?result.responses:[]){
   const id=member?.targetUserMid
   if(!expected.has(id))continue
   if(member.userType==='BOT'||member.userType===2){
    report('members','GROUP_BOT');return false
   }
   if(member.userType==='USER'||member.userType===1)confirmed.add(id)
  }
  if(confirmed.size===expected.size)return true
  report('members','MEMBERS_INCOMPLETE')
 }catch(e){
  report('members',fault(e)==='NETWORK'?'MEMBERS_NETWORK':'MEMBERS_FAILED')
 }finally{clearTimeout(timer)}
 return false
}

export async function publishDirect(base,{text,due,target,compactGroup=false},now=Date.now,report=()=>{},sleep=wait){
 if(!text?.trim()||!Number.isSafeInteger(due)||due>now())return 'invalid'
 if(now()-due>60000)return 'missed'
 let mid,large=false,checkMids
 try{
  const [kind,id,signature,scope,...extra]=target.split(':')
  if(extra.length||(scope!==undefined&&(kind!=='groups'||scope!=='large')))return 'invalid'
  const talk=base.talk,group=kind==='groups'
  if(!group&&kind!=='friends')return 'invalid'
  const mids=group?(await talk.getAllChatMids({request:{withMemberChats:true,withInvitedChats:false},syncReason:'INTERNAL'})).memberChatMids:
   await talk.getAllContactIds({syncReason:'INTERNAL'})
  const matches=mids.filter(i=>i!==base.profile.mid&&i.startsWith(group?'c':'u')&&identity(i)===id)
  if(matches.length!==1)return 'unavailable'
  mid=matches[0]
  let name
  if(group){
   const chat=(await talk.getChats({chatMids:[mid],withMembers:true,withInvitees:false})).chats?.[0]
   if(chat?.chatMid!==mid||!Object.hasOwn(chat.extra.groupExtra.memberMids,base.profile.mid))return 'unavailable'
   const members=chat.extra.groupExtra.memberMids
   // LINE Encryption Report 2025: Letter Sealing covers groups up to 50 members.
   // Count current members only. Never change delivery mode after a failed send.
   large=Object.keys(members).length>50
   if(large!==(scope==='large')){
    report('eligibility','GROUP_SIZE_CHANGED')
    return 'unavailable'
   }
   if(!large)checkMids=Object.keys(members).filter(id=>id!==base.profile.mid)
   name=chat.chatName
  }else{
   if((await talk.getBlockedContactIds({syncReason:'INTERNAL'})).includes(mid))return 'unavailable'
   const friend=(await talk.getContacts({mids:[mid]}))?.[0]
   if(friend?.mid!==mid)return 'unavailable'
   name=friend.displayNameOverridden?.trim()||friend.displayName
  }
  const currentName=name?.replace(/[\p{Cc}\u202a-\u202e\u2066-\u2069]/gu,' ').trim()
  if(!currentName||signature!==(large?identity(mid,currentName,'large'):identity(mid,currentName)))return 'unavailable'
 }catch(e){report('eligibility',fault(e));return 'unavailable'}
 if(checkMids&&!await checkGroupMembers(base,checkMids,report))return 'unavailable'
 if(now()<due||now()-due>60000)return 'missed'
 const started=now()
 let msg
 // Use the SDK's standard group delivery only for confirmed large groups.
 const request=large?{to:mid,text}:{to:mid,text,e2ee:true}
 // Select a single transport before dispatch. Never retry an earlier announcement.
 const compact=compactGroup===true&&!large&&target.startsWith('groups:')
 let chunks
 if(compact){
  try{
   chunks=await base.e2ee.encryptE2EEMessage(mid,text)
   if(!Array.isArray(chunks)||chunks.length!==5)throw Error('E2EE preparation failed')
  }catch(e){report('prepare',fault(e));return 'unavailable'}
  if(now()<due||now()-due>60000)return 'missed'
 }
 try{
  if(compact){
   const result=await base.talk.sendCompactE2EEMessage({to:mid,chunks})
   const id=String(result?.messageId??'')
   // Compact receipts contain no destination. Require an exact room read-back.
   if(/^[1-9][0-9]*$/.test(id))msg={id}
  }else msg=await base.talk.sendMessage(request)
 }
 catch(e){
  const code=compact&&e?.name==='CompactMessageProtocolError'&&Number.isInteger(e.code)
   ?'COMPACT_'+e.code:fault(e)
  if(compact)report('transport','COMPACT_E2EE')
  report('send',code)
  if(code==='E2EE_GROUP_TOO_MANY_MEMBERS'||code==='E2EE_RETRY_PLAIN')return 'unavailable'
 }
 const me=base.profile.mid
 if(msg&&((msg.to&&msg.to!==mid)||(msg.from&&msg.from!==me)||(msg.text!=null&&msg.text!==text))){
  report('receipt','MISMATCH');return 'unknown'
 }
 const accepted=!!(msg?.id&&msg.to===mid)
 if(!accepted&&!(compact&&msg?.id))report('receipt',msg?.id?'NO_TARGET':'NO_RECEIPT')
 // Only a matching server message ID can establish a verified read-back.
 for(let attempt=0;attempt<2;attempt++){
  await sleep(600)
  try{
   const recent=await base.talk.getRecentMessagesV2({messageBoxId:mid,messagesCount:15})
   if(!Array.isArray(recent)){report('check','BAD_RESPONSE');break}
   const mine=recent.filter(m=>m?.from===me&&m.to===mid)
   if(msg?.id&&mine.some(m=>String(m.id)===String(msg.id)&&(m.text==null||m.text===text)))return 'verified'
   if(!msg?.id&&mine.some(m=>m.text===text&&Number(m.createdTime)>=started&&Number(m.createdTime)<=now()+1000)){
    report('check','TEXT_MATCH_ONLY');return 'unknown'
   }
  }catch(e){report('check',fault(e));return accepted?'accepted':'unknown'}
 }
 report('check','NOT_FOUND')
 return accepted?'accepted':'unknown'
}

export function identity(...parts){
 return createHash('sha256').update(JSON.stringify(parts)).digest('hex');
}
export function destination(g){
 const room=g.parent?g.id:g.mainChatId;
 return room?identity(g.parent||g.id,room,g.parentName||'',g.name,!!g.parent):null;
}

// Only a verified chat is a destination. Never fall back to the community ID.
export async function publish(api,g,job,{now=Date.now,sleep=wait,report=()=>{}}={}){
 const {text,due,target}=job;
 const room=g?.parent?g.id:g?.mainChatId;
 if(!room||target!==destination(g)||typeof text!=='string'||!text.trim()||
    !Number.isSafeInteger(due)||now()<due)return 'invalid';
 if(now()-due>60000)return 'missed';
 let me;
 try{
  const guarded={
   getSquare:args=>api.getSquare(args),
   getSquareChat:async args=>{
    const result=await api.getSquareChat(args);
    const chat=result.squareChat;
    if(!chat||chat.type==null||(g.parent&&chat.name!==g.name))throw Error('ROOM_CHANGED');
    return result;
   }
  };
  ({me}=await inspect(guarded,g,false));
 }catch(e){report('eligibility',fault(e));return 'unavailable'}
 if(now()<due||now()-due>60000)return 'missed';
 let stage='send'
 // One send attempt only. A lost response does not imply failure.
 try{
  const result=await api.sendMessage({squareChatMid:room,text});
  const m=result?.createdSquareMessage?.message;
  if(!m?.id||m.to!==room||(m.from&&m.from!==me)||(m.text!=null&&m.text!==text)){report('receipt','MISMATCH');return 'unknown'}
  stage='check'
  let reason='NOT_FOUND'
  for(const delay of [400,850,1450]){
   await sleep(delay)
   let cursor
   for(let pageNo=0;pageNo<3;pageNo++){
    const page=await api.fetchSquareChatEvents({squareChatMid:room,limit:100,...cursor})
    if(!Array.isArray(page?.events))throw Error('FORMAT')
    let oldest=Infinity
    for(const event of page.events){
     for(const a of [event.payload?.sendMessage,event.payload?.receiveMessage]){
      const x=a?.squareMessage?.message
      if(!x?.id)continue
      const at=Number(x.createdTime)
      if(at>0)oldest=Math.min(oldest,at)
      if(String(x.id)!==String(m.id))continue
      if((a.squareChatMid&&a.squareChatMid!==room)||(x.to&&x.to!==room)||(a.squareMid&&a.squareMid!==(g.parent||g.id))){reason='ROOM_MISMATCH';continue}
      if(x.from!==me){reason=x.from?'SENDER_MISMATCH':'NO_SENDER';continue}
      if(x.text!=null&&x.text!==text){reason='TEXT_MISMATCH';continue}
      // The fetch is scoped to this room. Event payloads may omit redundant fields.
      if(x.text===text||m.text===text)return 'verified'
      reason='NO_TEXT'
     }
    }
    if(!page.events.length||oldest<Number(m.createdTime)-1000)break
    if(page.continuationToken&&page.continuationToken!==cursor?.continuationToken)
     cursor={continuationToken:page.continuationToken,syncToken:page.syncToken}
    else if(page.events.length>=100&&page.syncToken&&page.syncToken!==cursor?.syncToken)
     cursor={direction:2,syncToken:page.syncToken}
    else break
   }
  }
  report('check',reason)
 }catch(e){report(stage,fault(e))}
 return stage==='check'?'accepted':'unknown';
}
