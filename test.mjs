import {fake} from './fake.mjs';
import {groups,roster,run} from './batch.mjs';
import assert from 'node:assert/strict';
const api=fake(),noop=()=>{},dir=await groups(api,noop),gs=dir.items;
assert.deepEqual([dir.defaults,dir.roomPages,dir.message,gs.length],[9,2,'',20]);
assert.equal(new Set(gs.map(g=>g.mainChatId||g.id)).size,20);
const sub=await roster(api,gs[1],noop);
assert.deepEqual([sub.pageCount,sub.rows.size,sub.total,sub.g.canRemove],[2,105,105,true]);
assert.equal((await roster(api,gs[2],noop)).rows.size,5);
await assert.rejects(roster({...api,getSquareChat:async()=>({})},gs[1],noop),/MEMBERSHIP/);
await assert.rejects(roster({...api,getSquareChatMembers:async()=>({squareChatMembers:[],continuationToken:'repeat'})},gs[0],noop),/PAGE_ERROR/);
const fallback=await roster(api,{id:'demo0',name:'測試社群 A'},noop);
assert.equal(fallback.rows.size,216);
assert.equal((await roster(api,gs[0],noop)).rows.has('only-sub'),false);
const trial=async service=>run(service,sub,['only-sub'],new Set(),()=>false,noop,noop);
let rereads=0;
const forbidList=async()=>{rereads++;throw Error('unexpected roster fetch')};
const cached={...api,getSquareChatMembers:forbidList,searchSquareMembers:forbidList};
await assert.rejects(run(cached,{...sub,total:999},['only-sub'],new Set(),()=>false,noop,noop),/人數不符/);
assert.equal(await run(cached,sub,['only-sub'],new Set(),()=>true,noop,noop),'已停止');
const renamed={...cached,getSquareMember:async()=>({squareMember:{...api.data.get('only-sub'),displayName:'changed'}})};
await trial(renamed);
assert.equal(api.data.get('only-sub').membershipState,2);
for(const [method,stage] of [['getSquare','核對管理權限與聊天室'],['getSquareMember','核對社群成員']]){
 const message=await trial({...api,[method]:async()=>{throw {data:{errorCode:'FORBIDDEN'}}}});
 assert.ok(message.includes(stage)&&message.includes('FORBIDDEN'));
 assert.equal(api.data.get('only-sub').membershipState,2);
}
assert.equal(await trial(cached),'處理完成');
assert.equal(rereads,0);
{
const multi=fake();
let writes=0,checks=0,individual=0;
const result=await run({...multi,getSquareChatMembers:forbidList,searchSquareMembers:forbidList,
 getSquare:async args=>{checks++;return multi.getSquare(args)},
 getSquareMember:async args=>{individual++;return multi.getSquareMember(args)},
 updateSquareMember:async args=>{writes++;return multi.updateSquareMember(args)}
},sub,['only-sub','test-0-0002','test-0-0003'],new Set(),()=>false,noop,noop);
assert.equal(result,'處理完成');
assert.deepEqual({rereads,writes,checks,individual},{rereads:0,writes:3,checks:3,individual:6});
}
assert.equal(api.data.get('only-sub').membershipState,5);
console.log('PASS cached subgroup: 3 writes, 3 permission checks, 6 member reads, zero roster reads');
console.log('PASS 9 main + 11 children, paginated dedup, membership, loop guard, fallback');
const readOnly=await roster(api,gs.find(g=>g.id==='demo2'),noop);
assert.equal(readOnly.rows.size,12);
const blockedSub=await roster(api,gs.find(x=>x.parent==='demo2'),noop);
assert.equal(blockedSub.g.canRemove,false);
await assert.rejects(run(api,blockedSub,['test-2-0003'],new Set(),()=>false,noop,noop),/沒有移除權限/);
assert.equal(readOnly.g.canRemove,false);
await assert.rejects(run(api,readOnly,['test-2-0003'],new Set(),()=>false,noop,noop),/沒有移除權限/);
const list=await roster(api,gs[0],noop);
assert.equal(list.rows.size,215);
const ids=[...list.rows.keys()].slice(2,11),write=api.updateSquareMember;
let calls=[],out=[],attempted=new Set();
api.updateSquareMember=async r=>{calls.push(r.request.squareMember.squareMemberMid);await write(r)};
const go=(ids,stop=()=>false)=>run(api,list,ids,attempted,stop,r=>out.push(r),noop);
for(const bad of [[ids[0],ids[0]],['test-0-0000'],['test-0-0001'],['test-1-0003'],[]])await assert.rejects(go(bad));
assert.equal(calls.length,0);
await go(ids);assert.deepEqual(calls,ids);assert.equal(out.filter(r=>r.state==='已退出').length,9);
await assert.rejects(go(ids));
const more=[...list.rows.keys()].slice(12,20);
api.data.get(more[0]).role=2;api.data.get(more[1]).displayName='changed';api.data.get(more[2]).membershipState=4;
await go(more,()=>calls.length>9);assert.deepEqual(calls.slice(9),[more[3]]);
api.updateSquareMember=async()=>{calls.push('error');throw {data:{errorCode:'FORBIDDEN'}}};
assert.match(await go(more.slice(4)),/暫停/);assert.equal(calls.length,11);
api.data.get('test-0-0000').role=10;assert.match(await go(more.slice(5)),/暫停/);assert.equal(calls.length,11);
console.log('PASS 215 rows, 9 sequential removals, duplicate, self, role, rename, left, cross-group, stop, denied, loss of permission');

// A reported total is advisory. Only the final token ends the room scan.
let reads=0,checks=0;
const drift={...api,
 getSquareChat:async arg=>{
   const detail=await api.getSquareChat(arg);
   detail.squareChatStatus.otherStatus.memberCount=++checks===1?100:96;
   return detail;
 },
 getSquareChatMembers:async arg=>{reads++;return api.getSquareChatMembers(arg)},
 searchSquareMembers:async()=>assert.fail('wrong scope')
};
const driftRoom=await roster(drift,gs[0],noop);
assert.equal(reads,3);
assert.equal(checks,2);
assert.match(driftRoom.status,/筆數不符/);
const broken={...api,getSquareChatMembers:async arg=>{
 if(arg.continuationToken)throw Error('interrupted');
 return api.getSquareChatMembers(arg);
}};
await assert.rejects(roster(broken,gs[0],noop),/interrupted/);
console.log('PASS early count ignored, final count rechecked, partial pages rejected');

{
 const {leaveSelf,leaveDirectory}=await import('./leave.mjs')
 const {fake:make}=await import('./fake.mjs')
 const b=make(),rows=[{id:'demo0',name:'測試社群 A'},{id:'demo2',name:'無權限'},{parent:'demo2',id:'sub-2',name:'子群'}]
 const info=leaveDirectory(rows,()=>'-')
 assert.equal(info[1].children,1);assert.ok(info[2].token)
 assert.equal(await leaveSelf(b,rows[2]),'invalid')
 assert.equal(await leaveSelf(b,rows[0]),'owner')
 assert.equal(await leaveSelf(b,{...rows[1],name:'rename'}),'changed')
 assert.equal(await leaveSelf({...b,leaveSquare:async()=>{}},rows[1]),'accepted')
 assert.equal(await leaveSelf(b,rows[1]),'left')
 assert.equal(await leaveSelf(b,rows[1]),'changed')
 console.log('PASS own community exit checks parent, role, name and readback')
}

{
 const {inspectExit,leaveSelf,exitSelection,leaveDirectory}=await import('./leave.mjs')
 const room={id:'demo1',name:'solo'}
 const me={role:1,squareMid:room.id,squareMemberMid:'me',membershipState:2}
 let count=1,writes=0
 const api={getSquare:async()=>({square:{mid:room.id,name:room.name},myMembership:me,squareStatus:{memberCount:count}}),
  searchSquareMembers:async()=>({members:[me],totalCount:1}),
  leaveSquare:async()=>{writes++},getJoinedSquares:async()=>({squares:[]})}
 assert.equal(await inspectExit(api,room),'solo')
 assert.equal(await leaveSelf(api,room),'changed')
 count=2;assert.equal(await leaveSelf(api,room,'solo'),'owner')
 count=1;assert.equal(await leaveSelf(api,room,'solo',()=>true),'stopped')
 assert.equal(await leaveSelf({...api,searchSquareMembers:async()=>({members:[me],continuationToken:'more'})},room,'solo'),'count')
 assert.equal(writes,0);assert.equal(await leaveSelf(api,room,'solo'),'left');assert.equal(writes,1)
 const rooms=[room,{id:'x',parent:room.id}],entries=leaveDirectory(rooms,()=>'-'),token=entries[0].token
 assert.deepEqual(exitSelection(rooms,entries,[token]),[0])
 for(const bad of [[token,token],[null],['expired']])assert.deepEqual(exitSelection(rooms,entries,bad),[])
 console.log('PASS solo owner explicit approval, race, incomplete data, cancellation and scope')
}

{
 const {inspectExit,leaveSelf}=await import('./leave.mjs')
 const {fake:make}=await import('./fake.mjs')
 const b=make(),child={parent:'demo0',parentName:'測試社群 A',id:'sub-0',name:'子群 0'}
 let parentWrites=0,childWrites=0
 const original=b.leaveSquareChat
 b.leaveSquare=async()=>{parentWrites++}
 b.leaveSquareChat=async req=>{childWrites++;assert.deepEqual(req.request,{squareChatMid:'sub-0',squareChatMemberRevision:1,sayGoodbye:false});return original(req)}
 assert.equal(await inspectExit(b,child),'child')
 assert.equal(await leaveSelf(b,child,'ready'),'invalid')
 assert.equal(await leaveSelf(b,{...child,id:'main-demo0',name:child.parentName},'child'),'changed')
 assert.equal(await leaveSelf(b,{...child,parent:'demo1'},'child'),'changed')
 assert.equal(await leaveSelf(b,child,'child',()=>true),'stopped')
 assert.equal(childWrites,0)
 assert.equal(await leaveSelf(b,child,'child'),'left')
 assert.equal(await leaveSelf(b,child,'child'),'changed')
 assert.equal((await b.getSquareChat({squareChatMid:'sub-9'})).squareChatMember.membershipState,1)
 assert.equal(parentWrites,0);assert.equal(childWrites,1)
 console.log('PASS child-only exit with parent and sibling preserved, stale scope rejected')
}

{
 const {leaveSelf}=await import('./leave.mjs')
 const {fake}=await import('./fake.mjs')
 const b=fake(),room={parent:'demo0',parentName:'測試社群 A',id:'sub-0',name:'子群 0'}
 let writes=0
 const api={...b,leaveSquareChat:async()=>{writes++;throw Error('network')},
  getSquareChatMember:async({request})=>({squareChatMember:{...request,membershipState:'LEFT'}})}
 assert.equal(await leaveSelf(api,room,'child'),'left')
 assert.equal(writes,1)
 api.getSquareChatMember=async()=>{throw Error('not readable')}
 assert.equal(await leaveSelf(api,room,'child'),'unknown')
 assert.equal(writes,2)
 console.log('PASS delayed child readback, missing reply, no write retry')
}
