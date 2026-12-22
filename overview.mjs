import {createHash} from 'node:crypto'
const day=86400000, offset=28800000
const senderKey=(scope,id)=>createHash('sha256').update(JSON.stringify([scope,id])).digest('hex')

// Read only committed data; the in-flight scan lives in a separate temp table.
export function overview(store,list,start,end){
 const {db}=store,scope=store.scope(list.g),run=store.last(scope)
 if(!run)return null
 const today=Math.floor((Date.now()+offset)/day)
 const oldest=db.prepare('SELECT min(t) t FROM events WHERE scope=?').get(scope).t
 const first=oldest?Math.floor((oldest+offset)/day):today
 if(start===null&&end===null){start=first;end=today}
 if(!Number.isInteger(start)||!Number.isInteger(end)||start<14610||end>today||start>end||end-start>11000)throw Error('RANGE')
 const span=end-start+1,cut=start*day-offset,until=(end+1)*day-offset
 const from=cut-span*day
 const series=Array.from({length:span},()=>[0,0,0,0])
 const heat=Array(168).fill(0),kinds=[0,0,0,0],previous=[0,0,0,0]
 const members=new Map([...list.rows.keys()].map(id=>[senderKey(scope,id),id]))
 const active=new Map(),prev=new Set()
 const totals=[0,0,0,0]
 const query=db.prepare(`SELECT CAST((t+28800000)/86400000 AS INTEGER) d,
 CAST((t+28800000)/3600000 AS INTEGER)%24 h,kind,count(*) n
 FROM events WHERE scope=? AND t>=? AND t<? GROUP BY d,h,kind`)
 for(const {d,h,kind,n} of query.iterate(scope,from,until)){
  const col=kind==='join'?2:kind==='leave'?3:0
  if(d<start){previous[col]+=n;continue}
  totals[col]+=n;series[d-start][col]+=n
  if(col===0){heat[((d+3)%7)*24+h]+=n;kinds[['text','image','sticker','other'].indexOf(kind)]+=n}
 }
 const users=db.prepare(`SELECT CAST((t+28800000)/86400000 AS INTEGER) d,sender,count(*) n
 FROM events WHERE scope=? AND t>=? AND t<? AND kind NOT IN ('join','leave') GROUP BY d,sender`)
 for(const {d,sender,n} of users.iterate(scope,from,until)){
  const id=members.get(sender)
  if(!id)continue
  if(d<start){prev.add(id);continue}
  series[d-start][1]++
  active.set(id,(active.get(id)||0)+n)
 }
 previous[1]=prev.size;totals[1]=active.size
 const rank=[...active].sort((a,b)=>b[1]-a[1]).slice(0,20)
 return {first,start,end,series,heat,kinds,rank,totals,previous:first<=start-span&&!run.gap?previous:null,
  gap:Boolean(run.gap),stamp:run.stamp}
}
