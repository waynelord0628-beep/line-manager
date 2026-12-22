"""Account-scoped local outbox. Only unsent jobs retain the message body."""
import sqlite3
import time
import uuid

def millis():
    return time.time_ns()//1000000

class Outbox:
    def __init__(self,path,account):
        self.account=account
        self.db=sqlite3.connect(path,timeout=2)
        self.db.row_factory=sqlite3.Row
        self.db.execute('PRAGMA secure_delete=ON')
        self.db.execute("""CREATE TABLE IF NOT EXISTS announcements (
            key TEXT PRIMARY KEY, account TEXT, target TEXT, title TEXT,
            due INTEGER, body TEXT, status TEXT, changed INTEGER)""")
        self.db.execute("CREATE INDEX IF NOT EXISTS pending_time ON announcements(account,status,due)")
        self.db.execute("""CREATE TABLE IF NOT EXISTS diagnostics (
            account TEXT, job TEXT, category TEXT, stage TEXT, code TEXT, at INTEGER)""")
        self.db.execute("CREATE INDEX IF NOT EXISTS diag_job ON diagnostics(account,job)")
        self.db.commit()
    def add(self,target,title,due,body):
        if not target or not body.strip():raise ValueError()
        key=uuid.uuid4().hex
        with self.db:
            self.db.execute("INSERT INTO announcements VALUES(?,?,?,?,?,?,?,?)",
                (key,self.account,target,title,due,body,'pending',millis()))
        return key
    def add_batch(self,targets,due,body):
        if not targets or not all(targets) or not body.strip():raise ValueError()
        batch=uuid.uuid4().hex+'-'
        rows=[(batch+str(j),self.account,target,title,due+j*3000,body,'pending',millis())
              for j,(target,title) in enumerate(targets.items())]
        with self.db:
            self.db.executemany("INSERT INTO announcements VALUES(?,?,?,?,?,?,?,?)",rows)
        return rows[0][0]
    def cancel_batch(self,key):
        prefix=key.partition('-')[0]+'-'
        if not key.startswith(prefix):return 0
        with self.db:
            return self.db.execute("""UPDATE announcements SET body='',status='cancelled',changed=?
                WHERE account=? AND substr(key,1,?)=? AND status='pending'""",
                (millis(),self.account,len(prefix),prefix)).rowcount
    def records(self):
        return self.db.execute("""SELECT a.*,CASE
            WHEN a.status='unavailable' AND EXISTS(
                SELECT 1 FROM diagnostics d WHERE d.account=a.account AND d.job=a.key
                AND d.stage='members' AND d.code='GROUP_BOT') THEN 'skipped_bot'
            WHEN a.status='unavailable' AND EXISTS(
                SELECT 1 FROM diagnostics d WHERE d.account=a.account AND d.job=a.key
                AND d.stage='members') THEN 'skipped_check'
            WHEN a.status IN ('unknown','unavailable') AND EXISTS(
                SELECT 1 FROM diagnostics d WHERE d.account=a.account AND d.job=a.key
                AND d.stage IN ('send','prepare') AND d.code='E2EE_RETRY_PLAIN') THEN 'incompatible'
            WHEN a.status IN ('unknown','unavailable') AND EXISTS(
                SELECT 1 FROM diagnostics d WHERE d.account=a.account AND d.job=a.key
                AND d.stage='send' AND d.code='E2EE_GROUP_TOO_MANY_MEMBERS') THEN 'group_limit'
            WHEN a.status='accepted' AND instr(a.target,':')=0 THEN 'created'
            WHEN a.status='unknown' AND instr(a.target,':')=0 AND EXISTS(
                SELECT 1 FROM diagnostics d WHERE d.account=a.account AND d.job=a.key
                AND d.stage='check' AND d.code='NOT_FOUND') THEN 'created'
            ELSE a.status END AS display_status FROM announcements a WHERE a.account=?
            ORDER BY CASE status WHEN 'sending' THEN 0 WHEN 'pending' THEN 1 ELSE 2 END,
            CASE WHEN status='pending' THEN due ELSE -changed END""",(self.account,)).fetchall()
    def cancel(self,key):
        with self.db:
            return self.db.execute("""UPDATE announcements SET body='',status='cancelled',changed=?
                WHERE key=? AND account=? AND status='pending'""",(millis(),key,self.account)).rowcount
    def next(self,now):
        with self.db:
            self.db.execute("""UPDATE announcements SET body='',status='missed',changed=?
                WHERE account=? AND status='pending' AND due<?""",(now,self.account,now-60000))
            self.db.execute("""UPDATE announcements SET status='unknown',changed=?
                WHERE account=? AND status='sending' AND changed<?""",(now,self.account,now-90000))
            row=self.db.execute("""SELECT * FROM announcements WHERE account=? AND status='pending'
                AND due<=? ORDER BY due LIMIT 1""",(self.account,now)).fetchone()
            if row and self.db.execute("""UPDATE announcements SET status='sending',body='',changed=?
                WHERE key=? AND status='pending'""",(now,row['key'])).rowcount:
                return row
    def compact_group(self,target):
        if not target.startswith('groups:') or target.endswith(':large'):
            return False
        return bool(self.db.execute('''SELECT 1 FROM announcements a JOIN diagnostics d
            ON a.account=d.account AND a.key=d.job WHERE a.account=? AND a.target=?
            AND a.status IN ('unknown','unavailable') AND d.stage='send'
            AND d.code='E2EE_RETRY_PLAIN' LIMIT 1''',(self.account,target)).fetchone())
    def log_load(self,kind,code):
        with self.db:
            self.db.execute("INSERT INTO diagnostics VALUES(?,?,?,?,?,?)",(self.account,'',kind,'load',code,millis()))
    def diagnostics(self,key=None):
        if key is not None:
            return self.db.execute('SELECT * FROM diagnostics WHERE account=? AND job=? ORDER BY rowid',(self.account,key)).fetchall()
        return self.db.execute('SELECT * FROM diagnostics WHERE account=? ORDER BY rowid DESC LIMIT 200',(self.account,)).fetchall()
    def finish(self,key,status,trace=()):
        with self.db:
            row=self.db.execute("SELECT target FROM announcements WHERE key=? AND account=? AND status='sending'",(key,self.account)).fetchone()
            if not row:return
            kind=row['target'].partition(':')[0]
            if kind not in ('friends','groups'):kind='square'
            if not trace and status in ('unknown','invalid','unavailable','missed'):
                trace=[('dispatch',status.upper())]
            for stage,code in trace:
                self.db.execute('INSERT INTO diagnostics VALUES(?,?,?,?,?,?)',(self.account,key,kind,stage,code,millis()))
            self.db.execute("""UPDATE announcements SET status=?,changed=?
                WHERE key=? AND account=? AND status='sending'""",(status,millis(),key,self.account))
