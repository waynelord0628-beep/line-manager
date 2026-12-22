import os
os.environ["QT_QPA_PLATFORM"]="offscreen"
from light import *
from PySide6.QtTest import QTest
import time
app=QApplication([]);app.setStyle('Fusion');app.setStyleSheet(CSS)
w=Window(True);w.resize(1190,740);w.show()
def wait(f):
 end=time.time()+9
 while not f():
  QTest.qWait(30)
  if time.time()>end:raise RuntimeError((w.busy,w.status.text(),w.hint.text()))
def click(t,j,c=1,m=Qt.NoModifier):
 QTest.mouseClick(t.viewport(),Qt.LeftButton,m,t.visualRect(t.m.index(j,c)).center());app.processEvents()
try:
 wait(lambda:w.box.count()==20)
 w.box.setCurrentIndex(0);w.manual_load();wait(lambda:not w.busy)
 version=w.v
 w.sidebar.buttons['chat'].click()
 r=w.room_page;t=r.table
 def footer(page,show,buttons):
  assert page.back.isVisible() and all(b.isVisible()==show for b in buttons)
 room_controls=[r.quit,r.clear,r.copy_button,r.overview,r.view]
 footer(r,False,room_controls)
 click(t,0,0);footer(r,True,room_controls)
 click(t,0,0);footer(r,False,room_controls)
 click(t,1,0);footer(r,True,room_controls)
 for width,height in [(960,640),(800,500),(1480,900),(960,990),(1190,740)]:
  w.resize(width,height);QTest.qWait(150)
  assert w.width()==width and w.height()==height
  assert w.sidebar.x()==0 and w.sidebar.width()==(152 if width<1060 else 193)
  assert all(w.sidebar.rect().contains(b.geometry()) for b in w.sidebar.buttons.values())
  if width>=960:
   assert not w.canvas.horizontalScrollBar().maximum()
   assert not w.canvas.verticalScrollBar().maximum()
   assert all(w.rect().contains(b.mapTo(w,b.rect().bottomRight())) for b in [r.quit,r.view,r.overview,r.clear])
 r.clear.click();footer(r,False,room_controls)
 print('PASS responsive sidebar and room actions')
 click(t,0);click(t,2,1,Qt.ShiftModifier);click(t,4,1,Qt.ControlModifier)
 QTest.keyClick(t,Qt.Key_C,Qt.ControlModifier)
 print('copy',len(app.clipboard().text().splitlines()))
 assert len(app.clipboard().text().splitlines())==4 and r.quit.isEnabled() and len(r.checked)==4
 assert all((b.width(),b.height())==(112,38) for b in [r.quit,r.view,r.overview,r.clear,r.halt])
 r.clear.click()
 r.mode.setCurrentIndex(2);click(t,0,0);assert r.quit.isEnabled() and r.quit.text()=='退出子群'
 r.clear.click()
 r.mode.setCurrentIndex(1);click(t,0,0);assert r.quit.isEnabled()
 dialogs=[];allow=False
 def inspect_dialog():
  d=app.activeModalWidget()
  if not d or not isinstance(d,QDialog):return
  dialogs.append((d.windowTitle(),d.findChild(QPlainTextEdit).toPlainText()))
  if allow and d.windowTitle()=='核對本人退出範圍':
   for check in d.findChildren(QCheckBox):check.setChecked(True)
   d.accept()
  else:d.reject()
 monitor=QTimer();monitor.timeout.connect(inspect_dialog);monitor.start(40)
 r.quit.click();wait(lambda:not w.busy)
 assert '移交管理權' in dialogs[-1][1] and len(w.rooms)==20
 click(t,2,0);assert len(r.checked)==2
 r.quit.click();wait(lambda:not w.busy);assert len(w.rooms)==20
 allow=True;r.quit.click();wait(lambda:not w.busy)
 assert '已確認退出' in dialogs[-1][1] and '移交管理權' in dialogs[-1][1]
 print(len(w.rooms),r.note.text(),w.personal_page)
 assert len(w.rooms)==18 and w.personal_page=='chat'
 assert w.cache[0][0]==version
 r.mode.setCurrentIndex(2);click(t,0,1);assert len(r.checked)==1
 saved=list(w.rooms);target=next(iter(r.checked))
 r.quit.click();wait(lambda:not w.busy)
 monitor.stop()
 assert '只退出這個子群' in dialogs[-2][1] and '已確認退出' in dialogs[-1][1]
 assert [x['tag'] for x in w.rooms]==[x['tag'] for i,x in enumerate(saved) if i!=target]
 assert len(w.rooms)==17 and w.cache[0][0]==version
 r.mode.setCurrentIndex(1);click(r.table,0);r.view.click();assert w.v==version and not w.busy
 w.sidebar.buttons['groups'].click();o=w.organizer;wait(lambda:not o.running)
 group_controls=[o.recent,o.clear,o.members,o.apply,o.copy_button]
 footer(o,False,group_controls)
 click(o.table,0,0);footer(o,True,group_controls)
 click(o.table,0,0);footer(o,False,group_controls)
 click(o.table,0);click(o.table,2,1,Qt.ControlModifier)
 footer(o,True,group_controls)
 assert len(o.table.selectionModel().selectedRows())==2 and len(o.selected)==2
 assert all((b.width(),b.height())==(112,38) for b in [o.recent,o.clear,o.halt,o.members,o.apply,o.back])
 o.clear.click();footer(o,False,group_controls)
 o.rows[o.visible[2]].update(enabled=False,result='已退出');o.draw()
 click(o.table,0);click(o.table,3,1,Qt.ShiftModifier)
 assert len(o.table.selectionModel().selectedRows())==3
 assert o.selected=={o.visible[i] for i in (0,1,3)}
 o.clear.click();click(o.table,0,0);click(o.table,3,0,Qt.ShiftModifier)
 assert o.selected=={o.visible[i] for i in (0,1,3)}
 o.clear.click()
 click(o.table,3,0);o.members.click();wait(lambda:not o.running)
 assert o.kind=='members'
 print('PASS')
finally:
 w.proc.kill();w.proc.waitForFinished()
