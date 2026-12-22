import test_updates
from light import *
import time
from PySide6.QtTest import QTest
app=QApplication([]);app.setStyle('Fusion');app.setStyleSheet(CSS)
w=Window(True);w.show()
def until(fn):
    end=time.monotonic()+18
    while not fn():
        QTest.qWait(30)
        if time.monotonic()>end:raise TimeoutError(w.status.text())
def dialog():
    d=app.activeModalWidget()
    if d.findChild(QPlainTextEdit):
        d.findChild(QPlainTextEdit).setPlainText('\n'.join(list(w.rows)[2:11]+['本人','模擬成員 3','test-0-0002']))
    buttons=[b for b in d.findChildren(QPushButton) if f'{len(w.picked) if not d.findChild(QPlainTextEdit) else 9} 人' in b.text() and b.isEnabled()]
    if len(buttons)==1:buttons[0].click()
    else:d.reject()
try:
    until(lambda:w.box.count()==20)
    assert w.announce.isEnabled() and w.personal.isEnabled()
    w.sidebar.buttons['user'].click()
    o=w.organizer;until(lambda:not o.running)
    def check_mid(prefix):
        assert o.isVisible() and not w.work.isVisible()
        mid=o.table.m.index(0,2).data()
        assert len(mid)==33 and mid.startswith(prefix) and mid[-6:]==o.table.m.index(0,3).data()
        for q in (mid,mid[-6:]):
            o.query.setText(q);assert len(o.visible)==1
        o.query.clear()
    check_mid('u')
    assert len(o.rows)==16
    def pick(j):
        o.table.clicked.emit(o.table.m.index(j,0))
    def authorize():
        modal=app.activeModalWidget()
        assert len(modal.findChild(Grid).m.index(0,1).data())==33
        modal.findChild(QCheckBox).setChecked(True)
        modal.accept()
    def check_footer(chosen):
        assert o.back.isVisible() and not o.members.isVisible() and not o.halt.isVisible()
        assert all(b.isVisible()==chosen for b in [o.copy_button,o.block,o.apply,o.clear,o.recent])
        assert o.block.isEnabled()==o.apply.isEnabled()==chosen
    check_footer(False)
    pick(0);check_footer(True)
    pick(0);check_footer(False)
    pick(0);assert o.block.isEnabled() and o.apply.isEnabled()
    o.clear.click();assert not o.block.isEnabled() and not o.apply.isEnabled()
    check_footer(False)
    pick(0);pick(11);check_footer(True)
    o.recent.click();until(lambda:not o.running)
    o.mode.setCurrentIndex(3);assert len(o.visible)==1 and len(o.selected)==2
    QTimer.singleShot(50,lambda:app.activeModalWidget().reject())
    o.apply.click();assert not o.running and len(o.selected)==2
    o.clear.click();pick(0)
    QTimer.singleShot(50,authorize);o.apply.click();until(lambda:not o.running)
    assert not o.selected and any(r.get('result')=='已刪除' for r in o.rows.values())
    assert not o.block.isEnabled() and not o.apply.isEnabled()
    o.mode.setCurrentIndex(0)
    pick(next(j for j,k in enumerate(o.visible) if o.rows[k]['enabled']))
    assert o.block.isEnabled() and o.apply.isEnabled()
    QTimer.singleShot(50,authorize);o.block.click();until(lambda:not o.running)
    assert any(r.get('result')=='已封鎖' for r in o.rows.values())
    assert not o.selected and not o.block.isEnabled() and not o.apply.isEnabled()
    check_footer(False)
    print('PASS friends: back only, selection, last deselection, clear, block and delete, reset')
    w.sidebar.buttons['groups'].click();until(lambda:not o.running);check_mid('c')
    assert o.back.isVisible() and all(b.isHidden() for b in [o.copy_button,o.apply,o.block,o.members,o.clear,o.recent])
    assert o.apply.text()=='退出群組'
    pick(3);o.members.click();until(lambda:not o.running)
    assert o.kind=='members' and len(o.rows)==4 and not o.apply.isVisible() and o.table.isColumnHidden(0)
    assert o.table.isColumnHidden(2) and all('mid' not in r for r in o.rows.values())
    o.query.setText('u'+'1'.zfill(32));assert not o.visible
    o.query.setText('000001');assert len(o.visible)==1
    o.table.selectRow(0);o.table.copy_rows()
    assert app.clipboard().text()=='測試好友 1\t000001',repr(app.clipboard().text())
    o.table.copy_rows(3);assert app.clipboard().text()=='000001'
    o.query.setText('測試好友');assert len(o.visible)==4
    print('PASS public group members: suffix only, full search rejected, row and field copy')
    assert all(not r['enabled'] for r in o.rows.values())
    o.back.click();assert o.kind=='groups' and not o.selected
    o.mode.setCurrentIndex(5);assert len(o.visible)==4
    pick(1);pick(2);QTimer.singleShot(50,authorize);o.apply.click();until(lambda:not o.running)
    assert sum(r.get('result')=='已退出' for r in o.rows.values())==2
    w.sidebar.buttons['user'].click();assert len(o.rows)==16 and not o.running
    w.sidebar.buttons['people'].click()
    assert not o.isVisible() and w.work.isVisible()
    print('PASS public organizer Qt filtering, cancellation, delete and batch self leave')
    panel=Announcements(w);w.panel=panel;panel.show()
    assert panel.choices.count()==20 and not panel.submit.isEnabled()
    def preview(index,seconds):
        if not panel.chosen:panel.choices.item(index).setCheckState(Qt.Checked)
        panel.body.setPlainText('測試公告')
        panel.later.setChecked(seconds>0)
        panel.when.setDateTime(QDateTime.currentDateTimeUtc().toTimeZone(TAIPEI).addSecs(seconds))
        QTimer.singleShot(60,lambda:app.activeModalWidget().accept())
        panel.submit.click()
    preview(0,0)
    until(lambda:not w.inflight)
    assert w.outbox.records()[0]['status']=='verified'
    receipt=w.outbox.records()[0]
    with w.outbox.db:
        w.outbox.db.execute("INSERT INTO diagnostics VALUES(?,?,?,?,?,?)",
            (w.outbox.account,receipt['key'],'groups','receipt','NO_TARGET',millis()))
    panel.refresh(receipt['key'])
    assert panel.detail.toPlainText().splitlines()==[receipt['title'],DELIVERY['verified']]
    assert 'NO_TARGET' in diagnostic_line(w.outbox.diagnostics(receipt['key'])[0])
    def inspect_scope():
        from PySide6.QtWidgets import QComboBox,QPlainTextEdit
        dialog=app.activeModalWidget()
        scope=dialog.findChild(QComboBox)
        log=dialog.findChild(QPlainTextEdit)
        views.append(log.toPlainText())
        scope.setCurrentIndex(1)
        views.append(log.toPlainText())
        dialog.accept()
    views=[]
    w.outbox.log_load('groups','EXCEPTION')
    QTimer.singleShot(80,inspect_scope)
    panel.errors()
    assert receipt['title'] in views[0] and 'EXCEPTION' not in views[0]
    assert 'EXCEPTION' in views[1] and receipt['title'] in views[1]
    print('PASS selected announcement and all diagnostics separated')
    print('PASS verified receipt diagnostics retained only in log')
    preview(1,120)
    from unittest.mock import patch
    with patch.object(QMessageBox,'information') as notice:
        w.updates.info=('v1.2.0',);w.updates.path=Path('demo.exe')
        w.updates.clicked()
        assert notice.call_args.args[1]=='公告排程'
        w.updates.info=w.updates.path=None
    panel.cancel.click()
    assert any(r['status']=='cancelled' for r in w.outbox.records())
    preview(1,3)
    until(lambda:sum(r['status']=='verified' for r in w.outbox.records())==2)
    assert any(r['status']=='verified' and r['target']==w.targets[1] for r in w.outbox.records())
    for i in (1,2):
        panel.tabs[i].click()
        until(lambda:panel.category in panel.catalog and panel.choices.count()>0)
        assert not panel.chosen and not panel.submit.isEnabled()
        preview(0,0)
        until(lambda:not w.inflight)
        assert any(r['status']=='accepted' and r['target'].startswith('groups:' if i==1 else 'friends:') for r in w.outbox.records())
    for channel in (0,1,2):
        panel.tabs[channel].click()
        until(lambda:panel.category in panel.catalog and panel.choices.count()>0)
        panel.choices.item(0).setCheckState(Qt.Checked)
    assert len(panel.chosen)==3
    panel.choices.item(1).setCheckState(Qt.Checked)
    assert len(panel.chosen)==4 and panel.summary.count()==4
    panel.search.setText(panel.choices.item(1).data(Qt.UserRole+1))
    assert len(panel.shown)==1 and len(panel.chosen)==4
    panel.body.setPlainText('預覽驗證')
    visible_titles=[]
    def inspect_preview():
        modal=app.activeModalWidget()
        listing=modal.findChild(QListWidget,'previewTargets')
        if listing:visible_titles.extend(listing.item(i).text().split('  ',1)[1] for i in range(listing.count()))
        modal.reject()
    QTimer.singleShot(60,inspect_preview);panel.submit.click()
    assert visible_titles==list(panel.chosen.values()) and len(visible_titles)==4 and panel.body.toPlainText()=='預覽驗證'
    panel.search.clear()
    panel.choices.item(1).setCheckState(Qt.Unchecked)
    print('PASS 3 categories, 2 friends, MID search, preview and cancel')
    panel.tabs[0].click()
    assert panel.choices.item(0).checkState()==Qt.Checked
    preview(1,120)
    waiting=[r for r in w.outbox.records() if r['status']=='pending']
    assert len(waiting)==3 and waiting[2]['due']-waiting[0]['due']==6000
    panel.cancel_all.click()
    assert not any(r['status']=='pending' for r in w.outbox.records())
    panel.close();w.panel=None
    print('PASS announcements preview, immediate, scheduling and cancel')
    w.box.setCurrentIndex(0);w.load.click()
    assert w.stop.isVisible() and w.stop.text()=='停止載入'
    w.stop.click();until(lambda:not w.busy)
    assert not w.v and not w.rows
    w.load.click();until(lambda:w.v)
    assert len(w.rows)==215
    assert w.full_pmid and w.grid.m.index(0,3).data()==w.visible[0]
    from PySide6.QtWidgets import QSpinBox
    from datetime import timedelta
    def set_days():
        dlg=app.activeModalWidget()
        mode,unit=dlg.findChildren(QComboBox)
        mode.setCurrentIndex(mode.count()-1)
        dlg.findChild(QSpinBox).setValue(7);unit.setCurrentText('天')
        dlg.accept()
    QTimer.singleShot(35,set_days);w.sync.button.click()
    assert (w.sync.amount,w.sync.unit)==(7,'天')
    start=w.sync.last[0];previous=w.v
    w.sync.check(start+timedelta(days=7,seconds=-1));assert not w.busy
    w.search.setText('模擬');w.grid.verticalScrollBar().setValue(15)
    pos=w.grid.verticalScrollBar().value()
    chosen=list(w.rows)[2:4];w.change(set(chosen))
    w.rows[chosen[0]]['name']='曾用名'
    w.sync.check(start+timedelta(days=7))
    assert w.busy=='load' and w.sync.running
    until(lambda:not w.busy)
    assert w.v!=previous and w.selected=={chosen[1]} and w.search.text()=='模擬'
    assert '改名 1' in w.loaded and w.grid.verticalScrollBar().value()==pos
    w.change(set());w.history.clear();w.search.clear()
    w.sync.check(start+timedelta(days=8));w.stop.click();until(lambda:not w.busy)
    assert not w.sync.running and len(w.rows)==215
    w.sync.check();assert not w.busy
    w.sync.amount=0;w.sync.check(start+timedelta(days=100));assert not w.busy
    print('PASS 7-day auto sync, selection, rename, filters, scroll, stop and off')
    checks=[]
    def audit():
        d=w.dash
        assert isinstance(d,Dashboard) and not d.isWindow() and d.isVisible() and not app.activeModalWidget()
        d.query.clear();d.mode.setCurrentIndex(0)
        checks.append(len(d.table.m.items)==215)
        d.mode.setCurrentIndex(3);checks.append(len(d.table.m.items)==5)
        d.query.setText('0002');checks.append(len(d.table.m.items)==1)
        d.reject()
    w.analyze.click();until(lambda:w.dash is not None and not w.busy)
    assert w.dash.log.m.rowCount()==1
    w.dash.collapse.click();assert w.dash.chart_box.isHidden() and w.dash.table.isVisible()
    w.dash.details.click();assert w.dash.log.isVisible()
    w.dash.details.click();audit()
    w.analyze.click();audit();assert len(checks)==6 and all(checks)
    w.analyze.click();w.dash.query.clear();w.dash.mode.setCurrentIndex(0)
    w.dash.query.setText('0002');w.dash.refresh.click()
    assert w.busy=='activity' and w.dash.isVisible()
    until(lambda:not w.busy)
    assert w.dash.log.m.rowCount()==2 and w.dash.query.text()=='0002'
    assert w.analyses[w.v]['added']==0 and w.analyses[w.v]['joins']==5
    w.dash.deep.click();w.sidebar.buttons['people'].click();until(lambda:not w.busy)
    assert not w.view_analysis and w.roster_page.isVisible()
    w.load.click();until(lambda:not w.busy)
    assert w.analyses[w.v]['cached'] and len(w.analyses[w.v]['history'])==3
    w.analyze.click();assert w.dash.isVisible()
    until(lambda:not w.busy)
    w.sidebar.buttons['people'].click()
    assert not w.selected and not w.busy
    assert w.sidebar.isAncestorOf(w.analyze) and w.sidebar.isVisible()
    if hasattr(w,'personal'):
        assert w.sidebar.isAncestorOf(w.personal) and w.sidebar.isAncestorOf(w.announce)
    w.sidebar.buttons['overview'].click()
    until(lambda:w.board.data)
    assert w.board.isVisible() and len(w.board.data['series'])==90
    w.board.periods[7].click();until(lambda:len(w.board.data['series'])==7)
    cur=w.board.data
    assert sum(cur['heat'])==sum(cur['kinds'])==cur['totals'][0]==sum(day[0] for day in cur['series'])
    w.board.set_days(cur['end']-1,cur['end']);until(lambda:len(w.board.data['series'])==2)
    w.board.periods[0].click();until(lambda:len(w.board.data['series'])>=180)
    w.sidebar.buttons['moon'].click();assert w.sidebar.dark
    w.sidebar.buttons['moon'].click();w.board.locate(w.board.data['rank'][0][0])
    assert w.roster_page.isVisible() and len(w.visible)==1
    w.search.clear()
    print('PASS Orbit sidebar, date ranges, charts, rank lookup, theme')
    print('PASS activity, joins, filters and cached dashboard')
    w.search.setText('0002');w.quick();assert len(w.selected)==1
    w.search.setText('不在畫面上');assert not w.hidden_count.isHidden() and '1 人' in w.hidden_count.text()
    w.search.setText('0002')
    w.sync.loaded[0]-=timedelta(minutes=31);assert '可能已異動' in w.freshness()
    previous=w.v
    w.box.setCurrentIndex(1);assert not w.selected and not w.rows
    w.load.click();until(lambda:w.v)
    assert len(w.rows)==105
    w.box.setCurrentIndex(0)
    assert w.v==previous and len(w.selected)==1 and w.search.text()=='0002'
    w.load.click();QTest.qWait(60);w.stop.click();until(lambda:not w.busy)
    assert w.v==previous and len(w.rows)==215 and len(w.selected)==1
    w.restore();w.search.clear();assert not w.selected
    QTimer.singleShot(50,dialog);w.paste.click();assert len(w.picked)==9
    QTimer.singleShot(50,dialog);w.go.click();until(lambda:not w.busy)
    assert len(w.results)==9 and all(v.startswith('已退出') for v in w.results.values())
    assert w.batch.bar.value()==9 and w.batch.export.isEnabled()
    import tempfile
    from openpyxl import load_workbook
    from results import write_xlsx
    with tempfile.TemporaryDirectory() as temp:
        out=Path(temp)/'report.xlsx'
        data=[r.copy() for r in w.batch.records.values()]
        data[0][2]='=1+2'
        write_xlsx(out,data)
        sheet=load_workbook(out).active
        assert sheet.max_row==10 and sheet['C2'].data_type=='s' and sheet['C2'].value=='=1+2'
        assert sheet['F2'].value=='已退出' and len(sheet['E2'].value)==6
    print('PASS xlsx, progress, hidden selection and age')
    assert '後端 20  /  選單 20' in w.phase.text()
    assert w.v==previous and not w.selected and w.load.text()=='更新名單'
    assert all(not w.rows[i]['allowed'] for i in w.results)
    w.box.setCurrentIndex(1);assert len(w.rows)==105 and not w.rows['test-0-0002']['allowed']
    w.load.click();until(lambda:not w.busy)
    assert w.allowed and w.scope=='子群' and len(w.rows)==96
    assert 'only-sub' in w.rows
    w.change({next(i for i,r in w.rows.items() if i!='only-sub' and r['allowed'])})
    prior=w.selected.copy()
    verified=[]
    def choose():
        d=w.dash
        assert isinstance(d,Dashboard) and not d.isWindow() and d.isVisible() and not app.activeModalWidget()
        d.mode.setCurrentIndex(2);d.query.setText('only-sub')
        verified.append(d.visible==['only-sub'])
        if not verified[-1]:d.reject();return
        d.table.clicked.emit(d.table.m.index(0,0))
        d.query.setText('unmatched');verified.append('篩選外已選 1' in d.count.text())
        d.query.clear();d.sort.setCurrentIndex(1)
        verified.append(d.chosen=={'only-sub'})
        QTimer.singleShot(40,lambda:app.activeModalWidget().reject())
        d.review_button.click()
        verified.append(w.selected==prior and not w.busy and d.chosen=={'only-sub'})
        def approve():
            modal=app.activeModalWidget()
            verified.append([v[0][2] for v in modal.findChild(Grid).m.items]==['only-sub'])
            modal.accept()
        QTimer.singleShot(40,approve)
        d.review_button.click()

    w.analyze.click();until(lambda:not w.busy)
    choose();until(lambda:verified and not w.busy)
    assert len(verified)==5 and all(verified) and set(w.results)=={'only-sub'},verified
    print('PASS dashboard filtered pick, hidden count, sort, cancel, exact scope and confirm')
    assert w.results['only-sub'].startswith('已退出') and list(w.batch.records)==['only-sub']
    w.box.setCurrentIndex(w.box.findText('無權限',Qt.MatchContains));w.load.click();until(lambda:w.v)
    assert not w.allowed and not w.selected and len(w.rows)==12
    assert not w.full_pmid
    ident=w.visible[2]
    assert w.grid.m.index(2,3).data()==ident[-6:]==w.grid.m.index(2,3).data(Qt.ToolTipRole)
    w.search.setText(ident);assert not w.visible
    w.search.setText(ident[-6:]);assert ident in w.visible;w.search.clear()
    assert match_list(ident[-6:],w.rows,False)[0][1]==ident
    assert match_list('123456',{'a123456':{'name':'a'},'b123456':{'name':'b'}},False)[0][1] is None
    readonly=[]
    def inspect_readonly():
        d=w.dash
        assert isinstance(d,Dashboard) and not d.isWindow() and d.isVisible() and not app.activeModalWidget()
        readonly.append(not d.can_pick and d.review_button is None and len(d.visible)==12)
        d.mode.setCurrentIndex(2);readonly.append(0<len(d.visible)<12)
        d.reject()
    assert w.analyze.isEnabled()
    w.analyze.click();until(lambda:not w.busy);inspect_readonly()
    assert all(readonly) and not w.selected
    print('PASS non-admin dashboard read-only filtering')
    w.box.setCurrentIndex(0);assert w.v==previous
    assert not w.full_pmid
    until(lambda:w.full_pmid)
    assert w.grid.m.index(0,3).data()==w.visible[0]
    targets=list(w.rows)[12:15];w.change(set(targets))
    w.results=dict.fromkeys(targets,'等待');w.send('run',targets)
    until(lambda:w.results[targets[0]]=='送出中')
    assert w.stop.isVisible() and w.stop.text()=='停止後續處理'
    w.stop.click();until(lambda:not w.busy)
    assert w.results[targets[0]].startswith('已退出') and w.selected==set(targets[1:])
    assert w.batch.bar.value()==1 and '未送出 2 人' in w.batch.caption.text()
    print('PASS cache, cancel initial load and refresh, stop during run, next batch without reload')
    print('PASS offline Qt paste 9, undo, review, serial results and read-only')
finally:
    w.proc.kill();w.proc.waitForFinished()
