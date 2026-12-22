import assert from 'node:assert/strict';
import {fake} from './fake.mjs';
import {directory} from './shared.mjs';
import {publish,destination} from './announce.mjs';
const api=fake(),{items}=await directory(api);
const main=items[0],sub=items[1],opts={now:()=>90000,sleep:async()=>{}};
const job=g=>({text:'公告\n第二行',target:destination(g),due:90000});
const calls=[],send=api.sendMessage;
api.sendMessage=o=>{calls.push(o.squareChatMid);return send(o)};
for(const g of [main,sub])assert.equal(await publish(api,g,job(g),opts),'verified');
assert.deepEqual(calls,[main.mainChatId,sub.id]);
assert.equal(await publish(api,sub,job(main),opts),'invalid');
assert.equal(await publish(api,{id:'community'},job(main),opts),'invalid');
assert.equal(await publish(api,sub,{...job(sub),due:20000},opts),'missed');
assert.equal(await publish(api,sub,{...job(sub),due:99000},opts),'invalid');
const altered={...sub,name:'renamed'};
assert.equal(await publish(api,altered,job(altered),opts),'unavailable');
const noAccess={...api,getSquareChat:async()=>({})};
assert.equal(await publish(noAccess,sub,job(sub),opts),'unavailable');
assert.equal(calls.length,2);
api.fetchSquareChatEvents=async()=>({events:[]});
assert.equal(await publish(api,sub,job(sub),opts),'accepted');
assert.equal(calls.length,3);
console.log('PASS main/sub delivery, target binding, expiry, membership, no resend');
import {audience,publishDirect} from './announce.mjs'
import {demoBase} from './personal.mjs'
{
 const base=demoBase(),talk=base.talk,sent=[]
 talk.sendMessage=async o=>{sent.push(o);return {id:'ok',to:o.to}}
 for(const kind of ['groups','friends']){
  const [first]=await audience(base,kind)
  const job={due:500,text:'mock',target:first.target}
  assert.equal(await publishDirect(base,job,()=>501),'accepted')
  assert.deepEqual(sent.at(-1),{to:first.mid,text:'mock',e2ee:true})
  assert.equal(await publishDirect(base,job,()=>70000),'missed')
  if(kind==='groups')await talk.deleteSelfFromChat({request:{chatMid:first.mid}})
  else await talk.updateContactSetting({mid:first.mid})
  assert.equal(await publishDirect(base,job,()=>510),'unavailable')
 }
 assert.equal(sent.length,2)
 console.log('PASS announcements to own groups and friends, revoked eligibility, expiry')
}

{
 const base=demoBase(),t=base.talk,[r]=await audience(base,'groups')
 const events=[],job={target:r.target,due:1000,text:'example'}
 const send=()=>publishDirect(base,job,()=>1000,(...pair)=>events.push(pair),async()=>{})
 let calls=0
 t.sendMessage=async()=>{calls++;return {id:'m1'}}
 t.getRecentMessagesV2=async()=>[{id:'m1',from:base.profile.mid,to:r.mid}]
 assert.equal(await send(),'verified')
 t.getRecentMessagesV2=async()=>[{id:'m1',from:'someone',to:r.mid}]
 assert.equal(await send(),'unknown')
 t.sendMessage=async()=>{calls++;throw Error('fetch failed secret text')}
 assert.equal(await send(),'unknown')
 assert.equal(calls,3)
 assert.ok(events.some(e=>e[1]==='NETWORK')&&!JSON.stringify(events).includes('secret'))
 console.log('PASS missing destination, mismatched sender, network error, no resend')
}

{
 const base=demoBase(),[r]=await audience(base,'groups'),trace=[]
 let sends=0,checks=0
 base.talk.sendMessage=async o=>{sends++;assert.equal(o.e2ee,true);throw {data:{code:'E2EE_GROUP_TOO_MANY_MEMBERS'}}}
 base.talk.getRecentMessagesV2=async()=>{checks++;return []}
 const result=await publishDirect(base,{target:r.target,text:'test',due:1},()=>2,(...e)=>trace.push(e),async()=>{})
 assert.equal(result,'unavailable');assert.equal(sends,1);assert.equal(checks,0)
 assert.deepEqual(trace,[['send','E2EE_GROUP_TOO_MANY_MEMBERS']])
 console.log('PASS encrypted group limit: no resend or fallback')
}

{
 const base=demoBase(),talk=base.talk,mid=(await talk.getAllChatMids()).memberChatMids[0]
 const group=(await talk.getChats({chatMids:[mid]})).chats[0].extra.groupExtra
 const size=n=>{group.memberMids=Object.fromEntries([['u-self',1],...Array.from({length:n-1},(_,i)=>['u'+String(i).padStart(32,'0'),1])])}
 const sent=[],trace=[]
 talk.sendMessage=async req=>{sent.push(req);return {id:'msg',to:mid,from:base.profile.mid}}
 talk.getRecentMessagesV2=async()=>[{id:'msg',to:mid,from:base.profile.mid,text:'demo'}]
 const run=r=>publishDirect(base,{target:r.target,due:5,text:'demo'},()=>5,(...a)=>trace.push(a),async()=>{})
 size(50)
 const [small]=await audience(base,'groups')
 assert.equal(await run(small),'verified');assert.equal(sent[0].e2ee,true)
 size(51)
 assert.equal(await run(small),'unavailable')
 const [large]=await audience(base,'groups')
 assert.ok(large.target.endsWith(':large')&&large.title.includes('51 人'))
 assert.equal(await run(large),'verified')
 assert.deepEqual(sent[1],{to:mid,text:'demo'})
 size(500);assert.equal(await run(large),'verified')
 size(49);assert.equal(await run(large),'unavailable')
 assert.equal(sent.length,3)
 assert.deepEqual(trace,[['eligibility','GROUP_SIZE_CHANGED'],['eligibility','GROUP_SIZE_CHANGED']])
 console.log('PASS 50, 51, 500 members, changed audience and receipt matching')
}

{
 const sq=fake(),room=sub.id,original=sq.sendMessage
 let record,sends=0,reads=0
 sq.sendMessage=async o=>{
  sends++
  const result=await original(o)
  record=result.createdSquareMessage.message
  return result
 }
 const event=()=>({payload:{receiveMessage:{squareMessage:{message:{id:record.id,from:record.from,text:record.text}}}}})
 sq.fetchSquareChatEvents=async o=>{
  assert.equal(o.squareChatMid,room)
  ++reads
  return o.continuationToken?{events:[event()]}:{events:[{}],continuationToken:'next'}
 }
 assert.equal(await publish(sq,sub,job(sub),opts),'verified')
 assert.equal(reads,2)
 reads=0
 sq.fetchSquareChatEvents=async()=>({events:++reads===3?[event()]:[]})
 assert.equal(await publish(sq,sub,job(sub),opts),'verified')
 const trace=[]
 sq.fetchSquareChatEvents=async()=>{const e=event();e.payload.receiveMessage.squareChatMid='wrong';return {events:[e]}}
 assert.equal(await publish(sq,sub,job(sub),{...opts,report:(...e)=>trace.push(e)}),'accepted')
 assert.deepEqual(trace,[['check','ROOM_MISMATCH']])
 assert.equal(sends,3)
 console.log('PASS delayed and paged square events, omitted optional fields, wrong room, no repeat sends')
}

{
 const base=demoBase(),talk=base.talk,mid=(await talk.getAllChatMids()).memberChatMids[0]
 const members=(await talk.getChats({chatMids:[mid]})).chats[0].extra.groupExtra.memberMids
 for(let i=0;i<25;i++)members['extra'+i]=1
 assert.equal(Object.keys(members).length,27)
 const [group]=await audience(base,'groups')
 const trace=[];let calls=0
 talk.sendMessage=async()=>{calls++;throw {data:{code:'E2EE_RETRY_PLAIN'}}}
 const result=await publishDirect(base,{target:group.target,text:'mock',due:1},()=>2,(...e)=>trace.push(e),async()=>{})
 assert.equal(calls,1);assert.equal(result,'unavailable')
 assert.deepEqual(trace,[['send','E2EE_RETRY_PLAIN']])
 console.log('PASS 27-member error isolated, no repeated delivery')
}

{
 const base=demoBase(),talk=base.talk,mid=(await talk.getAllChatMids()).memberChatMids[0]
 const members=(await talk.getChats({chatMids:[mid]})).chats[0].extra.groupExtra.memberMids
 for(let i=0;i<25;i++)members['extra'+i]=1
 const [group]=await audience(base,'groups')
 let count=0,ordinary=0,trace=[]
 const chunks=[1,2,3,4,5]
 base.e2ee={encryptE2EEMessage:async(to,text)=>{assert.equal(to,mid);assert.equal(text,'mock');return chunks}}
 talk.sendMessage=async()=>{ordinary++}
 talk.sendCompactE2EEMessage=async req=>{count++;assert.deepEqual(req,{to:mid,chunks});return {messageId:993344556677889900n}}
 const send=()=>publishDirect(base,{target:group.target,text:'mock',due:1,compactGroup:true},()=>2,(...e)=>trace.push(e),async()=>{})
 const echo={from:base.profile.mid,to:mid,id:'993344556677889900'}
 talk.getRecentMessagesV2=async()=>[echo]
 assert.equal(await send(),'verified');assert.equal(count,1)
 talk.getRecentMessagesV2=async()=>[{...echo,to:'wrong'}]
 assert.equal(await send(),'unknown');assert.equal(count,2)
 talk.sendCompactE2EEMessage=async()=>{count++;throw {name:'CompactMessageProtocolError',code:44}}
 assert.equal(await send(),'unknown');assert.equal(count,3)
 assert.ok(trace.some(([stage,code])=>stage==='send'&&code==='COMPACT_44'))
 base.e2ee.encryptE2EEMessage=async()=>{throw {data:{code:'E2EE_RETRY_PLAIN'}}}
 assert.equal(await send(),'unavailable');assert.equal(count,3);assert.equal(ordinary,0)
 assert.deepEqual(trace.at(-1),['prepare','E2EE_RETRY_PLAIN'])
 console.log('PASS compact encrypted group single dispatch, exact receipt and preparation error')
}

{
 const base=demoBase(),talk=base.talk,trace=[],writes=[]
 const mids=(await talk.getAllChatMids()).memberChatMids.slice(0,4)
 const chats=(await talk.getChats({chatMids:mids})).chats
 for(const [i,n] of [27,50,90,1].entries()){
  chats[i].extra.groupExtra.memberMids=Object.fromEntries([[base.profile.mid,1],...Array.from({length:n-1},(_,j)=>['u'+i+'-'+j,1])])
 }
 const [g27,g50,g90,g1]=await audience(base,'groups'),[friend]=await audience(base,'friends')
 const checks=[]
 base.relation.getContactsV3=async({mids})=>{
  checks.push(mids.length)
  return {responses:mids.map((targetUserMid,i)=>({targetUserMid,userType:i===mids.length-1?(mids.length===26?'BOT':2):1}))}
 }
 talk.sendMessage=async req=>{writes.push(req.to);return {id:'1',to:req.to}}
 talk.getRecentMessagesV2=async({messageBoxId:to})=>[{id:'1',to,from:base.profile.mid}]
 const run=r=>publishDirect(base,{target:r.target,due:1,text:'offline'},()=>2,(...e)=>trace.push(e),async()=>{})
 const results=[]
 for(const room of [g27,g50,g90,g1,friend])results.push(await run(room))
 const testApi=fake(),room=(await directory(testApi)).items[0]
 results.push(await publish(testApi,room,job(room),opts))
 assert.deepEqual(results,['unavailable','unavailable','verified','verified','verified','verified'])
 assert.deepEqual(checks,[26,49])
 assert.deepEqual(writes,[g90.mid,g1.mid,friend.mid])
 assert.deepEqual(trace,[['members','GROUP_BOT'],['members','GROUP_BOT']])
 base.relation.getContactsV3=async()=>({responses:[{targetUserMid:'unrelated',userType:2}]})
 assert.equal(await run(g27),'unavailable')
 assert.deepEqual(trace.at(-1),['members','MEMBERS_INCOMPLETE'])
 base.relation.getContactsV3=async()=>{throw Error('fetch failed private data')}
 assert.equal(await run(g27),'unavailable')
 assert.deepEqual(trace.at(-1),['members','MEMBERS_NETWORK'])
 base.relation.getContactsV3=async()=>new Promise(()=>{})
 assert.equal(await run(g27),'unavailable')
 assert.deepEqual(trace.at(-1),['members','MEMBERS_NETWORK'])
 assert.equal(writes.length,3)
 base.relation.getContactsV3=demoBase().relation.getContactsV3
 assert.equal(await run(g27),'verified')
 console.log('PASS mixed: 27/50 bots skipped, 90 + self + friend + square verified, incomplete, network, timeout, fresh recheck')
}
