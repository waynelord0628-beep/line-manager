import assert from 'node:assert/strict'
import {mkdtempSync,readFileSync,rmSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {History} from './history.mjs'
import {activity} from './activity.mjs'
import {fake} from './fake.mjs'
import {groups,roster} from './batch.mjs'

const dir=mkdtempSync(join(tmpdir(),'activity-test-')),path=join(dir,'history.sqlite')
const user='not-a-real-account',api=fake(),noop=()=>{}
const list=await roster(api,(await groups(api,noop)).items[0],noop)
const from=[...list.rows.keys()][1],room=list.g.mainChatId,t=Date.now()-60000
let calls=0,hi=50000,low=1
const msg=i=>({payload:{receiveMessage:{squareChatMid:room,squareMessage:{message:{id:'message-'+i,createdTime:t+(i-50000)*1000,from,contentType:'NONE',text:'test-only-body'}}}}})
api.fetchSquareChatEvents=async({syncToken,limit})=>{
 calls++
 const start=Number(syncToken??hi),end=Math.max(start-limit+1,low)
 return {events:Array.from({length:start-end+1},(_,i)=>msg(start-i)),syncToken:end>low?String(end-1):undefined}
}
let db=new History(path,user)
const run=(full=false,stop=()=>false)=>activity(api,list,noop,stop,{history:db,pace:noop,full})
try{
 const a=await run()
 assert.equal(a.total,50000);assert.equal(calls,500)
 db.close()
 const other=new History(path,'other')
 assert.equal(other.read(list),null)
 other.close()
 db=new History(path,user)
 assert.equal(db.read(list).total,50000)
 assert.equal(db.read({...list,g:{...list.g,mainChatId:'other-room'}}),null)
 assert.equal(db.read(list,t+100*86400000).stats.find(s=>s.id===from).d90,0)
 hi+=15;low=10000;calls=0
 const b=await run()
 assert.deepEqual([b.added,b.total,b.pages,b.oldest,b.history.length],[15,50015,2,a.oldest,2])
 console.log('PASS disk reopen and rolling expiry, 50,000/500 pages then +15/2 pages')
 calls=0;hi+=5
 await assert.rejects(run(false,()=>calls>=1),/LOAD_CANCELLED/)
 assert.equal(db.read(list).total,50015)
 const c=await run(true)
 assert.deepEqual([c.added,c.total,c.oldest],[5,50020,a.oldest])
 const second=new History(path,user)
 const scan=second.begin(list,false)
 scan.stage('msg:message-50020',from,t+20000,'text')
 assert.equal((await run()).added,0)
 assert.throws(()=>scan.commit({now:Date.now(),reason:'test',pages:1,skipped:0}),/CACHE_CHANGED/)
 second.close()
 const before=db.read(list)
 api.fetchSquareChatEvents=async()=>({events:[msg(50031)],syncToken:'bad'})
 await assert.rejects(run(true),/REPEATED_CURSOR/)
 assert.equal(db.read(list).history.length,before.history.length)
 api.fetchSquareChatEvents=async()=>({events:[msg(50040)]})
 const g=await run()
 assert.ok(g.gap);assert.equal(g.total,50021)
 const current=db.read({...list,rows:new Map()})
 assert.equal(current.matched,0);assert.equal(current.total,50021)
 db.close()
 const bytes=readFileSync(path)
 for(const value of [user,from,room,'test-only-body','message-50000'])assert.ok(!bytes.includes(value))
 console.log('PASS rollback, full rescan, cross-writer conflict, gap, departed member, no raw identifiers or chat text')
}finally{
 if(db.db.isOpen)db.close()
 try{rmSync(dir,{recursive:true,force:true,maxRetries:2})}catch{console.log('temp test folder in use')}
}
