import tempfile
from pathlib import Path
from outbox import Outbox
with tempfile.TemporaryDirectory() as tmp:
    path=Path(tmp)/'test.sqlite'
    a=Outbox(path,'owner')
    key=a.add('target','room',100000,'testing')
    a.db.close()
    b=Outbox(path,'second');c=Outbox(path,'owner');d=Outbox(path,'owner')
    assert not b.records() and not b.next(100000) and not b.cancel(key)
    assert not c.next(99999)
    assert c.next(100000)['key']==key and not d.next(100001)
    assert not d.cancel(key)
    assert not d.next(200000)
    assert d.records()[0]['status']=='unknown'
    c.add('target','room',1,'old');assert not c.next(100000)
    assert any(x['status']=='missed' for x in c.records())
    key=c.add('target','room',100001,'cancel')
    assert d.cancel(key) and not c.next(100001)
    assert all(not row['body'] for row in c.records())
    for box in (b,c,d):box.db.close()
print('PASS restart, account isolation, single claim, missed, cancelled and unknown')

with tempfile.TemporaryDirectory() as tmp:
    path=Path(tmp)/'diag.sqlite'
    c=Outbox(path,'A');k=c.add('groups:x','private title',2000,'secret text')
    c.next(2001);c.finish(k,'unknown',[('send','NETWORK'),('check','NOT_FOUND')])
    c.log_load('friends','EXCEPTION')
    assert [r['code'] for r in c.diagnostics(k)]==['NETWORK','NOT_FOUND']
    other=Outbox(path,'B');assert len(c.diagnostics())==3 and not other.diagnostics();other.db.close()
    assert 'private title' not in str([dict(r) for r in c.diagnostics()])
    c.db.close()
print('PASS account scoped diagnostics')

with tempfile.TemporaryDirectory() as tmp:
    c=Outbox(Path(tmp)/'history.sqlite','demo')
    for i,(target,stage,code,expected) in enumerate([
        ('groups:demo','send','E2EE_GROUP_TOO_MANY_MEMBERS','group_limit'),
        ('square','check','NOT_FOUND','created'),
        ('friends:demo','check','NOT_FOUND','unknown')]):
        k=c.add(target,'demo',100+i,'test');c.next(100+i)
        c.finish(k,'unknown',[(stage,code)])
        r=next(x for x in c.records() if x['key']==k)
        assert r['display_status']==expected and r['status']=='unknown'
    c.db.close()
print('PASS historical display status, original records intact')

with tempfile.TemporaryDirectory() as tmp:
    p=Path(tmp)/'test.sqlite'
    a=Outbox(p,'alice');b=Outbox(p,'bob')
    t='groups:123:456'
    assert not a.compact_group(t)
    k=a.add(t,'demo',1,'test');a.next(1)
    a.finish(k,'unknown',[('send','E2EE_RETRY_PLAIN')])
    assert a.compact_group(t) and not b.compact_group(t)
    assert not a.compact_group(t+'x') and not a.compact_group(t+':large')
    assert not a.next(2)
    a.db.close();b.db.close()
print('PASS transport scoped to same account and group, no requeue')

with tempfile.TemporaryDirectory() as tmp:
    a=Outbox(Path(tmp)/'mixed.sqlite','owner')
    a.add_batch({'groups:g27':'small','groups:g50':'unknown','groups:g90:large':'large','friends:a':'friend','square':'square'},5000,'offline')
    for i,code in enumerate(['GROUP_BOT','MEMBERS_INCOMPLETE',None,None,None]):
        r=a.next(5000+3000*i)
        assert r['title']==['small','unknown','large','friend','square'][i]
        a.finish(r['key'],'unavailable' if code else 'verified',[['members',code]] if code else [])
    assert not a.next(30000)
    assert {r['title']:r['display_status'] for r in a.records()}==dict(small='skipped_bot',unknown='skipped_check',large='verified',friend='verified',square='verified')
    a.db.close()
print('PASS skip only current recipient and retain reason')
