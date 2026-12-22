export function fake(){
 const snapshotTime=Date.now();
 const data=new Map();
 const groups=['測試社群 A','測試社群 B','無權限','D','E','F','G','H','I'].map((name,i)=>({name,mid:'demo'+i}));
 for(const [i,g] of groups.entries())for(let j=0;j< (i?12:215);j++){
  const id='test-'+i+'-'+String(j).padStart(4,'0');
  data.set(id,{squareMid:g.mid,squareMemberMid:id,role:j===0?(i===2?10:1):j===1?2:10,membershipState:2,revision:1,displayName:j===0?'本人':j===1?'共同管理員':'模擬成員 '+(j===4?3:j)});
 }
 data.set('only-sub',{...data.get('test-0-0002'),squareMemberMid:'only-sub',displayName:'子群限定'});
 const chats=groups.map(g=>({squareMid:g.mid,squareChatMid:'main-'+g.mid,type:4,name:g.name}));
 for(let j=0;j<11;j++)chats.push({squareMid:groups[j%9].mid,squareChatMid:'sub-'+j,type:j%2?'OPEN':2,name:'子群 '+j});
 const members=id=>{
  const room=chats.find(c=>c.squareChatMid===id);
  const all=[...data.values()].filter(m=>m.squareMid===room.squareMid);
  const regular=all.filter(m=>m.squareMemberMid!=='only-sub');
  return (room.type===4?regular:id==='sub-0'?[...regular.slice(0,104),data.get('only-sub')]:regular.slice(0,5)).filter(m=>m.membershipState===2);
 };
 const leftRooms=new Set();
 const receipts=new Map();
 return {data,
 sendMessage:async({squareChatMid,text})=>{
  const message={id:'fake-'+Date.now(),from:members(squareChatMid)[0].squareMemberMid,to:squareChatMid,text,createdTime:Date.now(),contentType:'NONE'};
  receipts.set(squareChatMid,message);
  return {createdSquareMessage:{message}};
 },
 fetchSquareChatEvents:async({squareChatMid:id,syncToken})=>{
  if(syncToken)return {events:[]};
  const people=members(id),now=snapshotTime;
  const events=[]
  let seed=391,seq=0
  const rand=()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296)
  const pool=people.filter(m=>m.squareMemberMid!=='only-sub').slice(0,Math.min(137,Math.ceil(people.length*.72)))
  const midnight=Math.floor((now+28800000)/86400000)*86400000-28800000
  for(let day=0;day<185;day++){
   const volume=Math.round(74+26*Math.cos(day/4)+17*Math.sin(day/2)+rand()*46)
   for(let j=0;j<volume;j++){
    const hr=rand()<.18?Math.floor(rand()*24):Math.floor(8+rand()*9+rand()*7)
    const createdTime=midnight-day*86400000+(hr+rand())*3600000
    if(createdTime>now)continue
    const from=pool[Math.floor((rand()**1.6)*pool.length)].squareMemberMid
    const r=rand(),contentType=r<.56?'NONE':r<.82?'IMAGE':r<.93?'STICKER':'OTHER'
    events.push({payload:{receiveMessage:{squareChatMid:id,squareMessage:{message:{
      id:String(++seq),from,createdTime:Math.floor(createdTime),contentType
    }}}}})
   }
  }
  for(let i=0;i<12;i++)events.push({createdTime:now-(i*i%86+1)*86400000,payload:{
   notifiedLeaveSquareChat:{squareChatMid:id,squareMemberMid:'demo-former-'+i}}})
  let joined=0
  for(const m of people.slice(0,5))events.push({createdTime:now-(++joined*13)*86400000,payload:{
   notifiedJoinSquareChat:{squareChatMid:id,joinedMember:m}}});
  if(receipts.has(id))events.unshift({payload:{sendMessage:{squareChatMid:id,squareMessage:{message:receipts.get(id)}}}});
  return {events,syncToken:'demo-page'};
 },
 fetchMyEvents:async({continuationToken})=>({
  events:(continuationToken?chats.slice(9):chats.slice(0,11)).map(chat=>({payload:{notifiedCreateSquareChatMember:{chat}}})),
  continuationToken:continuationToken?null:'second',syncToken:'sync'}),
 getSquareChat:async({squareChatMid:id})=>({
  squareChat:chats.find(c=>c.squareChatMid===id),
  squareChatMember:{squareMemberMid:members(id)[0].squareMemberMid,squareChatMid:id,revision:1,membershipState:leftRooms.has(id)?2:1},
  squareChatStatus:{otherStatus:{memberCount:members(id).length}}}),
 leaveSquareChat:async({request:r})=>{
  if(!chats.some(c=>c.squareChatMid===r.squareChatMid&&c.type!==4)||r.squareChatMemberRevision!==1)throw Error('invalid')
  leftRooms.add(r.squareChatMid)
 },
 getSquareChatMembers:async({squareChatMid:id,continuationToken,limit})=>{
  const a=Number(continuationToken||0),b=a+limit,all=members(id);
  return {squareChatMembers:all.slice(a? a-1:0,b),continuationToken:b<all.length?String(b):null}
 },
 getJoinedSquares:async()=>({squares:groups}),
 leaveSquare:async({request})=>{
  const n=groups.findIndex(g=>g.mid===request.squareMid)
  if(n<0)throw Error('missing')
  groups.splice(n,1)
 },
 getSquare:async({squareMid:s})=>({square:groups.find(g=>g.mid===s),myMembership:data.get('test-'+s.slice(-1)+'-0000'),squareAuthority:{squareMid:s,removeSquareMember:2}}),
 searchSquareMembers:async({request:r})=>{
  const all=[...data.values()].filter(m=>m.squareMid===r.squareMid&&m.membershipState===2);
  const a=Number(r.continuationToken||0),b=a+r.limit;
  return {members:all.slice(a,b),totalCount:all.length,continuationToken:b<all.length?String(b):null}
 },
 getSquareMember:async({squareMemberMid:id})=>({squareMember:{...data.get(id)}}),
 updateSquareMember:async({request:r})=>{data.get(r.squareMember.squareMemberMid).membershipState=5}
 };
}
