import {activity} from './activity.mjs'
import {fake} from './fake.mjs'
import {groups,roster} from './batch.mjs'
import assert from 'node:assert/strict'
const api=fake(),dir=await groups(api,()=>{}),noop=()=>{}
const g=dir.items[0],list=await roster(api,g,noop)
const room=g.mainChatId,ids=[...list.rows.keys()],id=ids[1],t=Date.now()-5000
list.g.ownJoin={id:list.g.me,time:t-50000}
const msg=(mid,from,n)=>({payload:{receiveMessage:{squareChatMid:room,squareMessage:{message:{from,id:mid,createdTime:t-n*86400000,contentType:'NONE',text:'not stored'}}}}})
const join={createdTime:t-100,payload:{notifiedJoinSquareChat:{squareChatMid:room,joinedMember:{squareMemberMid:id}}}}
const leave={createdTime:t,payload:{notifiedLeaveSquareChat:{squareChatMid:room,squareMemberMid:id}}}
const opts={pace:noop}
const run=()=>activity(api,list,noop,()=>false,opts)
api.fetchSquareChatEvents=async p=>{
 assert.equal(p.squareChatMid,room)
 if(!p.syncToken)return {events:[msg('1',id,1),join,leave],syncToken:'a'}
 assert.equal(p.direction,2)
 if(p.syncToken==='a')return {events:[msg('1',id,1),msg('2',id,8),msg('3',id,60),msg('4','former',93),join,leave],syncToken:'b'}
 return {events:[]}
}
const a=await run(),s=a.stats.find(x=>x.id===id)
assert.deepEqual([a.total,a.matched,a.joins,a.leaves,s.d7,s.d30,s.d90],[4,3,1,1,1,2,3])
assert.ok(s.join<s.leave&&a.stats.some(x=>x.own&&x.id===list.g.me))
assert.ok(!JSON.stringify(a).includes('not stored'))
await assert.rejects(activity(api,list,noop,()=>true,opts),/LOAD_CANCELLED/)
api.fetchSquareChatEvents=async()=>({events:[msg('1',id,2)],syncToken:'same'})
assert.equal((await run()).reason,'游標重複')
api.fetchSquareChatEvents=async()=>({events:[{payload:{receiveMessage:{squareChatMid:'different'}}}]})
await assert.rejects(run(),/FORMAT/)
await assert.rejects(activity(api,{g:{id:'community'},rows:list.rows},noop,()=>false,opts),/NO_ROOM/)
let calls=0,progress=''
api.fetchSquareChatEvents=async ({syncToken,limit})=>{
 assert.equal(limit,100)
 assert.equal(syncToken,calls?String(calls):undefined)
 calls++
 return {events:[msg(String(calls),id,calls)],syncToken:calls<502?String(calls):undefined}
}
const deep=await activity(api,list,x=>{progress=x},()=>false,opts)
assert.deepEqual([deep.pages,deep.total,deep.oldest,deep.reason],[502,502,t-502*86400000,'無後續游標'])
assert.ok(progress.includes(new Date(deep.oldest+28800000).toISOString().slice(0,10)))
calls=0
await assert.rejects(activity(api,list,noop,()=>calls>=501,opts),/LOAD_CANCELLED/)
assert.equal(calls,501)
console.log('PASS activity pagination, room scope, counts, joins, stop, no message content')
