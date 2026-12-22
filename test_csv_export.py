import os,csv,tempfile,time
import sys
os.environ['QT_QPA_PLATFORM']='windows'
failures=[]
def failed(t,v,tb):
    failures.append(v)
    sys.__excepthook__(t,v,tb)
sys.excepthook=failed
from light import *
from PySide6.QtTest import QTest
from unittest.mock import patch
import csv_export as ex
app=QApplication([]);app.setStyle('Fusion');app.setStyleSheet(CSS)
run_dialog=QDialog.exec
def hidden(d):
    d.setAttribute(Qt.WA_DontShowOnScreen);return run_dialog(d)
QDialog.exec=hidden
w=Window(True);w.resize(960,640);w.setAttribute(Qt.WA_DontShowOnScreen);w.show()
def wait(fn):
    end=time.monotonic()+25
    while not fn():
        QTest.qWait(40)
        if time.monotonic()>end:raise TimeoutError(w.busy)
original=ex.export_csv
results={}
def test(parent,title,headers,scopes):
    print(title,flush=True)
    if title=='好友清單':assert list(headers)==['名稱','完整 MID','最近可見訊息']
    results[title]={}
    for scope,provider in scopes.items():
        rows=list(provider())
        ex.write_csv(path,headers,rows)
        assert path.read_bytes()[:3]==bytes([239,187,191])
        with path.open(encoding='utf-8-sig',newline='') as f:data=list(csv.reader(f))
        assert data[0]==list(headers) and len(data)==len(rows)+1
        results[title][scope]=data[1:]
    from table_pdf import write_pdf
    for style in range(1):
        target=path.with_suffix('.pdf')
        write_pdf(target,title,'測試',headers,next(iter(results[title].values())),style)
        assert target.read_bytes().startswith(b'%PDF') and b'%%EOF' in target.read_bytes()[-30:]
    def accept(as_csv):
        dialog=app.activeModalWidget()
        formats=dialog.findChild(QComboBox,'exportFormat')
        assert formats.currentData()==0 and '橫式全欄' in formats.currentText()
        if as_csv:formats.setCurrentIndex(1)
        dialog.accept()
    for as_csv in [True,False]:
        dest=path if as_csv else path.with_suffix('.pdf')
        with patch.object(ex.QFileDialog,'getSaveFileName',return_value=(str(dest),'')) as picker:
            QTimer.singleShot(65,lambda:accept(as_csv))
            original(parent,title,headers,scopes)
            assert Path(picker.call_args.args[2]).parent==ex.folder()
            if not as_csv:
                import pymupdf
                with pymupdf.open(dest) as doc:
                    assert doc[0].rect.width>doc[0].rect.height
                    assert all(page.get_text() for page in doc)
                    assert all('hidden_' not in page.get_text() for page in doc)
                    if title=='群組成員' and w.organizer.table.isColumnHidden(2):
                        assert 'u0000000' not in doc[0].get_text()
try:
 with tempfile.TemporaryDirectory() as temp,patch.object(ex,'export_csv',test),patch.object(ex.QFileDialog,'getSaveFileName',return_value=(str(Path(temp)/'sample.csv'),'')),patch.object(ex.QMessageBox,'information'):
    path=Path(temp)/'sample.csv'
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QPushButton
    with patch.object(ex,'settings',lambda:QSettings(str(Path(temp)/'prefs.ini'),QSettings.IniFormat)):
        assert ex.folder()==ex.downloads()
        def set_folder():
            d=app.activeModalWidget()
            next(x for x in d.findChildren(QPushButton) if x.text()=='選擇資料夾').click()
            next(x for x in d.findChildren(QPushButton) if x.text()=='儲存').click()
        with patch.object(ex.QFileDialog,'getExistingDirectory',return_value=temp):
            QTimer.singleShot(50,set_folder);w.sidebar.buttons['settings'].click()
            assert ex.folder()==Path(temp)
        def reset():
            d=app.activeModalWidget()
            next(x for x in d.findChildren(QPushButton) if x.text()=='恢復預設下載位置').click()
            next(x for x in d.findChildren(QPushButton) if x.text()=='儲存').click()
        QTimer.singleShot(50,reset);w.sidebar.buttons['settings'].click()
        assert ex.folder()==ex.downloads()
    print('PASS settings, custom and reset',flush=True)
    from table_pdf import write_pdf
    import pymupdf
    pdf=path.with_suffix('.pdf')
    write_pdf(pdf,'好友清單','全部',['名稱','MID'],[['Alpha\nBeta','id-A'],['Gamma','id-B']],0)
    with pymupdf.open(pdf) as doc:
        positions={s['text']:s['origin'] for b in doc[0].get_text('dict')['blocks']
                   for line in b.get('lines',[]) for s in line['spans']}
        assert positions['Alpha'][0]==positions['Beta'][0]==positions['Gamma'][0]
        assert positions['MID'][0]==positions['id-A'][0]==positions['id-B'][0]
        assert abs(positions['id-A'][1]-(positions['Alpha'][1]+positions['Beta'][1])/2)<0.1
        assert positions['id-B'][1]==positions['Gamma'][1]
    print('PASS PDF left alignment and vertical centering',flush=True)
    ex.write_csv(path,['測試'],[['=2+3'],['您好, "朋友"'],['000001']])
    with path.open(encoding='utf-8-sig',newline='') as f:assert list(csv.reader(f))[1:]==[["'=2+3"],['您好, "朋友"'],['000001']]
    wait(lambda:w.box.count()==20)
    w.sidebar.buttons['chat'].click();r=w.room_page
    r.table.clicked.emit(r.table.m.index(1,0));r.mode.setCurrentIndex(1)
    r.directory_csv.click()
    assert [len(a) for a in results['社群清單'].values()]==[9,20,1]
    w.sidebar.buttons['user'].click();o=w.organizer;wait(lambda:not o.running)
    o.table.clicked.emit(o.table.m.index(0,0));o.query.setText('000002');o.csv_button.click()
    assert [len(a) for a in results['好友清單'].values()]==[1,16,1]
    w.sidebar.buttons['groups'].click();wait(lambda:not o.running)
    o.table.clicked.emit(o.table.m.index(3,0));o.csv_button.click()
    o.members.click();wait(lambda:not o.running);o.csv_button.click()
    data=results['群組成員']['全部']
    assert len(data)==4
    if o.table.isColumnHidden(2):assert all(len(row)==2 and len(row[1])==6 for row in data)
    else:assert all(len(row[1])==33 for row in data)
    w.sidebar.buttons['people'].click();w.box.setCurrentIndex(0);w.load.click();wait(lambda:w.v and not w.busy)
    w.grid.clicked.emit(w.grid.m.index(3,0));w.search.setText('0002');w.roster_csv.click()
    assert len(results['社群成員名單']['全部'])==215
    assert len(results['社群成員名單']['已勾選'])==1
    w.search.clear();w.analyze.click();wait(lambda:w.dash and not w.busy)
    w.dash.activity_csv.click();assert len(results['活躍分析']['全部'])==215
    w.sidebar.buttons['people'].click()
    w.batch.begin(list(w.rows)[:2]);w.batch.show();w.batch.export_csv.click()
    assert len(results['社群操作結果']['最近一批全部'])==2
    w.outbox.add_batch({'hidden_target_A':'甲','hidden_target_B':'乙'},millis()+3600000,'hidden_body')
    panel=Announcements(w);panel.refresh();panel.jobs.setCurrentRow(0);panel.export_history.click()
    assert 'hidden_' not in str(results['公告發送紀錄'])
    assert len(results['公告發送紀錄']['選取紀錄所屬批次'])==2
    assert len(results)==8 and not failures,failures
    print('PASS CSV: 7 categories plus group member detail')
finally:
 w.proc.kill();w.proc.waitForFinished()
