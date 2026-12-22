import {DatabaseSync} from 'node:sqlite'
import {createHash} from 'node:crypto'
import {mkdirSync} from 'node:fs'
import {join} from 'node:path'

const hash = (...v)=>createHash('sha256').update(JSON.stringify(v)).digest('hex')
const day=86400000
export const roomOf=g=>g.parent?g.id:g.mainChatId

export function openHistory(account,demo=false){
 if(demo)return new History(':memory:','demo')
 if(!account||!process.env.LOCALAPPDATA)throw Error('NO_PROFILE')
 const dir=join(process.env.LOCALAPPDATA,'LINE-Manager-Stable')
 mkdirSync(dir,{recursive:true})
 return new History(join(dir,'activity-v1.sqlite'),account)
}

// Persist only pseudonymous IDs, event category and time. Each scan stages
// changes privately so cancellation and network failures never replace a good run.
export class History{
 constructor(path,account){
  if(!account)throw Error('NO_PROFILE')
  this.account=account
  const db=this.db=new DatabaseSync(path)
  db.exec(`
   PRAGMA busy_timeout=5000;
   PRAGMA journal_mode=WAL;
   PRAGMA temp_store=MEMORY;
   CREATE TABLE IF NOT EXISTS events(
     scope TEXT NOT NULL, key TEXT NOT NULL, sender TEXT NOT NULL,
     t INTEGER NOT NULL, kind TEXT NOT NULL, PRIMARY KEY(scope,key)
   ) WITHOUT ROWID;
   CREATE TABLE IF NOT EXISTS runs(
     seq INTEGER PRIMARY KEY, scope TEXT NOT NULL, stamp INTEGER NOT NULL,
     pages INTEGER, reason TEXT, skipped INTEGER, added INTEGER, total INTEGER,
     active INTEGER, gap INTEGER, anchor TEXT);
   CREATE INDEX IF NOT EXISTS by_room ON runs(scope,seq);
   CREATE TEMP TABLE incoming(key TEXT PRIMARY KEY,sender TEXT,t INTEGER,kind TEXT) WITHOUT ROWID;`)
 }
 close(){this.db.close()}
 scope(g){
  const room=roomOf(g)
  if(!room||!g.me)throw Error('NO_ROOM')
  return hash(this.account,g.parent||g.id,room,g.me)
 }
 last(scope){return this.db.prepare('SELECT * FROM runs WHERE scope=? ORDER BY seq DESC LIMIT 1').get(scope)}
 begin(list,full){
  const scope=this.scope(list.g),db=this.db,prior=this.last(scope)
  db.exec('DELETE FROM incoming')
  const insert=db.prepare('INSERT OR IGNORE INTO incoming VALUES(?,?,?,?)')
  const senders=new Map()
  let newest=0,anchor=null,overlap=false,messages=0,priorPage=false
  const sender=id=>{
   if(!id)return ''
   if(!senders.has(id))senders.set(id,hash(scope,id))
   return senders.get(id)
  }
  return {
   prior,
   stage(id,from,t,kind){
    const key=hash(scope,id)
    if(prior?.anchor===key)overlap=true
    if(t>newest){newest=t;anchor=key}
    if(insert.run(key,sender(from),t,kind).changes && kind!=='join' && kind!=='leave')messages++
   },
   count:()=>messages,
   reached(){
    // Read one extra page past the last successful high water mark.
    const enough=priorPage
    priorPage=overlap
    return !full&&enough
   },
   commit:({now,pages,reason,skipped})=>{
    if(prior?.anchor&&!anchor)throw Error('EMPTY_REFRESH')
    db.exec('BEGIN IMMEDIATE')
    try{
     if(this.last(scope)?.seq!==prior?.seq)throw Error('CACHE_CHANGED')
     const added=db.prepare("SELECT count(*) n FROM incoming i WHERE kind NOT IN ('join','leave') AND NOT EXISTS(SELECT 1 FROM events e WHERE e.scope=? AND e.key=i.key)").get(scope).n
     db.prepare('INSERT OR IGNORE INTO events SELECT ?,key,sender,t,kind FROM incoming').run(scope)
     const gap=prior?.gap||Number(Boolean(prior?.anchor&&!overlap))
     const next=db.prepare('INSERT INTO runs(scope,stamp,pages,reason,skipped,added,gap,anchor) VALUES(?,?,?,?,?,?,?,?)').run(scope,now,pages,reason,skipped,added,gap,anchor)
     const result=this.read(list,now,false)
     db.prepare('UPDATE runs SET total=?,active=? WHERE seq=?').run(result.total,result.stats.filter(s=>s.n>0).length,next.lastInsertRowid)
     db.exec('COMMIT')
     result.history=this.history(scope)
     return result
    }catch(e){if(db.isTransaction)db.exec('ROLLBACK');throw e}
   }
  }
 }
 history(scope){
  return this.db.prepare('SELECT stamp,added,total,active,pages FROM runs WHERE scope=? ORDER BY seq DESC LIMIT 100').all(scope)
 }
 read(list,now=Date.now(),cached=true){
  const {g,rows}=list,scope=this.scope(g),run=this.last(scope)
  if(!run)return null
  const lookup=new Map([...rows.keys()].map(i=>[hash(scope,i),i]))
  const kinds={text:0,image:0,sticker:0,other:0}
  const counts=this.db.prepare(`SELECT kind,count(*) n,min(t) first,max(t) last FROM events WHERE scope=? GROUP BY kind`).all(scope)
  let oldest=0,latest=0,matched=0,joins=0,leaves=0,total=0
  for(const c of counts){
   if(c.kind==='join'){joins=c.n;continue}
   if(c.kind==='leave'){leaves=c.n;continue}
   kinds[c.kind]=c.n;total+=c.n;oldest=Math.min(oldest||c.first,c.first);latest=Math.max(latest,c.last)
  }
  const stats=[]
  const query=this.db.prepare(`WITH e AS (SELECT sender,t,kind,kind NOT IN ('join','leave') AS msg FROM events WHERE scope=?)
   SELECT sender,sum(msg) n,min(t) FILTER(WHERE msg) first,max(t) FILTER(WHERE msg) last,
    sum(msg AND t>=?) d7,sum(msg AND t>=?) d30,sum(msg AND t>=?) d90,
    max(t) FILTER(WHERE kind='join') joined,max(t) FILTER(WHERE kind='leave') departed
   FROM e GROUP BY sender`)
  for(const r of query.iterate(scope,now-7*day,now-30*day,now-90*day)){
   const id=lookup.get(r.sender)
   if(!id)continue
   matched+=r.n
   stats.push({id,n:r.n,first:r.first||0,last:r.last||0,d7:r.d7,d30:r.d30,d90:r.d90,join:r.joined||0,leave:r.departed||0})
  }
  if(g.ownJoin?.id===g.me&&rows.has(g.me)&&Number.isSafeInteger(g.ownJoin.time)&&g.ownJoin.time>1250000000000&&g.ownJoin.time<=now+60000){
   let s=stats.find(r=>r.id===g.me)
   if(!s){s={id:g.me,n:0,first:0,last:0,d7:0,d30:0,d90:0,join:0,leave:0};stats.push(s)}
   if(g.ownJoin.time>=s.join){s.join=g.ownJoin.time;s.own=true}
  }
  return {now:run.stamp,oldest,latest,pages:run.pages,matched,skipped:run.skipped,reason:run.reason,
   gap:!!run.gap,added:run.added,kinds,total,joins,leaves,stats,cached,history:cached?this.history(scope):[]}
 }
}
