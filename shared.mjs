const valid = v => typeof v === 'string' && v.trim().length > 0;
// Keep batches sequential and include response time in the start-to-start interval.
export function batchPacer(now = () => performance.now(), sleep = ms => new Promise(resolve => setTimeout(resolve, ms))) {
  let next = 0;
  let tail=Promise.resolve();
  return () => tail=tail.then(async () => {
    const remaining = next - now();
    if (remaining > 0) await sleep(remaining);
    next = now() + 200;
  });
}

async function pages(fetchPage, consume) {
  const seen = new Set();
  const pace = batchPacer();
  let token;
  do {
    await pace();
    const page = await fetchPage(token);
    await consume(page);
    token = page.continuationToken;
    if (token == null || token === '') break;
    if (!valid(token) || seen.has(token)) throw Error('PAGE_ERROR');
    seen.add(token);
  } while (true);
}

export async function joined(api) {
  const result = new Map();
  await pages(continuationToken => api.getJoinedSquares({limit:100, continuationToken}), page => {
    if (!Array.isArray(page.squares)) throw Error('FORMAT');
    for (const s of page.squares) {
      if (!valid(s.mid)) throw Error('FORMAT');
      result.set(s.mid, {id:s.mid, name:valid(s.name) ? s.name : ''});
    }
  });
  return [...result.values()];
}

// Follow LINEJS fetchJoinedSquareChats, with pagination. Retain only room metadata.
async function joinedRooms(api, parents, rooms, stats, report) {
  const known = new Map(parents.map(p=>[p.id,p]));
  const candidates = new Map();
  let syncToken;
  await pages(continuationToken => api.fetchMyEvents({limit:200, syncToken, continuationToken}), page => {
    if (!Array.isArray(page?.events)) throw Error('FORMAT');
    syncToken = page.syncToken;
    stats.roomPages++;
    for (const event of page.events) {
      const entry = event?.payload?.notifiedCreateSquareChatMember;
      if (!entry) continue;
      stats.receivedChats++;
      const chat = entry.chat;
      if (!chat || !known.has(chat.squareMid) || !valid(chat.squareChatMid)) continue;
      if (!['SQUARE_DEFAULT',4,'OPEN','SECRET',1,2].includes(chat.type) || ![undefined,0,'ALIVE'].includes(chat.state)) continue;
      const id = chat.squareChatMid;
      const member = entry.chatMember;
      if (member?.membershipState != null && !['JOINED',1].includes(member.membershipState)) continue;
      if (member?.squareChatMid != null && member.squareChatMid !== id) continue;
      const size = entry.chatStatus?.otherStatus?.memberCount;
      const hint = Number.isSafeInteger(size) && size>0 ? {sizeHint:size} : {};
      if(valid(member?.squareMemberMid)&&Number(entry.joinedAt)>0)
        hint.ownJoin={id:member.squareMemberMid,time:Number(entry.joinedAt)};
      if (['SQUARE_DEFAULT',4].includes(chat.type)) {
        const parent = known.get(chat.squareMid);
        if (parent.mainChatId && parent.mainChatId!==id) throw Error('FORMAT');
        if (!parent.mainChatId) stats.defaults++;
        parent.mainChatId = id;
        Object.assign(parent,hint);
        continue;
      }
      candidates.set(id,{id,name:valid(chat.name)?chat.name:id,parent:chat.squareMid,parentName:known.get(chat.squareMid).name,...hint});
    }
  });
  const memberships = new Map();
  const pace = batchPacer();
  stats.candidates = candidates.size;
  for (const room of candidates.values()) {
    report(`正在確認子群 ${stats.checked+1} / ${stats.candidates}`);
    await pace();
    try {
      await inspect(api,room,false,null,memberships);
      rooms.set(room.id,room);
    } catch(e) {
      const code=e?.data?.errorCode??e?.data?.code;
      if (e?.message !== 'MEMBERSHIP_NOT_AUTHORIZED' && !['NOT_FOUND','FORBIDDEN',403,404].includes(code)) throw e;
    }
    stats.checked++;
  }
}

export async function directory(api,report=()=>{}) {
  const parents = await joined(api);
  const rooms = new Map();
  let message = '';
  const stats = {roomPages:0,receivedChats:0,checked:0,defaults:0,candidates:0};
  try {
    await joinedRooms(api,parents,rooms,stats,report);
    if (stats.checked !== rooms.size || (parents.length && !stats.receivedChats))
      message = '部分聊天室未能確認加入狀態，清單可能不完整。';
  } catch(e) {
    message = '子群清單可能不完整：'+reason(e);
  }
  const items = [];
  for (const parent of parents) {
    items.push(parent);
    for (const [id, room] of rooms) {
      if (room.parent !== parent.id) continue;
      items.push({...room,parentName:parent.name});
      rooms.delete(id);
    }
  }
  for (const room of rooms.values()) items.push({...room,parentName:room.parent});
  return {items,message,...stats};
}

export function reason(e) {
  const code = e?.data?.errorCode ?? e?.data?.code ?? e?.data?.e?.code ?? e?.code;
  const msg = [code,e?.name,e?.message,e?.cause?.code].join(' ');
  if (/FORBIDDEN|NOT_AUTHORIZED|PERMISSION|ACCESS_DENIED|\b403\b/i.test(msg)) return '未獲授權';
  if (/RATE_LIMIT|TOO_MANY_REQUESTS|\b429\b/i.test(msg)) return '服務限制請求頻率';
  if (/ILLEGAL_ARGUMENT|\b400\b/i.test(msg)) return '服務不接受查詢參數';
  if (/AUTHENTICATION_FAILURE|\b401\b/i.test(msg)) return '登入驗證失敗';
  if (/NOT_IMPLEMENTED|\b501\b/i.test(msg)) return '服務未支援此查詢';
  if (/TRY_AGAIN_LATER|MAINTENANCE|\b50[035]\b/i.test(msg)) return '服務暫時無法使用';
  if (/TIMEOUT|TIMEDOUT|AbortError/i.test(msg)) return '等待回應逾時';
  if (/ECONNRESET|ENOTFOUND|fetch failed/i.test(msg)) return '網路連線中斷';
  if (/PAGE_ERROR|FORMAT/.test(msg)) return '回傳格式或分頁異常';
  if (/NOT_FOUND|\b404\b/.test(msg)) return '找不到服務或項目（404）';
  if (/PRECONDITION_FAILED|\b410\b/.test(msg)) return '尚未符合查詢條件（410）';
  if (/REVISION_MISMATCH|\b409\b/.test(msg)) return '資料版本不符（409）';
  if (code === 'UNKNOWN' || code === 0) return 'LINE 回傳未知錯誤';
  const http = /status=(\d{3})\b/.exec(String(e?.message));
  if (http) return '服務回應 HTTP '+http[1];
  if (e?.type === 'RequestError') return 'LINE 查詢失敗，未辨識服務代碼';
  if (e instanceof TypeError || e instanceof RangeError) return '元件處理清單失敗（'+e.name+'）';
  return '查詢中斷，請確認連線或服務相容性';
}

export async function inspect(api, square, includeMembers, progress, memberships, stop=()=>false) {
  function checkpoint(){if(stop())throw Error('LOAD_CANCELLED')}
  checkpoint();
  const started = performance.now();
  let pageCount = 0;
  const squareMid = square.parent || square.id;
  const roomId = square.parent ? square.id : square.mainChatId;
  const cached = square.parent && memberships?.get(squareMid);
  const details = cached ? null : await api.getSquare({squareMid});
  const me = cached || details.myMembership;
  if (details && (details.square?.mid!==squareMid || details.square.name!==(square.parentName??square.name)))
    throw Error('MEMBERSHIP_NOT_AUTHORIZED');
  if (!me || me.squareMid !== squareMid || !valid(me.squareMemberMid) ||
      !['JOINED',2].includes(me.membershipState)) throw Error('MEMBERSHIP_NOT_AUTHORIZED');
  memberships?.set(squareMid, {squareMid, squareMemberMid:me.squareMemberMid,
    membershipState:me.membershipState, displayName:me.displayName});
  const communitySize = details?.squareStatus?.memberCount;
  let expected = 0;
  async function roomCount() {
    checkpoint();
    const {squareChat, squareChatMember, squareChatStatus} = await api.getSquareChat({squareChatMid:roomId});
    if (squareChat?.squareMid !== squareMid || squareChat.squareChatMid !== roomId ||
        ![undefined,0,'ALIVE'].includes(squareChat.state) ||
        (squareChat.type!=null && !(square.parent?['OPEN','SECRET',1,2]:['SQUARE_DEFAULT',4]).includes(squareChat.type)) ||
        squareChatMember?.squareMemberMid !== me.squareMemberMid ||
        (squareChatMember.squareChatMid != null && squareChatMember.squareChatMid !== roomId) ||
        !['JOINED',1].includes(squareChatMember.membershipState)) throw Error('MEMBERSHIP_NOT_AUTHORIZED');
    return squareChatStatus?.otherStatus?.memberCount ?? 0;
  }
  if (roomId) expected = await roomCount();
  const rows = new Map();
  function add(m) {
    if (!valid(m?.squareMemberMid) || m.squareMid !== squareMid || (roomId && m.squareChatMid!=null && m.squareChatMid!==roomId)) throw Error('FORMAT');
    const id = m.squareMemberMid;
    const self=id===me.squareMemberMid;
    const role=self?'本人':['ADMIN',1].includes(m.role)?'管理員':['CO_ADMIN',2].includes(m.role)?'共同管理員':
      ['MEMBER',10].includes(m.role)&&['JOINED',2].includes(m.membershipState)&&valid(m.displayName)?'一般成員':'無法核對';
    const name=valid(m.displayName)?m.displayName:'未命名';
    const old=rows.get(id);
    if (old && !self && (old.role!==role || old.name!==name)) throw Error('FORMAT');
    if (!old) rows.set(id,{id,name,role,allowed:role==='一般成員'});
  }
  add(me);
  let status = '僅查詢本人';
  if (includeMembers) {
    let received = 0;
    {
      const fetchPage = roomId
        ? continuationToken => api.getSquareChatMembers({squareChatMid:roomId,limit:100,continuationToken})
        : continuationToken => api.searchSquareMembers({request:{
        squareMid, searchOption:{membershipState:'JOINED',includingMe:true},limit:100,continuationToken
      }});
      await pages(token=>{checkpoint();return fetchPage(token)}, page => {
        checkpoint();
        const members = roomId ? page.squareChatMembers : page.members;
        if (!Array.isArray(members)) throw Error('FORMAT');
        // Large community searches have returned 10001 even with more pages.
        // Never stop on a count. Use the pagination token for completion.
        if (!roomId) {
          const total = Number.isInteger(communitySize) && communitySize > 0 && communitySize!==10001 ? communitySize : page.totalCount;
          expected = Number.isInteger(total) && total > 0 && total !== 10001 ? total : 0;
        }
        for (const m of members) add(m);
        pageCount++;
        received += members.length;
        progress(rows.size, expected >= rows.size ? expected : 0);
      });
      checkpoint();
      const initial = expected;
      if (roomId && received && initial && rows.size !== initial) {
        const latest = await roomCount();
        if (Number.isInteger(latest) && latest > 0) expected = latest;
      }
      status = !received ? '清單未回傳成員，僅顯示本人' :
        !expected ? '可見成員，完整性未確認' :
        expected !== initial ? '人數變動 '+initial+' → '+expected+'，'+(rows.size === expected ? '符合最新回報' : '筆數不符') :
        rows.size === expected ? '筆數符合服務回報' : '筆數不符，服務回報 '+expected+' 筆';
    }
  }
  return {square,status,expected,pageCount,rows,me:me.squareMemberMid,
    authority:details?.squareAuthority,role:me.role,elapsedMs:Math.round(performance.now()-started)};
}

export function removalError(e){
 const data=e?.data;
 const square=data?.errorCode??data?.e?.errorCode??e?.errorCode;
 const raw=square??data?.code??data?.e?.code??e?.code;
 const code=/^(?:[A-Z][A-Z_0-9]{1,45}|\d{1,6})$/.test(String(raw))?String(raw):'';
 const http=Number(e?.response?.status??e?.status??data?.status??String(e?.message).match(/\b(?:status[=:\s]+|HTTP\s+)(\d{3})\b/i)?.[1]);
 const status=Number.isInteger(http)&&http>=100&&http<=599?' HTTP '+http:'';
 const label=code?'（'+(square!=null?'社群錯誤碼 ':'')+code+'）':'';
 const summary=code?reason({code}):status?'HTTP 回應異常':'未取得結構化錯誤碼';
 const hint=String(data?.reason??data?.e?.reason??'');
 const fields=['updatedAttrs','members','squareMid','squareMemberMid','membershipState','revision'].filter(key=>new RegExp('\\b'+key+'\\b','i').test(hint));
 return '移除操作回報'+summary.replace('查詢參數','移除參數')+label+status+'。'+(fields.length?'原因提及 '+fields.join('、')+'。':'');
}
