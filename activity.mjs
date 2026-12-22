import {History} from './history.mjs';
import {inspect,batchPacer} from './shared.mjs';


const validTime=(n,now)=>Number.isSafeInteger(n)&&n>1250000000000&&n<=now+60000;
export async function activity(api,list,report,stop,{limit=100,pace=batchPacer(),history,full=false}={}){
 const {g,rows}=list,room=g.parent?g.id:g.mainChatId;
 const check=()=>{if(stop())throw Error('LOAD_CANCELLED')};
 check();
 if(!room)throw Error('NO_ROOM');
 const {me}=await inspect(api,g,false,null,undefined,stop);
 if(me!==g.me)throw Error('MEMBERSHIP_NOT_AUTHORIZED');
 const now=Date.now()
 const store=history||new History(':memory:','test')
 try{
 const scan=store.begin(list,full)
 const tokens=new Set()
 let oldest=0,pages=0,skipped=0,token,reason
 while(true){
  check();
  await pace();check();
  const page=await api.fetchSquareChatEvents({squareChatMid:room,limit,...(pages?{direction:2,syncToken:token}:{})});
  check();pages++;
  if(!Array.isArray(page?.events))throw Error('FORMAT');
  if(!page.events.length){reason='已讀到空頁';break}
  for(const event of page.events){
   const a=event.payload||{},j=a.notifiedJoinSquareChat,l=a.notifiedLeaveSquareChat;
   const v=a.receiveMessage||a.sendMessage||j||l;
   if(!v)continue;
   if((v.squareChatMid&&v.squareChatMid!==room)||(v.squareMid&&v.squareMid!==(g.parent||g.id)))throw Error('FORMAT');
   if(j||l){
    const id=j?.joinedMember?.squareMemberMid||l?.squareMemberMid||l?.squareMember?.squareMemberMid;
    const t=Number(event.createdTime),key=j?'join':'leave';
    if(!id||!validTime(t,now)){skipped++;continue}
    const unique=key+':'+id+':'+t;
    scan.stage(unique,id,t,key)
    continue
   }
   const m=v.squareMessage?.message,t=Number(m?.createdTime);
   if(!m?.id||!validTime(t,now)){skipped++;continue}
   oldest=oldest?Math.min(oldest,t):t;
   const kind=({NONE:'text',0:'text',IMAGE:'image',1:'image',STICKER:'sticker',7:'sticker'})[String(m.contentType)]
   scan.stage('msg:'+String(m.id),m.from,t,typeof kind==='string'?kind:'other')
  }
  const earliest=oldest?' · 最早訊息 '+new Date(oldest+8*3600000).toISOString().slice(0,10)+'（台灣時間）':'';
  report((scan.prior&&!full?'增量更新':'完整讀取')+' · 第 '+pages+' 頁 · 已掃描 '+scan.count()+' 則訊息'+earliest);
  if(scan.reached()){reason='已銜接上次紀錄';break}
  token=page.syncToken;
  if(!token){reason='無後續游標';break}
  if(tokens.has(token)){reason='游標重複';break}
  tokens.add(token);
 }
 check();
 if(reason==='游標重複'&&history)throw Error('REPEATED_CURSOR')
 return scan.commit({now,pages,reason,skipped})
 }finally{
  store.db.exec('DELETE FROM incoming')
  if(!history)store.close()
 }
}
