// Direct, user-initiated QR login. Credentials remain inside this process.
// Organizer reads recent timestamps only on explicit user request.
import { loginWithQR } from '@evex-dev/linejs';
import QRCode from 'qrcode';
import { createInterface } from 'node:readline';
import { execFile } from 'node:child_process';
import { join } from 'node:path';

const emit = (event) => process.stdout.write(JSON.stringify(event) + '\n');
// Library diagnostics may contain session details: never forward them to disk/UI.
console.log = console.info = console.warn = console.error = () => {};
const nativeFetch = globalThis.fetch;
async function lineFetch(input, options) {
  const url = new URL(typeof input === 'string' || input instanceof URL ? input : input.url);
  if (url.protocol !== 'https:' || !/(^|\.)(line-apps\.com|line\.naver\.jp|line\.me|line-scdn\.net|linecorp\.com)$/.test(url.hostname)) {
    throw new Error('NON_LINE_ENDPOINT_BLOCKED');
  }
  return nativeFetch(input, { ...options, redirect: 'error' });
}
let client;
let active = false;
let lastLogin = 0;

function safeError(error) {
  // Do not serialize error objects, URLs, tokens, headers, or request bodies.
  const code = typeof error?.code === 'number' ? `（代碼 ${error.code}）` : '';
  if(error?.message==='LOGIN_COOLDOWN') return '剛剛已請求登入碼，請等滿 60 秒後再按「開啟 LINE」。';
  if(error?.message==='NOT_LOGGED_IN') return 'LINE 尚未登入，請先掃碼並在手機確認。';
  if(error?.message==='NON_LINE_ENDPOINT_BLOCKED') return '登入元件要求非 LINE 網址，已停止連線；請聯絡工具提供者。';
  if(/fetch failed|network|ENOTFOUND|ECONNRESET|ECONNREFUSED/i.test(String(error?.message)+' '+String(error?.cause?.code)))
    return '無法連接 LINE 伺服器'+ (/^[A-Z0-9_]{1,60}$/.test(error?.cause?.code||'') ? '（'+error.cause.code+'）' : '')+'，請確認網路後手動重試。';
  if (/\bstatus[=: ]+404\b/i.test(String(error?.message))) return 'LINE 服務回傳 404，請稍後再試或聯絡工具提供者更新連線元件。';
  const timeout = /time.?out|abort/i.test(String(error?.name) + String(error?.message));
  return timeout ? '等待登入或伺服器回應逾時，請稍後手動重試。' : `LINE 直接登入未完成${code}，目前無法確定原因。請稍後手動重試。`;
}

async function login() {
  if (client) { emit({type:'ready',name:client.base.profile?.displayName || '已登入'}); return; }
  if (Date.now() - lastLogin < 60000) throw new Error('LOGIN_COOLDOWN');
  lastLogin = Date.now();
  emit({type:'status',message:'向 LINE 請求一次性登入 QR Code…'});
  // Windows Schannel builds/fetches intermediate chains that Node may not yet
  // have cached. No account data is sent; TLS validation remains enabled.
  if(process.platform==='win32') {
    await new Promise(resolve=>execFile(join(process.env.SystemRoot||'C:\\Windows','System32','curl.exe'),
      ['--head','--silent','--output','NUL','--max-time','12','--proto','=https','https://legy.line-apps.com'],
      {windowsHide:true,timeout:15000},()=>resolve()));
  }
  client = await loginWithQR({
    async onReceiveQRUrl(url) {
      const parsed = new URL(url);
      if (!['line:', 'https:'].includes(parsed.protocol)) throw new Error('INVALID_QR_URL');
      const image = await QRCode.toDataURL(url, {width:280,margin:3,errorCorrectionLevel:'M'});
      if (process.argv.includes('--probe')) {
        emit({type:'probe',qrGenerated:true,scheme:parsed.protocol});
        setTimeout(()=>process.exit(0),250);
        return;
      }
      emit({type:'qr',image:image.split(',')[1]});
    },
    onPincodeRequest(pin) {
      emit({type:'pin',pin:String(pin)});
    }
  // Use HTTPS Talk RPC directly: the extra LEGY /enc gateway currently returns 404.
  // TLS certificate validation and the LINE-domain allowlist remain enabled.
  }, {device:'ANDROIDSECONDARY',fetch:lineFetch,legy:{encrypted:false}});
  emit({type:'ready',name:client.base.profile?.displayName || '已登入'});
}

import {groups,roster,run,explain,scope,community,membership} from './batch.mjs';
import {identity,destination,publish,audience,publishDirect,fault} from './announce.mjs';
import {personal,demoBase} from './personal.mjs';
let manage=null,ownBase;
import {leaveDirectory,leaveSelf,inspectExit,exitSelection} from './leave.mjs'
let entries=[],leaving=false,exitPlan=null,exitCounter=0
let account=null,posting=false;
function sendRooms(message,previous=null,exitResults=[]){
 exitPlan=null
 entries=leaveDirectory(options,scope)
 const items=entries.map(g=>`【${g.kind}】${g.sub?g.parent+' › ':''}${g.name}  ·  ${g.tag}`)
 const sub=entries.filter(g=>g.sub).length,main=options.filter(g=>!g.parent&&g.mainChatId).length
 emit({type:'groups',items,entries,previous,exitResults,afterLeave:!!previous,account,targets:options.map(destination),count:options.length,main,sub,
   community:options.length-sub-main,message})
}
const handled=new Set();
import {activity} from './activity.mjs';
import {overview} from './overview.mjs';
import {openHistory,roomOf} from './history.mjs';
let history
function database(){
 if(!history)history=openHistory(client?.base?.profile?.mid,process.argv.includes('--demo'))
 return history
}
import {fake} from './fake.mjs';
let api,options=[],stopped=false,version=0;
// The directory is immutable within a login. Each index has its own roster version.
const cache=new Map(),attempted=new Map();
const report=message=>emit({type:'status',message});
const input=createInterface({input:process.stdin});
input.on('close',()=>process.exit(0));
input.on('line',async line=>{
 const job=JSON.parse(line);
 const {op,index,ids,v,auto,full,start,end,ticket}=job;
 if(op==='audience'){
  const reply=(items,error)=>emit({type:'audience',ticket,items,error,kind:job.kind})
  try{
   const rows=await audience(ownBase,job.kind)
   reply(rows.map(({title,target,mid})=>({title,target,mid})))
  }catch(e){reply(null,fault(e))}
  return
 }
 if(op==='announce'){
  const trace=[]
  const diagnostic=(stage,code)=>trace.push([stage,code])
  const reply=status=>emit({type:'delivery',key:job.key,status,trace});
  if(leaving||!account||account!==job.account||!job.key||handled.has(job.key)||posting||!Number.isInteger(index)){
   reply('invalid');return;
  }
  posting=true;handled.add(job.key);
  try{reply(index===-1?await publishDirect(ownBase,job,Date.now,diagnostic):await publish(api,options[index],job,{report:diagnostic}))}
  catch(e){diagnostic('dispatch',fault(e));reply('unknown')}
  finally{posting=false}
  return;
 }
 if(op==='stop'){stopped=true;return}
 if(op==='visibility'){
  const list=cache.get(index)
  let fullPmid=false,canRemove=false
  if(list&&list.v===v)try{
   const status=await membership(api,list.g)
   if(status.me===list.g.me){fullPmid=status.fullPmid;canRemove=status.canRemove}
  }catch{}
  emit({type:'visibility',index,v,ticket,fullPmid,canRemove})
  return
 }
 if(op==='overview'){
  let data=null
  try{
   const list=cache.get(index)
   if(list&&list.v===v&&history)data=overview(history,list,start,end)
  }catch{}
  emit({type:'overview',index,v,ticket,data})
  return
 }
 if(active){if(op==='leaveSelf'||op==='leavePlan')emit({type:'leaveResult',status:'invalid'});return}
 active=true;
 try{
  if(op==='login'){
   if(process.argv.includes('--demo'))api=fake();
   else {await login();api=client.base.square}
   ownBase=process.argv.includes('--demo')?demoBase():client.base;
   manage=personal(ownBase);
   const dir=await groups(api,report);
   history?.close();history=null;
   cache.clear();attempted.clear();options=dir.items;
   const mid=client?.base?.profile?.mid;
   account=process.argv.includes('--demo')?'demo':mid?identity('account',mid):null;
   sendRooms(dir.message)
  }else if(op==='leavePlan'||op==='leaveSelf'){
   const plan=exitPlan
   exitPlan=null
   const ids=exitSelection(options,entries,job.tokens)
   const execute=op==='leaveSelf'
   if(!ids.length||posting||!account||job.account!==account||
      (execute&&(!plan||job.confirmation!==plan.confirmation||ids.join(',')!==plan.ids.join(',')||
       (plan.solo&&!job.acceptSolo)))){
    emit({type:'leaveResult',status:'invalid'});return
   }
   leaving=true;stopped=false
   const results=[]
   try{
    const removed=new Set(),removedChats=new Set()
    const parents=new Set(ids.filter(i=>!options[i].parent).map(i=>options[i].id))
    for(const [n,i] of ids.entries()){
     if(n)await new Promise(resolve=>setTimeout(resolve,execute?900:200))
     if(stopped)break
     const item=options[i]
     emit({type:'leaveProgress',index:i,done:n,total:ids.length,execute})
     const status=item.parent&&parents.has(item.parent)?'covered':execute?await leaveSelf(api,item,plan.states.get(i),()=>stopped):await inspectExit(api,item)
     results.push({index:i,status})
     if(status==='left')(item.parent?removedChats:removed).add(item.id)
     if(['accepted','unknown'].includes(status))item.exitUnknown=true
    }
    if(!execute){
     const states=new Map(results.filter(x=>['solo','ready','child'].includes(x.status)).map(x=>[x.index,x.status]))
     if(!stopped&&states.size)exitPlan={states,ids:[...states.keys()],confirmation:identity('exit',String(++exitCounter),...job.tokens),solo:results.some(r=>r.status==='solo')}
     emit({type:'leavePlan',results,stopped,confirmation:exitPlan?.confirmation});return
    }
    for(const i of ids.slice(results.length))results.push({index:i,status:'stopped'})
    const keep=options.map((_,i)=>i).filter(i=>!removed.has(community(options[i]))&&!removedChats.has(options[i].id))
    const oldCache=new Map(cache)
    options=keep.map(i=>options[i]);cache.clear()
    keep.forEach((old,i)=>{if(oldCache.has(old))cache.set(i,oldCache.get(old))})
    for(const id of removed)attempted.delete(id)
    sendRooms('已確認退出 '+removed.size+' 個社群、'+removedChats.size+' 個子群。',keep,results)
   }finally{leaving=false}
  }else if(op==='personal'){
   stopped=false;
   const reply=data=>emit({type:'personal',...data});
   try{
    await manage(job,reply,()=>stopped);
    reply({done:true,stopped});
   }catch{reply({done:true,error:true})}
  }else if(op==='load'&&Number.isInteger(index)&&options[index]){
   stopped=false;
   const g=options[index];
   const list=await roster(api,g,report,()=>stopped);
   if(auto&&!stopped&&(!list.total||list.rows.size!==list.total||list.status.includes('僅顯示本人'))){
    emit({type:'error',message:'同步筆數無法確認，未覆蓋原名單。'});return;
   }
   if(stopped){emit({type:'cancelled'});return}
   if(!attempted.has(community(g)))attempted.set(community(g),new Set());
   for(const row of list.rows.values())if(attempted.get(community(g)).has(row.id)){row.allowed=false;row.role='已送出過'}
   list.v=++version;
   cache.set(index,list);
   let snapshot=null,warning=''
   if(roomOf(list.g)){
    try{snapshot=database().read(list)}
    catch{warning='本機統計暫時無法讀取，請確認帳號與資料夾權限。'}
   }
   emit({type:'rows',snapshot,warning,scope:scope(g),status:list.status,pages:list.pageCount,v:list.v,canRemove:list.g.canRemove,fullPmid:list.g.fullPmid,rows:[...list.rows.values()],total:list.total});
  }else if(op==='activity'&&cache.has(index)&&cache.get(index).v===v){
   stopped=false;
   try{
    const data=await activity(api,cache.get(index),report,()=>stopped,{history:database(),full:full===true});
    emit({type:'activity',index,v,data});
   }catch(e){
    emit({type:'analysisError',message:stopped?'已停止分析，未變更本機統計。':({
     CACHE_CHANGED:'另一個版本已更新統計，請更新名單後重試。',
     NO_PROFILE:'無法核對帳號，未存取本機統計。',
     REPEATED_CURSOR:'游標重複，請稍後完整回查。上次結果已保留。',
     EMPTY_REFRESH:'未取得可用紀錄，上次結果已保留。'
    })[e.message]||'分析未完成，請檢查網路、聊天室權限及本機儲存空間。'});
   }
  }else if(op==='run'&&cache.has(index)&&cache.get(index).v===v){
   stopped=false;
   const current=cache.get(index);
   const message=await run(api,current,ids,attempted.get(community(current.g)),()=>stopped,r=>emit({type:'result',...r}));
   const locked=ids.filter(id=>attempted.get(community(current.g)).has(id));
   const related=[];
   for(const [key,other] of cache){
    if(key===index||community(other.g)!==community(current.g))continue;
    related.push(key);
    for(const id of locked)if(other.rows.has(id))other.rows.get(id).allowed=false;
   }
   emit({type:'done',message,locked,related});
  }else emit({type:'error',message:'請重新載入成員。'});
 }catch(e){
   if(e?.message==='LOAD_CANCELLED')emit({type:'cancelled'});
   else emit({type:'error',message:api?explain(e):safeError(e)});
 }
 finally{active=false}
});
