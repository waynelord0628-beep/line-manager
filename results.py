from datetime import datetime
from pathlib import Path
import time
from PySide6.QtWidgets import QFileDialog,QMessageBox,QProgressBar
from PySide6.QtCore import QTimer



RESULT_HEADERS=['處理時間（台灣）','來源聊天室','社群暱稱','身分','PMID 末六碼','處理狀態','說明']

def write_xlsx(path,rows):
    from openpyxl import Workbook
    from openpyxl.styles import Font,PatternFill,Alignment
    from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
    from tempfile import NamedTemporaryFile
    book=Workbook()
    sheet=book.active
    sheet.title='操作結果'
    sheet.freeze_panes='A2'
    sheet.sheet_view.showGridLines=False
    headers=RESULT_HEADERS
    for col,width in zip('ABCDEFG',[24,46,36,17,18,16,56]):
        sheet.column_dimensions[col].width=width
    for i,row in enumerate([headers,*rows],1):
        sheet.row_dimensions[i].height=30 if i==1 else 36
        for j,value in enumerate(row,1):
            c=sheet.cell(i,j)
            c.value=ILLEGAL_CHARACTERS_RE.sub('',str(value))
            c.data_type='s'
            c.font=Font(name='Microsoft JhengHei',size=11,bold=i==1 or j==6,color='FFFFFF' if i==1 else '392932')
            bg='84283E' if i==1 else 'FFE1D8' if j==6 and value!='已退出' else 'FCF5F0' if i%2==0 else 'FFFFFF'
            c.fill=PatternFill('solid',fgColor=bg)
            c.alignment=Alignment(vertical='center',wrap_text=True)
    sheet.auto_filter.ref=sheet.dimensions
    with NamedTemporaryFile(dir=Path(path).parent,suffix='.xlsx',delete=False) as f:
        tmp=Path(f.name)
    try:
        book.save(tmp)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


class Batch:
    def __init__(self,w):
        self.w=w
        self.records={}
        self.room=None
        self.bar=QProgressBar()
        self.bar.setStyleSheet('QProgressBar{border:0;background:#f4e4de;border-radius:6px;height:12px}QProgressBar::chunk{background:#a33646;border-radius:6px}')
        self.bar.setTextVisible(False)
        self.bar.hide()
        self.timer=QTimer(w)
        self.timer.timeout.connect(self.render)
        self.timer.setInterval(1000)

    def show(self):
        active=self.room==self.w.current and bool(self.records)
        self.bar.setVisible(active)
        self.caption.setVisible(active)
        self.export.setVisible(active)
        self.export.setEnabled(active and not self.w.busy)
        self.export_csv.setVisible(active)
        self.export_csv.setEnabled(active and not self.w.busy)

    def begin(self,ids):
        w=self.w
        self.room=w.current
        self.records={i:['',w.box.currentText(),w.rows[i]['name'],w.rows[i]['role'],i[-6:],'等待',''] for i in ids}
        self.started=time.monotonic()
        self.bar.setRange(0,len(ids))
        self.timer.start()
        self.render()

    def update(self,e):
        row=self.records[e['id']]
        row[5:]=[e['state'],e['note']]
        if e['state'] not in ('核對中','送出中'):
            row[0]=self.now()
        self.render()

    @staticmethod
    def now():
        from datetime import timezone,timedelta
        return datetime.now(timezone(timedelta(hours=8))).strftime('%Y/%m/%d %H:%M:%S')

    def finish(self):
        self.timer.stop()
        for row in self.records.values():
            if not row[0]:
                row[0]=self.now()
                row[5]='待確認' if row[5]=='送出中' else '未送出'
        self.render()

    def render(self):
        n=len(self.records)
        done=sum(bool(r[0]) and r[5]!='未送出' for r in self.records.values())
        self.bar.setValue(done)
        if not self.timer.isActive():
            note=f'已退出 {sum(r[5]=="已退出" for r in self.records.values())} 人 · 未送出 {n-done} 人'
        elif self.w.stopping:
            note='正在停止'
        elif not done:
            note='估算剩餘時間中…'
        else:
            secs=round((time.monotonic()-self.started)*(n-done)/done)
            note=f'預估剩餘 {secs//60} 分 {secs%60:02d} 秒'
        self.caption.setText(f'已處理 {done} / {n} 人　·　{note}')

    def save_csv(self):
        from csv_export import export_csv
        if not self.records or self.w.busy or self.room!=self.w.current:return
        rows={key:tuple(row) for key,row in self.records.items()}
        visible=set(self.w.visible)
        selected=set(self.w.selected)
        export_csv(self.w,'社群操作結果',RESULT_HEADERS,{
            '最近一批全部':lambda:list(rows.values()),
            '最近一批未確認退出':lambda:[r for r in rows.values() if r[5]!='已退出'],
            '目前篩選與本批重疊':lambda:[r for k,r in rows.items() if k in visible],
            '已勾選與本批重疊':lambda:[r for k,r in rows.items() if k in selected]})
    def save(self):
        if not self.records or self.w.busy:return
        default=datetime.now().strftime('社群操作結果_%Y%m%d_%H%M%S.xlsx')
        from csv_export import folder
        filename,_=QFileDialog.getSaveFileName(self.w,'匯出最近一批結果',str(folder()/default),'Excel (*.xlsx)')
        if not filename:return
        if not filename.lower().endswith('.xlsx'):filename+='.xlsx'
        try:
            write_xlsx(filename,list(self.records.values()))
            self.w.status.setText('已匯出操作結果至 '+filename)
        except Exception:
            QMessageBox.warning(self.w,'匯出失敗','請確認檔案未被其他程式占用，並選擇可寫入的資料夾。')
