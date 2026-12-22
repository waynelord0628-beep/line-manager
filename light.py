import sys, json, math, base64
from pathlib import Path
from collections import Counter
from datetime import datetime
from PySide6.QtCore import Qt,QProcess,QTimer,QAbstractTableModel,QPointF,QRectF
from PySide6.QtGui import QColor,QPainter,QPen,QLinearGradient,QRadialGradient,QPixmap,QShortcut,QFont
from PySide6.QtWidgets import (QApplication,QWidget,QFrame,QLabel,QVBoxLayout,QHBoxLayout,QPushButton,QComboBox,QLineEdit,QCheckBox,QTableView,QHeaderView,QAbstractItemView,QDialog,QPlainTextEdit)
from selection import match_list
from roster_sync import RosterSync
from updates import Updates,VERSION
from results import Batch
from orbit_ui import Sidebar,Overview
from organizer import personal_panel

CSS="""
* {font: 14px 'Microsoft JhengHei UI'; color:#392932; selection-background-color:#f4d4c5; selection-color:#572435}
QWidget#base,QDialog {background:#f7f3ef}
QFrame#card {background:white;border:1px solid #e8ded6;border-radius:18px}
QLabel {background:transparent}
QLabel#title {font-size:24px;font-weight:700}
QLabel#hero {font-size:32px;font-weight:700}
QLabel#small {color:#796867;font-size:13px}
QLabel#badge {color:#893943;background:#fae7df;border-radius:12px;padding:5px 12px;font-weight:600}
QLabel#num {font: bold 14px Consolas;color:#983636}
QLabel#warn {color:#9f3023;font-weight:bold}
QPushButton,QLineEdit,QComboBox,QPlainTextEdit {border:1px solid #e1d8d2;border-radius:9px;background:white;padding:8px 12px;min-height:20px}
QPushButton {font-weight:600}
QPushButton:hover {background:#fff1e8;border-color:#d5a88f}
QPushButton#primary {background:#84283e;border-color:#84283e;color:white}
QPushButton#primary:hover {background:#a33749}
QPushButton#danger {background:#b52922;color:white}
QPushButton#friendBlock:enabled {background:#965000;border-color:#965000;color:white}
QPushButton#friendDelete:enabled {background:#b52922;border-color:#b52922;color:white}
QPushButton#friendBlock:disabled,QPushButton#friendDelete:disabled {background:#29292f;border-color:#29292f;color:#c9c9d1}
QPushButton#link {border:0;color:#8b3740;padding:5px}
QPushButton:disabled,QPushButton#primary:disabled,QPushButton#link:disabled,QPushButton#danger:disabled {background:#f4efeb;border-color:#f4efeb;color:#988784}
QLineEdit:focus,QPlainTextEdit:focus,QComboBox:focus {border-color:#a05444}
QComboBox::drop-down {border:0;width:26px}
QComboBox QAbstractItemView {background:white;selection-background-color:#ffe8d9}
QCheckBox::indicator {width:14px;height:14px;border:1px solid #bda9a1;border-radius:4px;background:white}
QCheckBox::indicator:checked {background:#8e3145;border:2px solid #eacbbd}
QTableView {border:none;background:white;outline:none}
QHeaderView::section {background:#f8f4f0;color:#78615e;padding:8px 2px;border:none;font-size:13px;font-weight:600}
QScrollBar:vertical {width:9px;background:white}
QScrollBar:horizontal {height:9px;background:white}
QScrollBar::handle {background:#dfd3cd;border-radius:4px;min-height:24px;min-width:24px}
QScrollBar::add-line,QScrollBar::sub-line {width:0;height:0}
QScrollBar::add-page,QScrollBar::sub-page {background:white}
"""
def label(text,name=''):
    a=QLabel();a.setTextFormat(Qt.PlainText);a.setText(text);a.setObjectName(name);return a
def btn(text,fn,name=''):
    a=QPushButton(text);a.setObjectName(name);a.setCursor(Qt.PointingHandCursor)
    a.setAutoDefault(False);a.clicked.connect(lambda:fn());return a
def layout(parent=None,h=False,pad=0,gap=12):
    l=(QHBoxLayout if h else QVBoxLayout)(parent);l.setContentsMargins(*([pad]*4));l.setSpacing(gap);return l
def card(parent,stretch=0,pad=18):
    f=QFrame();f.setObjectName('card');parent.addWidget(f,stretch);return layout(f,pad=pad)

class Orbit(QWidget):
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing)
        p.translate(self.rect().center());p.scale(min(self.width(),self.height())/530,min(self.width(),self.height())/530)
        p.setPen(Qt.NoPen)
        g=QRadialGradient(0,0,253);g.setColorAt(0,QColor('#ffc592'));g.setColorAt(1,QColor('#f7f3ef'))
        p.setBrush(g);p.drawEllipse(QPointF(),254,254)
        for i in range(180):
            p.setPen(QPen(QColor('#be8771'),1.2));p.drawLine(0,-226,0,-216 if i%5==0 else -223);p.rotate(2)
        def sphere(x,y,r):
            p.setPen(Qt.NoPen);gr=QRadialGradient(x-r*.38,y-r*.54,1.58*r)
            for pos,c in [(0,'#fff8da'),(.26,'#ffc17a'),(.54,'#ec7543'),(.78,'#952440'),(.93,'#511228'),(1,'#f19662')]:gr.setColorAt(pos,QColor(c))
            p.setBrush(gr);p.drawEllipse(QPointF(x,y),r,r)
        p.rotate(-24)
        p.setPen(QPen(QColor('#a94a36'),1));p.setBrush(Qt.NoBrush)
        p.drawEllipse(QRectF(-207,-207,414,414))
        for i in range(5):p.drawEllipse(QRectF(-244+10*i,-60+i*4,488-20*i,120-8*i))
        sphere(0,0,137)
        p.setBrush(Qt.NoBrush)
        for i in range(5):
            p.setPen(QPen(QColor('#fff0c4' if i%2==0 else '#c86642'),2))
            p.drawArc(QRectF(-244+10*i,-60+i*4,488-20*i,120-8*i),180*16,180*16)
        sphere(207,0,17);sphere(-135,-157,10);sphere(-187,88,7)
        p.end()

class GridModel(QAbstractTableModel):
    def __init__(self,headers):
        super().__init__();self.headers=headers;self.items=[]
    def rowCount(self,parent=None):return len(self.items)
    def columnCount(self,parent=None):return len(self.headers)
    def headerData(self,n,o,role):
        if role==Qt.DisplayRole and o==Qt.Horizontal:return self.headers[n]
    def data(self,ix,role):
        if not ix.isValid():return
        vals,kind=self.items[ix.row()]
        if role in (Qt.DisplayRole,Qt.ToolTipRole):return vals[ix.column()]
        if role==Qt.BackgroundRole and kind=='on':return QColor('#ffede2')
        if role==Qt.ForegroundRole:return QColor({'on':'#85293a','off':'#948482','warn':'#ac3328'}.get(kind,'#362b2b'))
        if role==Qt.TextAlignmentRole and self.headers[ix.column()] in ('','選取'):return Qt.AlignCenter
    def replace(self,items):
        self.beginResetModel();self.items=items;self.endResetModel()

class Grid(QTableView):
    def __init__(self,headers,widths,flex):
        super().__init__();self.m=GridModel(headers);self.setModel(self.m)
        self.setShowGrid(False);self.verticalHeader().hide();self.verticalHeader().setDefaultSectionSize(39)
        self.setSelectionMode(QAbstractItemView.NoSelection);self.setWordWrap(False)
        self.horizontalHeader().setDefaultAlignment(Qt.AlignLeft|Qt.AlignVCenter)
        for j,w in enumerate(widths):self.setColumnWidth(j,w)
        self.horizontalHeader().setSectionResizeMode(flex,QHeaderView.Stretch)
        self.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.setMinimumWidth(1);self.setMinimumHeight(80)
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.setStyleSheet('QTableView::item:selected {background:#ffe2d2;color:#54172a;}')
        self.setToolTip('點列選取，Shift 連選、Ctrl 加選。Ctrl+C 複製整列，右鍵複製單欄。')
        QShortcut('Ctrl+C',self,activated=self.copy_rows,context=Qt.WidgetShortcut)
    def bind_checks(self,callback):
        self._check_callback=callback
        self._restoring=False
        self.selectionModel().selectionChanged.connect(self._selection_checks)
    def selectionCommand(self,ix,event=None):
        from PySide6.QtCore import QItemSelectionModel
        if hasattr(self,'_check_callback') and ix.isValid() and ix.column()==0:
            return QItemSelectionModel.NoUpdate
        return super().selectionCommand(ix,event)
    def _selection_checks(self,*args):
        if self._restoring or self.isColumnHidden(0):return
        selected={i.row() for i in self.selectionModel().selectedRows()}
        valid={j for j in selected if j<len(self.m.items) and self.m.items[j][0][0]!='—'}
        if valid!=selected:self.restore_checks(valid)
        self._check_callback(valid)
    def restore_checks(self,rows):
        from PySide6.QtCore import QItemSelection,QItemSelectionModel
        self._restoring=True
        try:
            selection=QItemSelection()
            for j in sorted(rows):selection.select(self.m.index(j,0),self.m.index(j,self.m.columnCount()-1))
            self.selectionModel().select(selection,QItemSelectionModel.ClearAndSelect)
        finally:self._restoring=False
    def show_checks(self,chosen):
        for j,(vals,style) in enumerate(self.m.items):
            if vals[0]=='—':continue
            mark='☑' if j in chosen else '☐'
            if vals[0]!=mark:
                self.m.items[j]=((mark,)+tuple(vals[1:]),'on' if j in chosen else '')
                self.m.dataChanged.emit(self.m.index(j,0),self.m.index(j,len(vals)-1))
    def copy_button(self):
        b=btn('複製',self.copy_rows);b.setFixedWidth(116)
        b.setToolTip('複製反白列（Ctrl+C）')
        def update(*_):
            n=len(self.selectionModel().selectedRows())
            b.setEnabled(bool(n));b.setText(f'複製 {n} 列' if n else '複製')
        self.selectionModel().selectionChanged.connect(update);self.m.modelReset.connect(update);update()
        return b
    def copy_rows(self,column=None):
        rows=sorted(ix.row() for ix in self.selectionModel().selectedRows())
        cols=[j for j,h in enumerate(self.m.headers) if not self.isColumnHidden(j) and h not in ('','選取') and (column is None or column==j)]
        if rows and cols:
            QApplication.clipboard().setText('\n'.join('\t'.join(str(self.m.index(i,j).data()) for j in cols) for i in rows))
    def contextMenuEvent(self,event):
        from PySide6.QtWidgets import QMenu
        ix=self.indexAt(event.pos())
        if not ix.isValid():return
        if not self.selectionModel().isRowSelected(ix.row()):self.selectRow(ix.row())
        menu=QMenu(self);h=self.m.headers[ix.column()]
        if h and h!='選取':menu.addAction('複製「'+h+'」',lambda:self.copy_rows(ix.column()))
        menu.addAction('複製選取列',lambda:self.copy_rows())
        menu.exec(event.globalPos());menu.deleteLater()

from datetime import timezone,timedelta
from PySide6.QtWidgets import QProgressBar

def stamp(t):
    if not t:return '—'
    return datetime.fromtimestamp(t/1000,timezone(timedelta(hours=8))).strftime('%Y/%m/%d %H:%M')

class Dashboard(QWidget):
    def __init__(self,parent,title,rows,a):
        super().__init__(parent)
        root=layout(self,pad=0,gap=8)
        head=layout(h=True,gap=6);root.addLayout(head)
        head.addWidget(label('活躍度分析','num'))
        head.addWidget(label('上次完成 '+stamp(a['now'])+'　·　新增 '+format(a.get('added',0),',')+' 則','small'),1)
        self.collapse=btn('收合圖表',self.toggle_summary);head.addWidget(self.collapse)
        self.details=btn('更新紀錄',self.toggle_history);head.addWidget(self.details)
        self.deep=btn('完整回查',lambda:parent.refresh_activity(True));head.addWidget(self.deep)
        self.deep.setToolTip('從最新讀回所有可見紀錄，保留已存的舊資料並去重')
        self.refresh=btn('增量更新',parent.refresh_activity,'primary');head.addWidget(self.refresh)
        self.host=parent
        self.can_pick=bool(parent and parent.allowed)
        self.version=parent.v if parent else None
        self.chosen=set()
        self.members=rows
        self.data={s['id']:s for s in a['stats']}
        stats=list(self.data.values())
        active=sum(s['n']>0 for s in stats)
        known=sum(s['join']>s['leave'] for s in stats)
        periods=[sum(s['d'+str(d)]>0 for s in stats) for d in (7,30,90)]
        self.tile_box=QWidget();root.addWidget(self.tile_box)
        tiles=layout(self.tile_box,h=True)
        for name,n,caption in [
            ('名單人數',len(rows),'載入名單時的快照'),
            ('期間發言人數',active,f'占名單 {active/max(1,len(rows)):.2%}'),
            ('累計去重訊息',a['total'],f"對應名單 {a['matched']:,} 則"),
            ('可查加入時間',known,'僅限此聊天室')]:
            box=card(tiles,1,9);box.setSpacing(1)
            box.addWidget(label(name,'small'));box.addWidget(label(f'{n:,}','hero'));box.addWidget(label(caption,'small'))
        self.chart_box=QWidget();root.addWidget(self.chart_box)
        charts=layout(self.chart_box,h=True)
        self.log=Grid(['完成時間（台灣）','新增訊息','累計訊息','當時發言人數','本次頁數'],[210,140,145,164,105],0)
        self.log.m.replace([((stamp(r['stamp']),str(r['added']),str(r['total']),str(r['active']),str(r['pages'])),'') for r in a['history']])
        self.log.setFixedHeight(125);self.log.hide();root.addWidget(self.log)
        self.log.setToolTip('最近 100 次成功更新，包含當時名單中有發言的人數')
        for title2,lines,top,color in [
            ('發言人數   /   依最近天數',list(zip(['7 天','30 天','90 天'],periods)),max(periods),'#9a384c'),
            ('訊息分布   /   含未對應訊息',list(zip(['一般','圖片','貼圖','其他'],[a['kinds'][k] for k in ('text','image','sticker','other')])),a['total'],'#de7848')]:
            panel=card(charts,1,14);panel.setSpacing(5);panel.addWidget(label(title2,'num'))
            for key,value in lines:
                line=layout(h=True);panel.addLayout(line)
                lab=label(key,'small');lab.setFixedWidth(48);line.addWidget(lab)
                bar=QProgressBar();bar.setRange(0,max(1,top));bar.setValue(value);bar.setTextVisible(False);bar.setFixedHeight(9)
                bar.setStyleSheet('QProgressBar{background:#f5ede7;border:none;border-radius:4px}QProgressBar::chunk{background:'+color+';border-radius:4px}')
                line.addWidget(bar,1);val=label(f'{value:,}');val.setFixedWidth(55);line.addWidget(val)
        note=label(f"訊息起訖  {stamp(a['oldest'])} — {stamp(a['latest'])}    ·    加入 {a['joins']} 次   離開 {a['leaves']} 次    ·    {a['pages']} 頁 / {a['reason']}   略過 {a['skipped']} 筆",'small' if a['reason']=='已讀到空頁' and not a['skipped'] else 'warn')
        if a.get('gap'):note.setText(note.text()+' · 曾有紀錄未銜接，統計可能不完整')
        note.setWordWrap(True);root.addWidget(note)
        tools=layout(h=True);root.addLayout(tools)
        self.query=QLineEdit();self.query.setPlaceholderText('搜尋暱稱或 PMID');self.query.setClearButtonEnabled(True);tools.addWidget(self.query,1)
        self.mode=QComboBox();self.mode.addItems(['全部成員','有發言','查無發言','有加入時間','加入時間未知','近 7 天有發言','近 30 天有發言','近 90 天有發言']);tools.addWidget(self.mode)
        self.sort=QComboBox();self.sort.addItems(['發言最多','最近發言','最近加入','近 7 天最多','近 30 天最多','近 90 天最多']);tools.addWidget(self.sort)
        self.count=label('','badge');tools.addWidget(self.count)
        self.activity_csv=btn('匯出',self.export_activity);tools.addWidget(self.activity_csv)
        headers=['社群暱稱','PMID 末六碼','加入聊天室','首次可見發言','最後可見發言','7 天','30 天','90 天','總計']
        widths=[220,96,155,145,145,55,57,57,66]
        if self.can_pick:
            headers.insert(0,'選取');widths.insert(0,54)
        self.table=Grid(headers,widths,int(self.can_pick))
        self.table.horizontalHeader().setMinimumSectionSize(50)
        root.addWidget(self.table,1)
        footer=layout(h=True);root.addLayout(footer)
        self.review_button=None
        if self.can_pick:
            self.table.clicked.connect(lambda ix:self.toggle_member(ix) if ix.column()==0 else None)
            self.clear_button=btn('清空勾選',self.clear_picks)
            self.review_button=btn('核對移除名單',self.review_picks,'primary')
            guide=label('勾選左欄加入名單，點文字可複製。查無發言僅限可讀期間。核對後將從整個社群及所有子群移除。','warn')
        else:
            guide=label('唯讀模式 · 無移除權限。查無發言只代表可讀範圍內沒有紀錄。','small')
        guide.setWordWrap(True);footer.addWidget(guide,1)
        footer.addWidget(self.table.copy_button())
        if self.can_pick:
            footer.addWidget(self.clear_button);footer.addWidget(self.review_button)
        self.query.textChanged.connect(self.draw);self.mode.currentIndexChanged.connect(self.draw);self.sort.currentIndexChanged.connect(self.draw);self.draw()
    def toggle_summary(self):
        show=self.tile_box.isHidden()
        self.tile_box.setVisible(show);self.chart_box.setVisible(show)
        self.log.hide();self.details.setText('更新紀錄')
        self.collapse.setText('收合圖表' if show else '展開圖表')
    def toggle_history(self):
        if self.tile_box.isHidden():self.toggle_summary()
        show=self.log.isHidden()
        self.log.setVisible(show);self.chart_box.setVisible(not show)
        self.details.setText('回到圖表' if show else '更新紀錄')
    def reject(self):
        self.host.back_to_members()
    def toggle_member(self,ix):
        if not self.can_pick or not ix.isValid():return
        j=ix.row();i=self.visible[j]
        if not self.members[i]['allowed']:return
        if self.anchor is not None and QApplication.keyboardModifiers()&Qt.ShiftModifier:
            a,b=sorted((j,self.anchor))
            self.chosen.update(k for k in self.visible[a:b+1] if self.members[k]['allowed'])
        else:
            self.chosen.symmetric_difference_update({i})
        self.anchor=j
        self.update_picks()
    def clear_picks(self):
        self.chosen.clear();self.anchor=None;self.update_picks()
    def update_picks(self):
        n=len(self.chosen);hidden=n-len(self.chosen.intersection(self.visible))
        self.count.setText(f'{len(self.visible):,} 人'+(f' · 篩選外已選 {hidden}' if hidden else ''))
        if not self.can_pick:return
        self.review_button.setText(f'核對移除名單（{n}）')
        self.review_button.setEnabled(bool(n) and not self.host.busy and self.host.allowed);self.clear_button.setEnabled(bool(n))
        m=self.table.m
        for j,i in enumerate(self.visible):
            vals,kind=self.base[j]
            mark='☑' if i in self.chosen else '☐' if self.members[i]['allowed'] else '—'
            item=((mark,)+vals,'on' if i in self.chosen else kind)
            if item!=m.items[j]:
                m.items[j]=item;m.dataChanged.emit(m.index(j,0),m.index(j,len(vals)))
    def review_picks(self):
        w=self.host
        if not self.can_pick or not w.allowed or self.version!=w.v or w.busy:return
        ids=[i for i in w.rows if i in self.chosen and w.rows[i]['allowed']]
        if ids and len(ids)==len(self.chosen):w.review(self,ids)
    def export_activity(self):
        from csv_export import export_csv
        if self.host.busy or self.version!=self.host.v:return
        rows=self.activity_items('',0)
        shown=set(self.visible)
        chosen=self.chosen.copy()
        scopes={'目前篩選':lambda:[v for _,i,(v,_) in rows if i in shown],
                '全部':lambda:[v for _,_,(v,_) in rows]}
        if self.can_pick:
            scopes['已勾選']=lambda:[v for _,i,(v,_) in rows if i in chosen]
        export_csv(self,'活躍分析',self.table.m.headers[int(self.can_pick):],scopes)
    def activity_items(self,q,mode):
        key=['n','last','join','d7','d30','d90'][self.sort.currentIndex()]
        items=[]
        for i,r in self.members.items():
            if q and q not in (r['name']+' '+self.host.pmid(i)).casefold():continue
            s=self.data.get(i,{})
            join=s.get('join',0) if s.get('join',0)>s.get('leave',0) else 0
            n,d7,d30,d90=[s.get(k,0) for k in ('n','d7','d30','d90')]
            if not [True,n,not n,join,not join,d7,d30,d90][mode]:continue
            vals=(r['name'],i[-6:],stamp(join) if join else '未知',stamp(s.get('first')),stamp(s.get('last')),str(d7),str(d30),str(d90),str(n))
            items.append((join if key=='join' else s.get(key,0),i,(vals,'' if n else 'off')))
        items.sort(key=lambda v:-v[0])
        return items
    def draw(self,*_):
        items=self.activity_items(self.query.text().strip().casefold(),self.mode.currentIndex())
        self.anchor=None;self.visible=[i for _,i,_ in items];self.base=[v for _,_,v in items]
        self.table.m.replace([(('—',)+v,k) for v,k in self.base] if self.can_pick else self.base)
        self.update_picks()

import os,sqlite3
from outbox import Outbox,millis
from PySide6.QtCore import QDateTime,QTimeZone
from PySide6.QtWidgets import QDateTimeEdit,QListWidget,QListWidgetItem,QMessageBox

DELIVERY={'skipped_bot':'已跳過 · 50 人以下群組含機器人，未送出',
          'skipped_check':'已跳過 · 無法確認所有成員類型，未送出',
          'incompatible':'未送出 · LINE 無法完成本次端對端加密','created':'已發送 · LINE 已建立社群訊息，未回查到原文','group_limit':'未發送 · 群組人數超出加密發送限制','sending':'送出中','pending':'等待發送','cancelled':'已取消','missed':'已錯過時間，未補發',
          'invalid':'目標已變更，未發送','unavailable':'無法確認聊天室或權限，未發送',
          'accepted':'LINE 已受理，未確認送達','unknown':'結果不明，請至 LINE 核對','verified':'已發送並回查確認'}
TAIPEI=QTimeZone(8*3600)

def diagnostic_line(r):
    kind={'groups':'一般群組','friends':'好友','square':'社群'}.get(r['category'],'其他')
    stage={'members':'檢查群組成員','prepare':'加密準備','transport':'傳送方式','load':'讀取對象','eligibility':'核對資格','send':'發送','receipt':'核對回覆','check':'回查訊息','dispatch':'排程處理'}.get(r['stage'],'其他')
    code=r['code']
    desc={'E2EE_RETRY_PLAIN':'LINE 未接受這次加密訊息，請勿重送整批。','ROOM_MISMATCH':'聊天室不符','SENDER_MISMATCH':'發送者不符','NO_SENDER':'事件缺發送者','TEXT_MISMATCH':'回查內容不符','NO_TEXT':'無文字可核對','GROUP_SIZE_CHANGED':'群組人數已跨過 50 人界線，請重開公告中心重新核對','E2EE_GROUP_TOO_MANY_MEMBERS':'群組人數超出加密發送限制，未送出','NO_RECEIPT':'未取得訊息編號','NO_TARGET':'回覆缺收件對象','NOT_FOUND':'近期訊息查無相同編號','MISMATCH':'回覆與目標不符','TEXT_MATCH_ONLY':'找到同時段相同文字，請勿直接重送','NETWORK':'連線異常','ENCRYPTION':'加密處理異常','UNAVAILABLE':'對象或權限無法確認','INVALID':'目標已變更或請求無效','UNKNOWN':'未取得結果','MISSED':'已逾時','EXCEPTION':'未分類例外','BAD_RESPONSE':'回覆格式異常'}.get(code,'')
    if r['stage']=='members':
        desc={'GROUP_BOT':'LINE 標示至少一名成員為機器人。依小群組規則跳過此群，其餘對象照常處理。',
              'MEMBERS_INCOMPLETE':'LINE 回傳的成員類型不完整，無法確認是否有機器人。請稍後單獨核對此群。',
              'MEMBERS_NETWORK':'查詢成員類型時連線失敗或超過 3 秒，未送出。請檢查網路。',
              'MEMBERS_FAILED':'LINE 未能提供成員類型，無法判定是否含機器人。請確認登入狀態及群組權限。'}.get(code,'未完成成員檢查。')
    elif r['stage']=='prepare':
        desc='LINE 無法建立端對端加密，訊息未送出。無法據此判斷群內是否有機器人。' if code=='E2EE_RETRY_PLAIN' else '加密準備失敗，未送出。'
    elif code=='E2EE_RETRY_PLAIN':
        desc='LINE 未接受本次端對端加密，未送出。請勿重送整批。'
    elif code=='NO_TARGET':
        desc='初次回覆缺收件對象，請以最終回查結果為準。'
    return f"{stamp(r['at'])}:{(r['at']//1000)%60:02d}　{kind} · {stage}　{code} {desc}"

class AudienceList(QListWidget):
    def mousePressEvent(self,event):
        item=self.itemAt(event.position().toPoint())
        if event.button()==Qt.LeftButton and item and item.data(Qt.UserRole):
            self.setCurrentItem(item)
            item.setCheckState(Qt.Unchecked if item.checkState()==Qt.Checked else Qt.Checked)
            event.accept();return
        super().mousePressEvent(event)
    def mouseReleaseEvent(self,event):
        if event.button()==Qt.LeftButton:event.accept();return
        super().mouseReleaseEvent(event)

class Announcements(QDialog):
    def __init__(self,w):
        super().__init__(w)
        self.host=w;self.setObjectName('base');self.setWindowTitle('公告中心')
        self.resize(1080,750);root=layout(self,pad=20)
        head=layout(h=True);root.addLayout(head);head.addWidget(label('公告中心','orbitTitle'))
        head.addWidget(label('模擬發送' if w.demo else '以本人身分發送文字訊息','badge'));head.addStretch()
        head.addWidget(btn('返回後台',self.reject,'link'))
        body=layout(h=True);root.addLayout(body,1)
        left=card(body,6);right=card(body,5)
        self.chosen={};self.catalog={};self.shown=set();self.category=0
        self.catalog[0]=[dict(target=k,title=w.box.itemText(i)) for i,k in enumerate(w.targets) if k]
        tabs=layout(h=True,gap=6);left.addLayout(tabs)
        self.tabs=[]
        for i,title in enumerate(['社群與子群','一般群組','好友']):
            b=btn(title,lambda i=i:self.change_channel(i),'period')
            b.setCheckable(True);b.setAutoDefault(False);tabs.addWidget(b,1);self.tabs.append(b)
        self.search=QLineEdit();self.search.setClearButtonEnabled(True)
        self.search.setPlaceholderText('搜尋名稱、好友或群組 MID、末六碼');left.addWidget(self.search)
        self.choices=AudienceList();self.choices.setMinimumHeight(125);left.addWidget(self.choices,2)
        self.choices.setStyleSheet('QListWidget {border:1px solid #ddd6e8;border-radius:8px} QListWidget::item {padding:5px} QListWidget::item:selected {background:#ede8fc;color:#392850}')
        self.tally=label('','small');self.tally.setWordWrap(True);left.addWidget(self.tally)
        self.summary=QListWidget();self.summary.setFixedHeight(82);left.addWidget(self.summary)
        self.summary.setStyleSheet('QListWidget {border:1px solid #ddd6e8;border-radius:8px;padding:2px} QListWidget::item {padding-left:5px}')
        self.summary.setToolTip('雙擊可取消選取')
        self.summary.itemDoubleClicked.connect(self.unpick)
        self.body=QPlainTextEdit();self.body.setPlaceholderText('輸入公告內容，可換行。')
        left.addWidget(self.body,1)
        timing=layout(h=True);left.addLayout(timing)
        self.later=QCheckBox('定時發送');timing.addWidget(self.later)
        self.when=QDateTimeEdit();self.when.setTimeZone(TAIPEI)
        self.when.setDateTime(QDateTime.currentDateTimeUtc().toTimeZone(TAIPEI).addSecs(300))
        self.when.setMinimumDateTime(QDateTime.currentDateTimeUtc().toTimeZone(TAIPEI))
        self.when.setDisplayFormat('yyyy/MM/dd HH:mm:ss');self.when.setCalendarPopup(True)
        self.when.setStyleSheet('QDateTimeEdit{padding:7px;border:1px solid #dfd3cd;border-radius:8px}')
        self.when.setEnabled(False);self.later.toggled.connect(self.when.setEnabled)
        timing.addWidget(self.when,1);timing.addWidget(label('台灣時間','small'))
        self.notice=label('','small');self.notice.setWordWrap(True);left.addWidget(self.notice)
        self.submit=btn('預覽公告',self.preview,'primary');left.addWidget(self.submit)
        history=layout(h=True);right.addLayout(history)
        history.addWidget(label('排程與發送紀錄','section'),1)
        self.export_history=btn('匯出',self.save_history)
        history.addWidget(self.export_history)
        history.addWidget(btn('異常紀錄',self.errors))
        self.jobs=QListWidget();self.jobs.setStyleSheet('QListWidget{border:0} QListWidget::item{padding:8px;border-bottom:1px solid #efe4dc} QListWidget::item:selected{background:#ffe9dd;color:#84283e}')
        right.addWidget(self.jobs,2)
        self.detail=QPlainTextEdit();self.detail.setReadOnly(True);self.detail.setPlaceholderText('選擇一筆排程查看內容');right.addWidget(self.detail,1)
        self.cancel=btn('取消所選排程',self.cancel_job);right.addWidget(self.cancel)
        self.cancel_all=btn('停止此批尚未送出的公告',self.cancel_batch);right.addWidget(self.cancel_all)
        self.jobs.currentRowChanged.connect(self.show_job)
        tip=label('群發按勾選順序每 3 秒安排一個對象，逐一核對資格。待發文字保存在本機，請於指定時間保持程式開啟、連線並登入同一帳號。超過 1 分鐘不補發。','small')
        tip.setWordWrap(True);root.addWidget(tip)
        self.body.textChanged.connect(self.validate)
        self.search.textChanged.connect(self.filter_targets)
        self.choices.itemChanged.connect(self.pick_target)
        self.change_channel(0);self.refresh()
    def populate(self):
        self.choices.blockSignals(True);self.choices.clear()
        for r in self.catalog.get(self.category,[]):
            item=QListWidgetItem(r['title'])
            item.setToolTip(r['title']);item.setData(Qt.UserRole,r['target'])
            item.setData(Qt.UserRole+1,r.get('mid',''))
            item.setCheckState(Qt.Checked if r['target'] in self.chosen else Qt.Unchecked)
            self.choices.addItem(item)
        self.choices.blockSignals(False)
        self.filter_targets(self.search.text());self.show_chosen()
    def filter_targets(self,q):
        self.shown=set();q=q.strip().casefold()
        for j in range(self.choices.count()):
            item=self.choices.item(j);key=item.data(Qt.UserRole)
            if not key:continue
            mid=(item.data(Qt.UserRole+1) or '').casefold()
            visible=q in item.text().casefold() or q==mid
            item.setHidden(not visible)
            if visible:self.shown.add(key)
        self.validate()
    def pick_target(self,item):
        key=item.data(Qt.UserRole)
        if not key:return
        if item.checkState()==Qt.Checked:self.chosen[key]=item.text()
        else:self.chosen.pop(key,None)
        self.show_chosen()
    def unpick(self,item):
        self.chosen.pop(item.data(Qt.UserRole),None);self.populate()
    def show_chosen(self):
        self.summary.clear()
        for key,title in self.chosen.items():
            item=QListWidgetItem(title);item.setToolTip(title)
            item.setData(Qt.UserRole,key);self.summary.addItem(item)
        self.summary.scrollToBottom();self.validate()
    def recipients_selected(self):
        return dict(self.chosen)
    def cancel_batch(self):
        item=self.jobs.currentItem()
        if item:
            self.host.outbox.cancel_batch(item.data(Qt.UserRole));self.host.update_jobs()
    def change_channel(self,i):
        w=self.host;w.audience_ticket+=1;self.category=i
        for j,b in enumerate(self.tabs):b.setChecked(i==j)
        self.search.clear();self.populate()
        if i in self.catalog:return
        self.choices.addItem('正在載入名單，已選對象會保留…')
        job=dict(op='audience',ticket=w.audience_ticket,kind='groups' if i==1 else 'friends')
        w.proc.write((json.dumps(job)+chr(10)).encode())
    def recipients(self,items):
        if items is not None:self.catalog[self.category]=items
        self.populate()
        if not items:self.choices.addItem('讀取失敗，點上方類別重試' if items is None else '無可用對象')
    def validate(self):
        text=self.body.toPlainText();count=len(self.chosen)
        self.submit.setEnabled(bool(count and text.strip() and self.host.online))
        self.submit.setText(f'預覽公告 · {count} 個對象')
        hidden=len(self.chosen.keys()-self.shown)
        self.tally.setText(f'已選 {count} 個對象　·　目前清單外 {hidden} 個　·　雙擊下方名稱可取消')
        self.notice.setText(f'{len(text)} 字　·　切換類別保留勾選，預覽確認後才送出')
    def preview(self):
        targets=self.recipients_selected();text=self.body.toPlainText()
        timed=self.later.isChecked()
        due=self.when.dateTime().toMSecsSinceEpoch() if timed else None
        if not targets or not text.strip() or not self.host.online:return
        if timed and due<=millis():
            self.notice.setText('請選擇未來的時間。');return
        d=QDialog(self);d.setWindowTitle('確認公告');d.resize(810,620)
        box=layout(d,pad=20);box.addWidget(label('模擬公告' if self.host.demo else '確認公告','title'))
        box.addWidget(label(f'發送給 {len(targets)} 個對象，請逐一核對','badge'))
        large=sum(k.startswith('groups:') and k.endswith(':large') for k in targets)
        if any(k.startswith('groups:') and not k.endswith(':large') for k in targets):
            tip=label('50 人以下的一般群組會先檢查成員類型。若有機器人或無法完成檢查，僅跳過該群，原因可在發送結果查看。','small')
            tip.setWordWrap(True);box.addWidget(tip)
        if large:
            alert=label(f'其中 {large} 個一般群組超過 50 人，僅提供傳輸加密，不適用端對端加密。請勿傳送敏感資訊。','warn')
            alert.setWordWrap(True);box.addWidget(alert)
        dst=QListWidget();dst.setObjectName('previewTargets');dst.setWordWrap(True)
        dst.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        dst.setTextElideMode(Qt.ElideNone)
        dst.setStyleSheet('QListWidget {border:1px solid #ddd6e8;border-radius:8px} QListWidget::item {padding:7px;border-bottom:1px solid #e9e4ee}')
        for n,(target,title) in enumerate(targets.items(),1):
            note=' · 僅傳輸加密' if target.startswith('groups:') and target.endswith(':large') else ''
            item=QListWidgetItem(f'{n}.  {title}{note}');item.setToolTip(title);dst.addItem(item)
        box.addWidget(dst,2)
        box.addWidget(label('公告內容','section'))
        box.addWidget(label(self.when.text()+' 台灣時間' if timed else '立即發送','num'))
        view=QPlainTextEdit();view.setPlainText(text);view.setReadOnly(True);box.addWidget(view,1)
        foot=layout(h=True);box.addLayout(foot);foot.addStretch();foot.addWidget(btn('返回編輯',d.reject))
        foot.addWidget(btn('確認排程' if timed else '確認發送',d.accept,'primary'))
        accepted=d.exec();d.deleteLater()
        if not accepted:return
        if not self.host.online or (timed and due<=millis()):
            self.notice.setText('已離線或時間已過，請重新確認。');return
        try:key=self.host.outbox.add_batch(targets,due if timed else millis(),text)
        except sqlite3.Error:
            self.notice.setText('本機無法儲存，未發送。');return
        self.chosen.clear();self.populate();self.body.clear();self.later.setChecked(False);self.notice.setText('已加入排程' if timed else '請查看右側發送結果')
        self.host.tick();self.refresh(key)
    def save_history(self):
        from csv_export import export_csv
        if not self.records:return
        def moment(t):
            return stamp(t)+f":{(t//1000)%60:02d}" if t else ''
        # Freeze only visible metadata. Never export message bodies or internal targets.
        rows=[(moment(r['due']),r['title'],DELIVERY[r['display_status']],moment(r['changed'])) for r in self.records]
        scopes={'全部紀錄':lambda:rows}
        index=self.jobs.currentRow()
        if index>=0:
            scopes['目前選取的一筆']=lambda:[rows[index]]
            prefix,sep,_=self.records[index]['key'].partition('-')
            if sep:
                batch=[v for r,v in zip(self.records,rows) if r['key'].startswith(prefix+'-')]
                if len(batch)>1:scopes['選取紀錄所屬批次']=lambda:batch
        export_csv(self,'公告發送紀錄',['排程時間（台灣）','發送對象','發送狀態','狀態更新時間（台灣）'],scopes)
    def refresh(self,key=None):
        if key is None and self.jobs.currentItem():key=self.jobs.currentItem().data(Qt.UserRole)
        self.records=self.host.outbox.records()
        self.export_history.setEnabled(bool(self.records))
        self.jobs.blockSignals(True);self.jobs.clear();current=0
        for j,row in enumerate(self.records):
            status=DELIVERY[row['display_status']]
            when=stamp(row['due'])+f":{(row['due']//1000)%60:02d}"
            item=QListWidgetItem(when+'  ·  '+status+'\n'+row['title'])
            item.setData(Qt.UserRole,row['key']);item.setToolTip(row['title']);self.jobs.addItem(item)
            if row['key']==key:current=j
        self.jobs.setCurrentRow(current);self.jobs.blockSignals(False);self.show_job()
    def errors(self):
        d=QDialog(self);d.setWindowTitle('公告異常紀錄');d.resize(780,440)
        box=layout(d,pad=15)
        item=self.jobs.currentItem()
        key=item.data(Qt.UserRole) if item else None
        scope=QComboBox()
        if key:scope.addItem('目前選取的單筆公告',key)
        scope.addItem('全部對象 · 最近 200 筆診斷',None)
        box.addWidget(scope)
        lines=QPlainTextEdit();lines.setReadOnly(True)
        def render(*args):
            selected=scope.currentData()
            rows={r['key']:r for r in self.host.outbox.records()}
            def heading(k):
                row=rows.get(k)
                return (row['title']+'  ｜  '+DELIVERY[row['display_status']]) if row else '讀取對象或無對應公告'
            entries=self.host.outbox.diagnostics(selected)
            if selected:
                parts=[heading(selected)]
                if selected in rows and rows[selected]['status']=='verified':
                    parts.append('已在目標聊天室回查確認。以下為過程紀錄。')
                parts.extend(map(diagnostic_line,entries))
                if not entries:parts.append('這筆公告沒有診斷紀錄。')
            else:
                parts=[heading(r['job'])+chr(10)+diagnostic_line(r)+chr(10) for r in entries]
            lines.setPlainText(chr(10).join(parts) or '尚無診斷紀錄。')
        scope.currentIndexChanged.connect(render);render()
        box.addWidget(lines,1);box.addWidget(btn('關閉',d.accept));d.exec();d.deleteLater()
    def show_job(self,*args):
        index=self.jobs.currentRow()
        row=self.records[index] if index>=0 else None
        self.cancel.setEnabled(bool(row and row['status']=='pending'))
        prefix=row['key'].partition('-')[0]+'-' if row else ''
        self.cancel_all.setVisible(bool(row and '-' in row['key'] and sum(r['key'].startswith(prefix) for r in self.records)>1))
        self.cancel_all.setEnabled(bool(row and any(r['key'].startswith(prefix) and r['status']=='pending' for r in self.records)))
        lines=[row['title'],row['body'] or DELIVERY[row['display_status']]] if row else []
        if row and row['display_status']!='verified':
            lines.extend(map(diagnostic_line,self.host.outbox.diagnostics(row['key'])))
        self.detail.setPlainText(chr(10).join(lines))
    def cancel_job(self):
        if self.jobs.currentItem():
            key=self.jobs.currentItem().data(Qt.UserRole)
            self.host.outbox.cancel(key);self.host.update_jobs()


class RoomList(QWidget):
    reasons={'child':'只退出這個子群，保留主社群及其他子群','covered':'同時勾選主社群，子群不重複處理','revision':'無法確認子群成員版本，未退出','ready':'退出主社群及所有子群','solo':'最後一人 · 退出後社群可能消失','owner':'多人社群 · 請先在 LINE 移交管理權',
        'changed':'名稱或本人身分已變更，請重新登入核對','invalid':'選取資料已失效，請重新核對',
        'count':'無法確認社群是否只剩本人，已略過','timeout':'查詢逾時，未送出退出請求',
        'lookup':'無法讀取 LINE 社群資料，未送出退出請求','unknown':'未收到明確回覆，請至 LINE 核對，本次不重送','accepted':'LINE 已受理，尚未查到退出狀態，請至 LINE 核對',
        'left':'已確認退出','denied':'LINE 拒絕退出，請在手機確認社群狀態與權限','stopped':'已停止，未送出'}
    def __init__(self,w):
        super().__init__(w)
        self.host=w;self.checked=set();self.visible=[];self.batch={};self.anchor=None
        root=layout(self,pad=8,gap=12)
        head=layout(h=True);root.addLayout(head)
        head.addWidget(label('社群整理','orbitTitle'))
        self.count=label('','badge');head.addWidget(self.count);head.addStretch()
        self.directory_csv=btn('匯出',self.export_directory);head.addWidget(self.directory_csv)
        tools=layout(h=True);root.addLayout(tools)
        self.query=QLineEdit();self.query.setPlaceholderText('搜尋社群、子群名稱或識別碼末八碼');self.query.setClearButtonEnabled(True)
        tools.addWidget(self.query,1)
        self.mode=QComboBox();self.mode.addItems(['全部聊天室','主社群','子群']);tools.addWidget(self.mode)
        self.only=QCheckBox('只看勾選');tools.addWidget(self.only)
        self.table=Grid(['選取','類別','名稱','所屬社群','人數參考','末八碼'],[56,105,280,210,100,110],2)
        self.table.setAlternatingRowColors(True);root.addWidget(self.table,1)
        self.note=label('','small');self.note.setWordWrap(True);root.addWidget(self.note)
        foot=layout(h=True);root.addLayout(foot)
        self.quit=btn('退出社群',self.confirm,'danger')
        self.view=btn('查看成員',self.open_members,'primary')
        self.overview=btn('社群總覽',lambda:self.goto(True))
        self.clear=btn('清空勾選',self.clear_checked)
        self.table.bind_checks(self.sync_checks)
        self.halt=btn('停止後續處理',self.stop);self.halt.hide()
        for b in (self.quit,self.clear,self.halt):foot.addWidget(b)
        foot.addStretch()
        self.copy_button=self.table.copy_button()
        self.back=btn('返回',w.open_overview)
        for b in (self.copy_button,self.overview,self.view,self.back):foot.addWidget(b)
        for j in range(foot.count()):
            if foot.itemAt(j).widget():foot.itemAt(j).widget().setFixedSize(112,38)
        self.query.textChanged.connect(self.draw);self.mode.currentIndexChanged.connect(self.draw);self.only.toggled.connect(self.draw)
        self.table.selectionModel().selectionChanged.connect(self.enable)
        self.table.clicked.connect(self.toggle)
        self.table.doubleClicked.connect(lambda ix:self.open_members() if ix.column()!=0 else None)
        self.draw()
    def draw(self,*_):
        q=self.query.text().strip().casefold()
        mode=self.mode.currentIndex()
        self.visible=[];items=[]
        for i,g in enumerate(self.host.rooms):
            if mode and g['sub']!=(mode==2):continue
            if q not in ' '.join((g['name'],g['parent'],g['tag'])).casefold():continue
            on=i in self.checked
            if self.only.isChecked() and not on:continue
            self.visible.append(i)
            mark='☑' if on else '☐' if g['token'] else '—'
            items.append(((mark,g['kind'],g['name'],g['parent'] or '—',f"{g['size']:,}" if g['size'] else '—',g['tag']),'on' if on else ''))
        self.anchor=None
        self.table.m.replace(items)
        self.table.restore_checks({j for j,i in enumerate(self.visible) if i in self.checked})
        self.enable()
    def export_directory(self):
        from csv_export import export_csv
        if self.host.busy:return
        rooms=self.host.rooms
        def rows(indices):
            for i in indices:
                g=rooms[i]
                yield (g['kind'],g['name'],g['parent'],g.get('size'),g['tag'])
        export_csv(self,'社群清單',('類別','名稱','所屬社群','人數參考','識別碼末八碼'),{
            '目前篩選':lambda:rows(self.visible),'全部':lambda:rows(range(len(rooms))),
            '已勾選':lambda:rows(sorted(self.checked))})
    def highlighted(self):
        return [self.visible[ix.row()] for ix in self.table.selectionModel().selectedRows() if ix.row()<len(self.visible)]
    def single(self):
        rows=self.highlighted()
        return rows[0] if len(rows)==1 else None
    def sync_checks(self,rows):
        if self.host.busy:return
        self.checked.difference_update(self.visible)
        self.checked.update(self.visible[j] for j in rows)
        self.table.show_checks(rows);self.enable()
    def clear_checked(self):
        self.checked.clear();self.draw()
    def toggle(self,ix):
        if self.host.busy or not ix.isValid() or ix.column()!=0:return
        j=ix.row();i=self.visible[j]
        if not self.host.rooms[i]['token']:return
        if self.anchor is not None and QApplication.keyboardModifiers()&Qt.ShiftModifier:
            a,b=sorted((self.anchor,j))
            self.checked.update(k for k in self.visible[a:b+1] if self.host.rooms[k]['token'])
        else:self.checked.symmetric_difference_update({i})
        self.draw()
        if not self.only.isChecked():self.anchor=j
    def enable(self,*_):
        w=self.host;one=self.single()
        ok=not w.busy and w.online
        self.directory_csv.setEnabled(bool(ok and w.rooms))
        self.back.setEnabled(not w.busy)
        for b in (self.quit,self.clear,self.copy_button,self.overview,self.view):
            b.setVisible(bool(self.checked))
        self.view.setEnabled(ok and one is not None);self.overview.setEnabled(ok and one is not None)
        self.quit.setEnabled(bool(ok and self.checked));self.clear.setEnabled(bool(ok and self.checked))
        selected=self.highlighted()
        n=sum(bool(w.rooms[i]['token']) for i in selected)
        subonly=self.checked and all(w.rooms[i]['sub'] for i in self.checked)
        self.quit.setText('退出子群' if subonly else '退出所選')
        self.count.setText(f'顯示 {len(self.visible)} / {len(w.rooms)}　·　已勾選 {len(self.checked)}　·　篩選外 {len(self.checked.difference(self.visible))}')
        if not w.busy:
            self.note.setText('退出狀態待核對，請先查看 LINE。' if one is not None and w.rooms[one].get('locked') else
                '只退出所選子群，保留主社群與其他子群。' if subonly else
                'Shift 連選、Ctrl 加選、Ctrl+C 複製。退出主社群會一併退出該社群所有子群。')
    def open_members(self,*_):
        self.goto(False)
    def goto(self,overview):
        w=self.host;i=self.single()
        if i is None or w.busy or not w.online:return
        w.back_to_members();w.box.setCurrentIndex(i)
        if overview:w.open_overview()
        elif not w.v:w.manual_load()
    def running(self,value):
        w=self.host;w.busy='leaveSelf' if value else ''
        for b in (self.table,self.mode,self.query,self.only):b.setEnabled(not value)
        self.halt.setVisible(value);self.halt.setEnabled(value)
        self.enable();w.controls()
    def stop(self):
        self.halt.setEnabled(False);self.host.proc.write(b'{"op":"stop"}\n')
        self.note.setText('正在停止，等待目前這筆完成核對…')
    def request(self,op,ids,**extra):
        w=self.host
        payload=dict(op=op,account=w.outbox.account,tokens=[self.batch[i]['token'] for i in ids],**extra)
        if w.proc.write((json.dumps(payload)+'\n').encode())<0:w.handle(dict(type='leaveResult',status='invalid'))
    def confirm(self):
        w=self.host
        if not self.checked or w.busy or not w.online:return
        if w.inflight:
            QMessageBox.information(self,'公告發送中','請等目前這筆公告完成後再退出。');return
        self.batch={i:w.rooms[i] for i in sorted(self.checked)}
        self.running(True);self.note.setText('正在向 LINE 核對身分與社群人數…')
        self.request('leavePlan',self.batch)
    def review(self,e):
        if e.get('stopped'):
            self.running(False);self.note.setText('已停止檢查，未退出任何社群。');return
        rows=e['results']
        ids=[x['index'] for x in rows if x['status'] in ('ready','solo','child')]
        solo=any(x['status']=='solo' for x in rows)
        self.skipped=[x for x in rows if x['index'] not in ids]
        if not ids or not e.get('confirmation'):
            self.running(False);self.summary(rows);return
        self.halt.hide()
        d=QDialog(self);d.setWindowTitle('核對本人退出範圍');d.resize(760,440)
        body=layout(d,pad=20)
        children=sum(self.batch[i]['sub'] for i in ids)
        body.addWidget(label(f'退出 {len(ids)-children} 個主社群、{children} 個子群　·　略過 {len(self.skipped)} 筆','title'))
        self.lines(body,rows)
        warning=label('只會退出下列子群，保留主社群與其他子群。' if children==len(ids) else '退出主社群會同時離開其所有子群。重新加入可能需要邀請或審核。','warn')
        warning.setWordWrap(True);body.addWidget(warning)
        check=QCheckBox('我已核對全部勾選項目，包含篩選外的社群');body.addWidget(check)
        last=QCheckBox('我確認只剩本人時，退出可能讓整個社群消失');body.addWidget(last);last.setVisible(solo)
        foot=layout(h=True);body.addLayout(foot);foot.addStretch();foot.addWidget(btn('取消',d.reject))
        yes=btn('模擬退出' if self.host.demo else '確認本人退出',d.accept,'danger');yes.setEnabled(False)
        def validate():yes.setEnabled(check.isChecked() and (not solo or last.isChecked()))
        check.toggled.connect(validate);last.toggled.connect(validate);foot.addWidget(yes)
        accepted=d.exec() and yes.isEnabled();d.deleteLater()
        if not self.host.online:return
        if not accepted:
            self.running(False);self.note.setText('已取消，未退出任何社群。');return
        self.halt.show();self.note.setText('正在送出退出請求…')
        self.request('leaveSelf',ids,confirmation=e['confirmation'],acceptSolo=solo)
    def lines(self,body,rows):
        box=QPlainTextEdit();box.setReadOnly(True)
        text=[]
        for row in rows:
            g=self.batch[row['index']]
            title=('【子群】'+g['parent']+' › '+g['name']) if g['sub'] else ('【主社群】'+g['name']+f"　·　含 {g['children']} 個已加入子群")
            text.append(f"{title}　·　{g['tag']}\n{self.reasons.get(row['status'],'請重新核對狀態')}")
        box.setPlainText('\n\n'.join(text));body.addWidget(box,1)
    def summary(self,rows):
        n=sum(x['status']=='left' for x in rows)
        accepted=sum(x['status']=='accepted' for x in rows)
        pending=sum(x['status']=='unknown' for x in rows)
        result=f'已確認退出 {n} 筆　·　已受理待同步 {accepted} 筆　·　待核對 {pending} 筆　·　未執行或拒絕 {len(rows)-n-accepted-pending} 筆'
        self.note.setText(result)
        d=QDialog(self);d.setWindowTitle('社群退出結果');d.resize(680,340)
        body=layout(d,pad=18);body.addWidget(label(result,'num'));self.lines(body,rows)
        if any(x['status']=='owner' for x in rows):
            body.addWidget(label('多人社群請至 LINE → 設定 → 管理成員 → 轉移管理員權限。','warn'))
        body.addWidget(btn('關閉',d.accept))
        d.exec();d.deleteLater()

class Window(QWidget):
    def __init__(self,demo=False):
        super().__init__();self.demo=demo;self.setObjectName('base')
        self.setWindowTitle('LINE 管理後台 v'+VERSION+('（離線演練）' if demo else ''))
        area=QApplication.primaryScreen().availableGeometry()
        self.resize(min(1480,area.width()-40),min(1020,area.height()-48));self.setMinimumSize(620,480)
        self.full_pmid=False;self.role_ticket=0
        self.busy='';self.rows={};self.v=None;self.scope='';self.allowed=False;self.selected=set();self.history=[];self.results={};self.visible=[];self.anchor=None
        self.cache={};self.current=-1;self.loaded='';self.stopping=False
        self.overview_mode=False;self.after_load=False
        self.shell=layout(self,h=True,pad=0,gap=0)
        from PySide6.QtWidgets import QScrollArea
        self.canvas=QScrollArea();self.canvas.setObjectName('canvas')
        self.canvas.setFrameShape(QFrame.NoFrame);self.canvas.setWidgetResizable(True)
        content=QWidget();content.setObjectName('content')
        main=layout(content,pad=16,gap=9);self.main_area=main
        self.canvas.setWidget(content);self.shell.addWidget(self.canvas,1)
        self.updates=Updates(self);self.updates.button.setObjectName('version')
        self.phase=label('尚未登入','small');self.phase.setWordWrap(True)
        self.home=QWidget();main.addWidget(self.home,1)
        home=layout(self.home,h=True,gap=30);home.addWidget(Orbit(),6)
        col=layout();home.addLayout(col,5);col.addStretch()
        c=card(col,pad=32)
        c.addWidget(label('01    /    LINE   CONNECT','num'))
        c.addWidget(label('連結 LINE 帳號','hero'))
        self.hint=label('登入後可管理社群、一般群組與好友，或到公告中心排程發送。','small');self.hint.setWordWrap(True);c.addWidget(self.hint)
        self.qr=label('','title');self.qr.setAlignment(Qt.AlignCenter);c.addWidget(self.qr)
        self.login=btn('LINE 掃碼登入',lambda:self.send('login'),'primary');self.login.setMinimumHeight(32);c.addWidget(self.login)
        tip=label('手機會顯示 Android 追加裝置，請確認是本次登入。','small');tip.setWordWrap(True);c.addWidget(tip)
        col.addStretch();home.addSpacing(24)
        self.work=QWidget();main.addWidget(self.work,1);self.work.hide()
        work=layout(self.work,gap=9);top=layout(h=True,gap=8);work.addLayout(top)
        top.addWidget(label('聊天室','num'));self.box=QComboBox();self.box.setPlaceholderText('選擇主聊天室、子群或整個社群');self.box.setMaxVisibleItems(22);self.box.setMinimumWidth(180)
        self.box.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon);top.addWidget(self.box,1)
        self.audience_ticket=0;self.online=False;self.panel=None;self.outbox=None;self.inflight=None;self.targets=[]
        self.clock=QTimer(self);self.clock.timeout.connect(self.tick)
        self.organizer=None;self.personal_page=None;self.rooms=[];self.room_page=None
        self.delivery_status=label('','small');self.delivery_status.setWordWrap(True)
        self.delivery_status.hide();work.addWidget(self.delivery_status)
        self.analyses={};self.dash=None;self.view_analysis=False;self.full_scan=False
        self.load=btn('載入名單',self.manual_load,'primary');top.addWidget(self.load)
        self.status=label('','small');self.status.setWordWrap(True)
        self.sync=RosterSync(self,'ManagerStable')
        statusbar=layout(h=True);work.addLayout(statusbar)
        statusbar.addWidget(self.status,1)
        self.age=label('','small');statusbar.addWidget(self.age);statusbar.addWidget(self.sync.button)
        self.sync.timer.timeout.connect(self.freshness)
        self.scanning=QProgressBar();self.scanning.setRange(0,0);self.scanning.setFixedHeight(4)
        self.scanning.setStyleSheet('QProgressBar{border:0;background:#f4e4de}QProgressBar::chunk{background:#a33646}')
        self.scanning.hide();work.addWidget(self.scanning)
        self.batch=Batch(self)
        progress=layout(h=True);work.addLayout(progress)
        self.batch.caption=label('','small')
        self.batch.export=btn('匯出 Excel',self.batch.save)
        self.batch.export_csv=btn('匯出結果',self.batch.save_csv)
        progress.addWidget(self.batch.caption);progress.addWidget(self.batch.bar,1);progress.addWidget(self.batch.export);progress.addWidget(self.batch.export_csv)
        self.batch.show()
        self.workspace=work
        self.board=Overview(self);work.addWidget(self.board,1);self.board.hide()
        self.roster_page=QWidget();work.addWidget(self.roster_page,1)
        body=layout(self.roster_page,h=True,gap=16)
        left=card(body,7);right=card(body,3)
        tools=layout(h=True,gap=9);left.addLayout(tools)
        self.search=QLineEdit();self.search.setPlaceholderText('搜尋暱稱或 PMID');self.search.setClearButtonEnabled(True);tools.addWidget(self.search,1)
        self.paste=btn('貼上名單',self.paste_dialog);tools.addWidget(self.paste)
        self.only=QCheckBox('只看已選');tools.addWidget(self.only)
        self.grid=Grid(['選取','社群暱稱','身分','PMID','處理結果'],[52,246,102,160,140],1);left.addWidget(self.grid,1);tools.addWidget(self.grid.copy_button())
        roster_foot=layout(h=True,gap=6);left.addLayout(roster_foot)
        self.count=label('','small');self.count.setWordWrap(True);roster_foot.addWidget(self.count,1)
        self.roster_csv=btn('匯出',self.export_roster);roster_foot.addWidget(self.roster_csv)
        header=layout(h=True,gap=6);right.addLayout(header)
        self.total=label('已選 0 人','badge');header.addWidget(self.total);header.addStretch()
        self.undo=btn('復原',self.restore,'link');header.addWidget(self.undo)
        self.clear=btn('清空',lambda:self.change(set()),'link');header.addWidget(self.clear)
        self.hidden_count=label('','warn');self.hidden_count.hide();right.addWidget(self.hidden_count)
        self.basket=Grid(['已選成員','末六碼',''],[140,70,32],0);right.addWidget(self.basket,1)
        self.note=label('點 × 取消勾選','small');self.note.setWordWrap(True);right.addWidget(self.note)
        self.go=btn('核對名單',self.review,'primary');right.addWidget(self.go)
        self.stop=btn('停止後續處理',lambda:self.send('stop'),'danger');top.addWidget(self.stop)
        self.search.textChanged.connect(self.draw);self.only.toggled.connect(self.draw);self.search.returnPressed.connect(self.quick)
        self.grid.clicked.connect(lambda ix:self.pick(ix) if ix.column()==0 else None);self.basket.clicked.connect(self.jump);self.box.currentIndexChanged.connect(self.reset)
        QShortcut('Ctrl+F',self,activated=lambda:(self.room_page.query if self.personal_page=='chat' else self.organizer.query if self.personal_page else self.dash.query if self.view_analysis and self.dash else self.search).setFocus())
        QShortcut('Space',self.grid,activated=lambda:self.pick(self.grid.currentIndex()),context=Qt.WidgetShortcut)
        self.sidebar=Sidebar(self,CSS);self.shell.insertWidget(0,self.sidebar)
        self.personal=self.sidebar.buttons['user']
        self.announce=self.sidebar.buttons['megaphone']
        self.analyze=self.sidebar.buttons['trend']
        self.analyze.setToolTip('載入主聊天室或子群後，可查看成員活躍度')
        for k,b in self.sidebar.buttons.items():b.setEnabled(k in ('moon','settings'))
        self.proc=QProcess(self);self.proc.setStandardErrorFile(QProcess.nullDevice())
        self.proc.readyReadStandardOutput.connect(self.receive)
        self.proc.finished.connect(lambda:self.handle({'type':'closed'}))
        self.proc.errorOccurred.connect(lambda:self.handle({'type':'closed'}))
        runtime=str(Path(__file__).with_name('node.exe')) if getattr(sys,'frozen',False) else 'node'
        self.proc.start(runtime,['--use-system-ca',str(Path(__file__).with_name('connector.mjs'))]+(['--demo'] if demo else []))
        if demo:QTimer.singleShot(100,lambda:self.send('login'))
    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,'sidebar'):
            self.sidebar.fit(self.width(),self.height())
    def open_directory(self):
        if self.busy or not self.online:return
        if not self.room_page:
            self.room_page=RoomList(self)
            self.main_area.addWidget(self.room_page,1)
        if self.organizer:self.organizer.hide()
        self.personal_page='chat'
        self.work.hide();self.room_page.show();self.room_page.draw();self.controls()
    def open_personal(self,kind='friends'):
        if self.busy or kind not in ('groups','friends'):return
        key='groups' if kind=='groups' else 'user'
        if self.personal_page==key:
            if self.organizer.kind=='members':self.organizer.switch('groups')
            return
        if self.organizer is None:
            self.organizer=personal_panel(self,(btn,label,layout,Grid,stamp))
            self.main_area.addWidget(self.organizer,1)
        if self.room_page:self.room_page.hide()
        self.personal_page=key
        self.work.hide();self.organizer.show()
        self.organizer.switch(kind);self.controls()
    def leave_personal(self):
        if not self.personal_page:return
        self.personal_page=None
        if self.room_page:self.room_page.hide()
        if self.organizer:self.organizer.hide()
        self.work.show()
    def freshness(self):
        loaded=self.sync.loaded.get(self.current)
        if not loaded or not self.v:
            self.age.clear();self.age.hide();return ''
        mins=max(0,int((datetime.now()-loaded).total_seconds()/60))
        text=f'{mins} 分鐘' if mins<60 else f'{mins//60} 小時 {mins%60} 分鐘' if mins<1440 else f'{mins//1440} 天 {mins%1440//60} 小時'
        stale=mins>=30
        self.age.setStyleSheet('color:#a33325;font-weight:bold' if stale else '')
        self.age.setText(('提醒 · ' if stale else '')+text+'前更新')
        self.age.show()
        return f'名單已載入 {text}，成員可能已異動。可取消後更新名單。' if stale else ''
    def controls(self):
        self.batch.show()
        self.freshness()
        self.sync.button.setEnabled(not self.busy)
        self.scanning.setVisible(self.busy=='activity')
        self.personal.setEnabled(not self.busy and self.proc.state()==QProcess.Running)
        ok=not self.busy and self.v is not None
        self.login.setEnabled(not self.busy);self.box.setEnabled(not self.busy)
        self.analyze.setEnabled((ok or self.busy=='activity') and self.scope in ('主聊天室','子群'))
        if self.dash:
            self.dash.refresh.setEnabled(ok);self.dash.deep.setEnabled(ok);self.dash.activity_csv.setEnabled(ok)
            if self.dash.review_button:self.dash.review_button.setEnabled(ok and self.allowed and bool(self.dash.chosen))
        self.load.setEnabled(not self.busy and self.box.currentIndex()>=0)
        self.roster_csv.setEnabled(ok);self.paste.setEnabled(ok);self.undo.setEnabled(ok and bool(self.history))
        for b in (self.clear,self.go):b.setEnabled(ok and bool(self.selected))
        self.load.setText('更新名單' if self.v else '載入名單')
        running=self.busy in ('run','load','activity')
        self.stop.setVisible(running)
        self.stop.setEnabled(running and not self.stopping)
        self.nav_controls()
        self.stop.setText('停止' if not running else '正在停止…' if self.stopping else '停止載入' if self.busy in ('load','activity') else '停止後續處理')
    def pmid(self,i):
        return i if self.full_pmid else i[-6:]
    def set_pmid(self,full):
        self.full_pmid=bool(full)
        self.grid.m.headers[3]='PMID' if full else 'PMID 末六碼'
        self.grid.m.headerDataChanged.emit(Qt.Horizontal,3,3)
        self.grid.setColumnWidth(3,320 if full else 120)
        self.search.setPlaceholderText('搜尋暱稱或 PMID' if full else '搜尋暱稱或 PMID 末六碼')
        if not full and self.search.text().strip() in self.rows:self.search.clear()
    def reset(self,index):
        resume=self.overview_mode
        self.back_to_members(discard=True)
        self.board.clear()
        self.after_load=False
        if self.current>=0 and self.v:
            self.cache[self.current]=(self.v,self.scope,self.allowed,self.rows,self.selected,self.history,
                self.results,self.loaded,self.search.text(),self.only.isChecked(),self.grid.verticalScrollBar().value())
        self.current=index
        self.sync.display()
        saved=self.cache.pop(index,None)
        (self.v,self.scope,self.allowed,self.rows,self.selected,self.history,self.results,
         self.loaded,query,only,scroll)=saved or (None,'',False,{},set(),[],{},'','',False,0)
        self.role_ticket+=1
        self.set_pmid(False)
        if saved:
            if query.strip() in self.rows:query=''
            job=dict(op='visibility',index=index,v=self.v,ticket=self.role_ticket)
            self.proc.write((json.dumps(job)+chr(10)).encode())
        self.filters(query,only)
        self.grid.verticalScrollBar().setValue(scroll)
        self.status.setText(self.loaded or '請選擇聊天室，載入名單或總覽。')
        if resume:self.open_overview()
    def filters(self,query,only):
        self.search.blockSignals(True);self.only.blockSignals(True)
        self.search.setText(query);self.only.setChecked(only)
        self.search.blockSignals(False);self.only.blockSignals(False)
        self.draw()
    def export_roster(self):
        from csv_export import export_csv
        if self.busy or self.v is None:return
        rows={i:self.item(i)[0][1:] for i in self.rows}
        shown=self.visible.copy()
        chosen=self.selected.copy()
        export_csv(self,'社群成員名單',self.grid.m.headers[1:],{
            '目前篩選':lambda:[rows[i] for i in shown],
            '全部':lambda:list(rows.values()),
            '已勾選':lambda:[v for i,v in rows.items() if i in chosen]})
    def item(self,i):
        r=self.rows[i];s=i in self.selected
        return (('☑' if s else '☐' if r['allowed'] else '—',r['name'],r['role'],self.pmid(i),self.results.get(i,'—')),'on' if s else '' if r['allowed'] else 'off')
    def draw(self,*_):
        self.anchor=None;q=self.search.text().strip().casefold()
        self.visible=[i for i,r in self.rows.items() if (not self.only.isChecked() or i in self.selected) and q in (r['name']+' '+self.pmid(i)).casefold()]
        self.grid.m.replace([self.item(i) for i in self.visible]);self.side()
    def side(self):
        self.picked=[i for i in self.rows if i in self.selected]
        self.basket.m.replace([((self.rows[i]['name'],i[-6:],'×' if self.v and not self.busy else ''),'') for i in self.picked])
        self.total.setText(f'已選 {len(self.picked)} 人')
        hidden=len(self.selected.difference(self.visible))
        self.hidden_count.setText(f'其中 {hidden} 人不在篩選結果內')
        self.hidden_count.setVisible(bool(hidden))
        self.count.setText(f'{len(self.visible):,} / {len(self.rows):,} 人     ·     左欄勾選操作，點文字選取 · Shift 連選 / Ctrl 加選')
        self.note.setText('   '.join(f'{k} {n}' for k,n in Counter(x.split(' · ')[0] for x in self.results.values()).items()) or '點姓名定位成員，點 × 取消勾選')
        self.controls()
    def change(self,new,remember=True):
        if (self.busy and not self.sync.running) or not self.v or new==self.selected:return
        if remember:self.history=(self.history+[self.selected])[-20:]
        self.selected=new
        if self.only.isChecked():self.draw()
        else:
            for j,i in enumerate(self.visible):
                item=self.item(i)
                if item!=self.grid.m.items[j]:
                    self.grid.m.items[j]=item;self.grid.m.dataChanged.emit(self.grid.m.index(j,0),self.grid.m.index(j,4))
            self.side()
    def restore(self):
        if self.history:self.change(self.history.pop(),False)
    def pick(self,ix):
        if not ix.isValid() or not self.v or (self.busy and not self.sync.running):return
        j=ix.row();i=self.visible[j]
        if not self.rows[i]['allowed']:return
        if self.anchor is not None and QApplication.keyboardModifiers()&Qt.ShiftModifier:
            a,b=sorted((self.anchor,j));self.change(self.selected|{k for k in self.visible[a:b+1] if self.rows[k]['allowed']})
        else:self.change(self.selected^{i})
        self.anchor=None if self.only.isChecked() else j
    def jump(self,ix):
        i=self.picked[ix.row()]
        if ix.column()==2:self.change(self.selected-{i})
        else:
            if i not in self.visible:self.search.clear()
            self.grid.scrollTo(self.grid.m.index(self.visible.index(i),0),QAbstractItemView.PositionAtCenter)
    def quick(self):
        if self.search.text().strip() and len(self.visible)==1 and self.rows[self.visible[0]]['allowed']:
            self.change(self.selected|set(self.visible));self.search.selectAll()
    def paste_dialog(self):
        d=QDialog(self);d.setWindowTitle('貼上名單');d.resize(800,570);l=layout(d,pad=22)
        l.addWidget(label('比對成員','title'));l.addWidget(label('每行一人或用逗號分隔，可輸入完整暱稱、～ 後的姓名或'+('完整 PMID。' if self.full_pmid else 'PMID 末六碼。'),'small'))
        field=QPlainTextEdit();field.setMaximumHeight(132);l.addWidget(field)
        t=Grid(['比對結果','暱稱或原始輸入','PMID' if self.full_pmid else 'PMID 末六碼'],[160,260,305],1);l.addWidget(t,1)
        foot=layout(h=True);l.addLayout(foot);foot.addStretch();foot.addWidget(btn('取消',d.reject))
        add=btn('加入勾選',d.accept,'primary');foot.addWidget(add);pending=set()
        def preview():
            hits=match_list(field.toPlainText(),self.rows,self.full_pmid);pending.clear()
            pending.update(i for raw,i,n in hits if i and i not in self.selected)
            t.m.replace([(('已勾選' if i in self.selected else n,self.rows[i]['name'] if i else raw,self.pmid(i) if i else ''),'on' if i else 'warn') for raw,i,n in hits])
            add.setText(f'加入勾選（{len(pending)} 人）');add.setEnabled(bool(pending))
        field.textChanged.connect(preview);preview()
        if d.exec():self.change(self.selected|pending)
        d.deleteLater()
    def review(self,source=None,ids=None):
        if source is None:ids=self.picked.copy()
        if self.busy or not self.v or not ids:return False
        version=self.v
        d=QDialog(source or self);d.resize(810,540);d.setWindowTitle('核對名單');l=layout(d,pad=24)
        l.addWidget(label(f'核對已選的 {len(ids)} 人','title'));l.addWidget(label(self.box.currentText()))
        stale=self.freshness()
        if stale:l.addWidget(label(stale,'warn'))
        hidden=len(set(ids).difference(source.visible if source is not None else self.visible))
        if hidden:l.addWidget(label(f'包含篩選外已勾選的 {hidden} 人，請一併核對。','warn'))
        warning='僅供檢視，沒有整個社群的移除權限。'
        if self.allowed:
            warning='離線演練，不會影響實際成員。' if self.demo else '所有已選成員將退出主社群及全部子群，解禁前無法重新加入。'
        if self.scope=='子群':
            l.addWidget(label('使用已載入的名單，不重讀子群。即使已離開這個子群，仍可能從整個社群移除。','small'))
        l.addWidget(label(warning,'warn'))
        t=Grid(['社群暱稱','身分','PMID' if self.full_pmid else 'PMID 末六碼'],[240,106,320],0);t.m.replace([(self.item(i)[0][1:4],'') for i in ids]);l.addWidget(t,1)
        foot=layout(h=True);l.addLayout(foot);foot.addStretch();foot.addWidget(btn('取消',d.reject))
        if self.allowed:foot.addWidget(btn(('模擬處理' if self.demo else '確認從整個社群移除')+f' {len(ids)} 人',d.accept,'danger'))
        accepted=d.exec();d.deleteLater()
        if not accepted or not self.allowed or self.v!=version or self.busy:return False
        if source is not None:
            if set(ids)!=source.chosen or not all(self.rows.get(i,{}).get('allowed') for i in ids):return False
            self.change(set(ids))
        if self.picked!=ids:return False
        self.back_to_members(discard=True)
        self.results=dict.fromkeys(ids,'等待');self.filters('',True);self.send('run',ids)
        return True
    def open_announcements(self):
        if not self.online or not self.outbox:return
        d=Announcements(self);self.panel=d
        d.exec();self.audience_ticket+=1;self.panel=None;d.deleteLater()
    def update_jobs(self):
        pending=sum(r['status']=='pending' for r in self.outbox.records())
        self.announce.setText('公告中心'+(f' · {pending}' if pending else ''))
        if self.panel:self.panel.refresh()
    def tick(self):
        if self.busy=='leaveSelf':return
        if not self.online or not self.outbox:return
        try:
            now=millis()
            if self.inflight:
                if now-self.sent_at<90000:return
                self.delivery(self.inflight,'unknown')
            db=self.outbox.db
            before=db.total_changes
            row=self.outbox.next(now)
            if db.total_changes!=before:
                self.update_jobs()
                if not row:
                    self.delivery_status.show();self.delivery_status.setText('有公告逾時，請到公告中心查看紀錄。')
            if row is None:return
            self.inflight=row['key'];self.sent_at=now
            self.inflight_square=':' not in row['target']
            direct=row['target'].startswith(('friends:','groups:'))
            if not direct and self.targets.count(row['target'])!=1:
                self.delivery(row['key'],'invalid');return
            job=dict(op='announce',key=row['key'],account=self.outbox.account,target=row['target'],
                     compactGroup=self.outbox.compact_group(row['target']),
                     index=-1 if direct else self.targets.index(row['target']),due=row['due'],text=row['body'])
            if self.proc.write((json.dumps(job)+'\n').encode())<0:self.delivery(row['key'],'unknown')
        except sqlite3.Error:
            self.delivery_status.show();self.delivery_status.setText('公告資料庫無法使用，請檢查本機儲存空間。')
    def delivery(self,key,status,trace=()):
        if key!=self.inflight or not key:return
        self.inflight=None
        display='group_limit' if any(stage=='send' and code=='E2EE_GROUP_TOO_MANY_MEMBERS' for stage,code in trace) else status
        if any(stage in ('prepare','send') and code=='E2EE_RETRY_PLAIN' for stage,code in trace):display='incompatible'
        if status=='unavailable' and any(stage=='members' for stage,code in trace):
            display='skipped_bot' if ('members','GROUP_BOT') in map(tuple,trace) else 'skipped_check'
        if display=='accepted' and getattr(self,'inflight_square',False):display='created'
        self.delivery_status.show();self.delivery_status.setText('公告  ·  '+DELIVERY[display])
        try:
            self.outbox.finish(key,status,trace);self.update_jobs()
        except sqlite3.Error:self.delivery_status.show();self.delivery_status.setText('紀錄寫入失敗，請至 LINE 核對。')
    def start_outbox(self,e):
        self.targets=e.get('targets',[])
        if not e.get('account') or len(self.targets)!=self.box.count() or self.busy=='invalid':
            self.delivery_status.show();self.delivery_status.setText('未取得帳號或聊天室識別，暫停發送。');return
        try:
            path=':memory:'
            if not self.demo:
                folder=Path(os.environ['LOCALAPPDATA'])/'LINE-Manager-Stable'
                folder.mkdir(exist_ok=True);path=folder/'announcements.sqlite'
            self.outbox=Outbox(path,e['account'])
            self.online=True;self.announce.setEnabled(True);self.update_jobs()
            self.clock.start(500);self.tick()
        except (OSError,KeyError,sqlite3.Error):
            self.online=False;self.announce.setEnabled(False);self.delivery_status.show();self.delivery_status.setText('公告資料庫無法開啟。')

    def nav_controls(self):
        nav=self.sidebar
        usable=(self.work.isVisible() or bool(self.personal_page)) and self.busy not in ('closed','personal','leaveSelf')
        nav.buttons['chat'].setEnabled(usable and self.online and not self.busy)
        nav.buttons['people'].setEnabled(usable)
        nav.buttons['overview'].setEnabled(usable)
        nav.buttons['trend'].setEnabled(usable and self.analyze.isEnabled())
        if hasattr(self,'personal'):
            nav.buttons['user'].setEnabled(self.personal.isEnabled() and usable)
            nav.buttons['groups'].setEnabled(self.personal.isEnabled() and usable)
            nav.buttons['megaphone'].setEnabled(self.online and usable)
        nav.select(self.personal_page or ('overview' if self.overview_mode else 'trend' if self.view_analysis else 'people'))
        self.board.run.setEnabled(usable and not self.busy and self.current>=0 and (not self.v or self.scope in ('主聊天室','子群')))
        self.board.run.setText(('更新總覽' if self.v in self.analyses else '載入總覽') if self.busy!='activity' else '分析中…')
        self.box.setToolTip(self.phase.text())
    def manual_load(self):
        if self.overview_mode:self.back_to_members()
        self.send('load')
    def open_overview(self):
        self.leave_personal()
        self.view_analysis=False;self.overview_mode=True
        if self.dash:self.dash.hide()
        self.roster_page.hide();self.board.show();self.controls()
        self.board.request()
        if self.v in self.analyses and self.analyses[self.v].get('cached') and not self.busy:
            self.load_overview()
    def load_overview(self):
        if self.busy or self.current<0:return
        if not self.v:
            self.after_load=True;self.send('load')
        elif self.scope in ('主聊天室','子群'):
            self.full_scan=False;self.send('activity')
    def back_to_members(self,discard=False):
        self.leave_personal()
        self.overview_mode=False;self.after_load=False;self.board.hide()
        self.view_analysis=False
        if self.dash:
            self.dash.hide()
            if discard:
                self.workspace.removeWidget(self.dash);self.dash.deleteLater();self.dash=None
        self.roster_page.show()
        self.nav_controls()
    def show_analysis(self):
        data=self.analyses.get(self.v)
        if not data:return
        previous=self.dash
        self.dash=Dashboard(self,self.box.currentText(),self.rows,data)
        if previous:
            if previous.version==self.v or self.view_analysis:
                self.dash.query.setText(previous.query.text())
                self.dash.mode.setCurrentIndex(previous.mode.currentIndex())
                self.dash.sort.setCurrentIndex(previous.sort.currentIndex())
                if self.dash.can_pick:
                    self.dash.chosen={i for i in previous.chosen if i in self.rows and self.rows[i]['allowed'] and self.rows[i]['name']==previous.members[i]['name']}
                    self.dash.update_picks()
                if previous.tile_box.isHidden():self.dash.toggle_summary()
                if not previous.log.isHidden():self.dash.toggle_history()
            previous.hide();self.workspace.removeWidget(previous);previous.deleteLater()
        self.workspace.addWidget(self.dash,1)
        self.roster_page.hide();self.dash.show()
        if previous:self.dash.table.verticalScrollBar().setValue(previous.table.verticalScrollBar().value())
        self.controls()
    def dashboard(self):
        self.leave_personal()
        if self.view_analysis:self.controls();return
        if not self.v or self.busy not in ('','activity'):return
        self.overview_mode=False;self.board.hide();self.roster_page.show()
        if self.busy=='activity' and self.v not in self.analyses:
            self.view_analysis=True;self.controls();return
        data=self.analyses.get(self.v)
        if data:
            self.view_analysis=True
            self.show_analysis()
        if not self.busy and (not data or data.get('cached')):
            self.refresh_activity()
    def refresh_activity(self,full=False):
        if self.busy or not self.v:return
        self.full_scan=bool(full)
        self.view_analysis=True
        self.send('activity')
    def send(self,op,ids=None):
        if op=='stop':
            if self.stopping or self.busy not in ('run','load','activity'):return
            self.stopping=True;self.controls()
            self.status.setText('正在停止，等待本次讀取結束。' if self.busy in ('load','activity') else '正在停止，已送出的操作仍會回查。')
        else:
            if self.busy:return
            self.stopping=False
            if op=='run' and not (ids and self.allowed and self.v and ids==self.picked):return
            if op=='run':self.batch.begin(ids)
            self.busy=op;self.controls()
            self.hint.setText('正在準備登入…');self.status.setText('正在分析聊天室…' if op=='activity' else '正在載入名單…' if op=='load' else '正在逐人核對…')
        self.proc.write((json.dumps(dict(op=op,index=self.box.currentIndex(),ids=ids,v=self.v,auto=self.sync.running,full=self.full_scan if op=='activity' else False))+'\n').encode())
    def receive(self):
        while self.proc.canReadLine():
            try:e=json.loads(bytes(self.proc.readLine()))
            except ValueError:continue
            self.handle(e)
    def handle(self,e):
        k=e['type']
        if k=='leaveProgress':
            phase='退出與回查' if e['execute'] else '檢查身分及人數'
            name=self.rooms[e['index']]['name']
            self.room_page.note.setTextFormat(Qt.PlainText)
            self.room_page.note.setText(f"{phase}　{e['done']+1} / {e['total']}　{name}")
            return
        if k=='leavePlan':
            self.room_page.review(e);return
        if k=='leaveResult':
            self.room_page.running(False)
            QMessageBox.warning(self,'退出未執行','無法核對這批社群或連線忙碌。請重新勾選並確認。')
            return
        if k=='closed' and self.room_page:
            self.room_page.setEnabled(False);self.leave_personal()
        if k=='groups' and e.get('afterLeave'):
            # Only the departed community is invalidated. Remap surviving room indexes.
            self.back_to_members(discard=True)
            self.box.setCurrentIndex(-1)
            keep=e['previous']
            def remap(values):return {i:values[j] for i,j in enumerate(keep) if j in values}
            self.cache=remap(self.cache)
            self.sync.last=remap(self.sync.last);self.sync.loaded=remap(self.sync.loaded)
            self.analyses={item[0]:self.analyses[item[0]] for item in self.cache.values() if item[0] in self.analyses}
            self.targets=e['targets'];self.rooms=e['entries']
            self.box.blockSignals(True);self.box.clear();self.box.addItems(e['items']);self.box.setCurrentIndex(-1);self.box.blockSignals(False)
            self.phase.setText(f"主聊天室 {e['main']}   子群 {e['sub']}   整個社群 {e['community']}")
            page=self.room_page
            page.checked.clear();page.only.setChecked(False)
            page.running(False);self.open_directory()
            page.summary(page.skipped+e['exitResults'])
            return
        if k=='visibility':
            if (e['ticket'],e['index'],e['v'])==(self.role_ticket,self.current,self.v):
                self.set_pmid(e.get('fullPmid',False))
                if not e.get('canRemove') and self.allowed:
                    self.allowed=False;self.loaded='權限已變更或無法確認，請更新名單。';self.status.setText(self.loaded)
                    if self.dash:self.back_to_members(discard=True)
                self.draw()
            return
        if k=='overview':
            self.board.receive(e);return
        if k in ('cancelled','error','closed'):self.after_load=False
        if k in ('rows','groups','closed','error','cancelled'):
            automatic=self.sync.finish(k)
        if k=='personal':
            if self.organizer:self.organizer.handle(e)
            return
        if k in ('closed','groups') and self.organizer:
            self.leave_personal();self.organizer.running=False;self.organizer.deleteLater();self.organizer=None
        if k=='audience':
            if e.get('error') and self.outbox:
                try:self.outbox.log_load(e['kind'],e['error'])
                except sqlite3.Error:self.status.setText('無法寫入公告診斷紀錄。')
            if self.panel and self.audience_ticket==e['ticket']:self.panel.recipients(e['items'])
            return
        if k=='delivery':
            self.delivery(e['key'],e['status'],e.get('trace',()));return
        if k=='closed':
            self.clock.stop();self.online=False;self.announce.setEnabled(False)
            if self.panel:self.panel.validate()
            if self.inflight:self.delivery(self.inflight,'unknown')
        if k=='status' and self.stopping:return
        if k=='status':self.hint.setText(e['message']);self.status.setText(e['message'])
        elif k=='qr':
            pix=QPixmap();pix.loadFromData(base64.b64decode(e['image']));self.qr.setPixmap(pix)
            self.login.hide();self.hint.setText('請使用手機 LINE 掃碼並確認登入。')
        elif k=='pin':self.qr.setText(e['pin']);self.hint.setText('請在手機 LINE 輸入下方驗證碼。')
        elif k=='ready':self.qr.clear()
        elif k=='groups':
            if self.room_page:self.room_page.checked.clear()
            self.rooms=e.get('entries',[])
            if self.room_page:self.room_page.setEnabled(True)
            self.back_to_members(discard=True)
            self.batch.records.clear();self.batch.room=None
            self.busy='';self.home.hide();self.work.show();self.phase.setText('模擬資料' if self.demo else '已登入')
            self.analyses.clear();self.cache.clear();self.current=-1;self.v=None;self.box.clear();self.box.addItems(e['items']);self.box.setCurrentIndex(0 if len(e['items'])==1 else -1)
            self.phase.setText(('演練' if self.demo else '已登入')+f"    主聊天室 {e['main']}   子群 {e['sub']}   整個社群 {e['community']}    ｜    後端 {e['count']}  /  選單 {self.box.count()}")
            if e['count']!=self.box.count() or e['main']+e['sub']+e['community']!=e['count']:
                self.busy='invalid';self.status.setText('聊天室筆數不符，請重新開啟。')
            else:self.status.setText(e['message'] or ('請選擇名單範圍。' if e['items'] else '沒有已加入的社群。'))
            self.start_outbox(e)
            self.draw()
            self.open_overview()
        elif k=='cancelled':
            self.busy='';self.stopping=False
            self.status.setText('已停止載入。'+('保留原名單　'+self.loaded if self.v else '未使用不完整的名單。'))
        elif k in ('activity','analysisError'):
            self.busy='';self.stopping=False
            if k=='activity' and e['v']==self.v and e['index']==self.current:
                self.analyses[self.v]=e['data'];self.status.setText(self.loaded)
                if self.overview_mode:self.board.request()
                elif self.view_analysis:self.show_analysis()
                else:self.status.setText('分析更新完成 · 新增 '+str(e['data']['added'])+' 則，可開啟活躍度分析。')
            else:
                self.status.setText(e.get('message','分析結果已過期。'))
                if not self.overview_mode and (not self.dash or self.dash.isHidden()):self.back_to_members()
        elif k=='rows':
            self.analyses.pop(self.v,None)
            old=self.rows
            prior=len(self.selected)
            scroll=self.grid.verticalScrollBar().value()
            self.busy='';self.stopping=False;self.v=e['v'];self.scope=e['scope'];self.allowed=e['canRemove']
            self.role_ticket+=1;self.set_pmid(e.get('fullPmid',False))
            self.rows={r['id']:r for r in e['rows']}
            self.selected={i for i in self.selected if i in self.rows and self.rows[i]['allowed'] and old[i]['name']==self.rows[i]['name']}
            self.results={i:v for i,v in self.results.items() if i in self.rows} if automatic else {}
            self.history=[]
            rights='強制退出範圍為主社群及所有子群' if self.allowed else '僅供檢視與試選'
            self.loaded=f"{self.scope}  ·  {datetime.now():%m/%d %H:%M:%S} 讀完 {e['pages']} 頁，去重後 {len(self.rows):,} 人  ·  {e['status']}  ·  {rights}"
            if automatic:
                added=len(self.rows.keys()-old.keys())
                left=len(old.keys()-self.rows.keys())
                renamed=sum(old[i]['name']!=self.rows[i]['name'] for i in old.keys() & self.rows.keys())
                self.loaded+=f'　同步新增 {added} · 離開 {left} · 改名 {renamed}'
                if prior>len(self.selected):self.loaded+=f' · 取消勾選 {prior-len(self.selected)}'
            self.status.setText(self.loaded)
            self.filters(self.search.text(),bool(self.selected) and self.only.isChecked())
            if automatic:self.grid.verticalScrollBar().setValue(scroll)
            if e.get('snapshot'):
                self.analyses[self.v]=e['snapshot']
                if self.overview_mode:self.board.request()
                elif self.view_analysis:self.show_analysis()
                elif self.dash:self.back_to_members(discard=True)
                if automatic or self.view_analysis or self.overview_mode:
                    self.full_scan=False;self.send('activity')
            elif self.overview_mode:
                self.board.request()
                if self.after_load and self.scope in ('主聊天室','子群'):
                    self.full_scan=False;self.send('activity')
                elif self.scope not in ('主聊天室','子群'):
                    self.board.hint.setText('僅有社群名單，無可分析的聊天室。')
            else:
                self.back_to_members(discard=True)
            self.after_load=False
            if e.get('warning'):self.status.setText(e['warning'])
        elif k=='result':
            self.batch.update(e)
            i=e['id'];self.results[i]=' · '.join(filter(None,[e['state'],e['note']]))
            if e['state'] in ('送出中','已退出','仍在群內','待確認','略過'):
                self.rows[i]['allowed']=False
            if not self.stopping:self.status.setText(self.rows[i]['name']+'    '+self.results[i])
            if i in self.visible:
                j=self.visible.index(i);model=self.grid.m;model.items[j]=self.item(i)
                cell=model.index(j,4);model.dataChanged.emit(model.index(j,0),cell);self.grid.scrollTo(cell)
            return
        elif k in ('error','done','closed'):
            for idx in e.get('related',[]):
                if idx not in self.cache:continue
                _,_,_,rows,selected,history,results,*_=self.cache[idx]
                for i in e['locked']:
                    if i not in rows:continue
                    rows[i]['allowed']=False;selected.discard(i);history.clear()
                    results[i]=self.results.get(i,'已送出過')
            running=self.busy=='run'
            self.stopping=False;self.busy='closed' if k=='closed' else ''
            self.qr.clear();self.login.show()
            msg=e.get('message','連線已結束，請重新開啟。')
            if k in ('closed','error'):
                self.role_ticket+=1;self.set_pmid(False)
            if k=='closed':
                self.back_to_members(discard=True)
                self.board.clear();self.analyses.clear();self.cache.clear();self.v=None;self.allowed=False
            elif k=='error' and self.v:
                self.allowed=False;self.loaded='上次名單（僅供檢視）';msg+=' 已保留上次名單，請更新後再操作。'
            self.status.setText(msg);self.hint.setText(msg)
            if running:
                self.batch.finish()
                for i,val in self.results.items():
                    if val in ('等待','核對中','送出中'):self.results[i]='待確認' if val=='送出中' else '未送出'
                self.selected={i for i in self.selected if self.rows[i]['allowed']}
                self.history=[]
                self.filters('',False)
                if k=='done':self.status.setText(msg+('　·　保留原名單，已送出者不能重選。' if e.get('locked') else '　·　本批未送出。'))
            else:self.draw()
        if k!='status':self.controls()
    def closeEvent(self,e):
        if self.busy=='leaveSelf':self.room_page.stop();e.ignore();return
        if self.busy=='personal':self.organizer.stop();e.ignore();return
        if self.busy in ('run','load','activity'):self.send('stop');e.ignore();return
        if self.inflight:
            self.delivery_status.show();self.delivery_status.setText('公告正在送出，請等待結果後再關閉。');e.ignore();return
        if self.online and not self.demo and any(r['status']=='pending' for r in self.outbox.records()):
            if QMessageBox.question(self,'尚有排程','關閉後將無法定時發送。請於預定時間前重新登入同一帳號。確定關閉？',QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes or self.inflight:
                e.ignore();return
        if self.updates.job=='download':
            self.updates.cancel.set();self.updates.button.setText('正在取消下載…')
            e.ignore();QTimer.singleShot(300,self.close);return
        self.updates.cancel.set()
        self.clock.stop();self.proc.kill();self.proc.waitForFinished(1500);e.accept()

def start():
    app=QApplication(sys.argv);app.setStyle('Fusion');app.setStyleSheet(CSS)
    w=Window('--demo' in sys.argv);w.show()
    if '--login' in sys.argv and not w.demo:QTimer.singleShot(150,lambda:w.send('login'))
    return app.exec()
if __name__=='__main__':sys.exit(start())
