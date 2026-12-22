import assert from 'node:assert/strict'
import {personal,demoBase} from './personal.mjs'
const base=demoBase(),manage=personal(base,()=>{},()=>{})
const run=async(kind,action,keys=[])=>{
 const events=[]
 await manage({kind,action,keys},e=>events.push(e),()=>false)
 return events.at(-1)
}
const groups=(await run('groups','load')).rows,friends=(await run('friends','load')).rows
const g=groups[0].key,f=friends[0].key
for(const [kind,action,key] of [['members','load',g],['members','remove',g],['groups','remove',g],['groups','leave',f],['friends','delete',g],['groups','block',g],['friends','block',g],['groups','leave',groups[0].mid]])await assert.rejects(run(kind,action,[key]))
const read={kind:'members',groupKey:g,action:'load',keys:[]}
let view
await manage(read,e=>{if(e.rows)view=e},()=>false)
assert.equal(view.rows[0].tag,'000001')
assert.ok(!('mid' in view.rows[0]))
assert.ok(!JSON.stringify(view).includes(friends[0].mid))
assert.equal(view.rows.length,1);assert.equal(view.rows[0].enabled,false)
await assert.rejects(manage({...read,action:'remove',keys:[view.rows[0].key]},()=>{},()=>false))
assert.equal((await run('groups','leave',[g])).result,'已退出')
assert.equal((await run('friends','delete',[f])).result,'已刪除')
assert.equal((await run('friends','block',[friends[1].key])).result,'已封鎖')
assert.deepEqual(await base.talk.getBlockedContactIds(),[friends[1].mid])
assert.equal((await run('friends','load')).rows.length,14)
await assert.rejects(run('groups','leave',[g]))
console.log('PASS public self leave and friend deletion, rejects member operations')
