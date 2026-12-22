from datetime import datetime
import json
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication,QWidget,QDialog,QComboBox,QLineEdit,QCheckBox

def personal_panel(host,ui):
    btn,label,layout,Grid,stamp=ui
    class Organizer(QWidget):
        def __init__(self):
            super().__init__(host)
            self.hide()
            self.running=False;self.uncertain=False
            self.cache={}
            self.kind='friends'
            self.selected=set()
            root=layout(self,pad=6,gap=14)
            top=layout(h=True);root.addLayout(top)
            self.title=label('好友整理','orbitTitle');top.addWidget(self.title)
            top.addWidget(label('離線演練' if host.demo else '本人帳號','badge'))
            top.addStretch()
            self.csv_button=btn('匯出',self.export_list);top.addWidget(self.csv_button)
            self.load=btn('載入名單',lambda:self.request('load'),'primary');top.addWidget(self.load)
            self.hint=label('','small');self.hint.setWordWrap(True);root.addWidget(self.hint)
            tools=layout(h=True);root.addLayout(tools)
            self.query=QLineEdit();self.query.setClearButtonEnabled(True);self.query.setPlaceholderText('搜尋名稱、完整 MID 或末六碼');tools.addWidget(self.query,1)
            self.mode=QComboBox();tools.addWidget(self.mode)
            self.sort=QComboBox();tools.addWidget(self.sort)
            self.only=QCheckBox('只看已選');tools.addWidget(self.only)
            self.table=Grid(['選取','名稱','完整 MID','末六碼','人數','最近可見訊息','結果'],[52,215,355,78,55,164,158],1)
            self.table.setAlternatingRowColors(True)
            self.table.horizontalHeader().setMinimumSectionSize(52)
            self.table.setColumnWidth(2, max(350,self.table.fontMetrics().horizontalAdvance('c'+'f'*32)+36))
            root.addWidget(self.table,1)
            self.count=label('','badge');root.addWidget(self.count)
            self.status=label('','small');self.status.setWordWrap(True);root.addWidget(self.status)
            foot=layout(h=True);root.addLayout(foot)
            self.recent=btn('查訊息時間',lambda:self.request('recent'))
            self.clear=btn('清空勾選',self.clear_selected)
            self.halt=btn('停止',self.stop)
            self.parent_key=None
            self.members=btn('查看群組成員',self.enter_group,'primary')
            self.block=btn('封鎖好友',lambda:self.review('block'))
            self.apply=btn('刪除好友',lambda:self.review({'friends':'delete','groups':'leave'}[self.kind]),'danger')
            self.block.setEnabled(False);self.apply.setEnabled(False)
            self.block.setObjectName('friendBlock')
            for b in [self.recent,self.clear,self.halt]:foot.addWidget(b)
            self.anchor=None
            self.table.bind_checks(self.sync_checks)
            foot.addStretch();self.copy_button=self.table.copy_button();foot.addWidget(self.copy_button)
            self.back=btn('返回',self.reject)
            for b in [self.members,self.block,self.apply,self.back]:foot.addWidget(b)
            for i in range(foot.count()):
                b=foot.itemAt(i).widget()
                if b:b.setFixedSize(112,38)
            self.query.textChanged.connect(self.draw);self.mode.currentIndexChanged.connect(self.draw)
            self.sort.currentIndexChanged.connect(self.draw);self.only.toggled.connect(self.draw)
            self.table.clicked.connect(lambda ix:self.toggle(ix) if ix.column()==0 else None)
            self.table.doubleClicked.connect(self.view_clicked)
        def view_clicked(self,ix):
            if self.running or self.kind!='groups' or ix.column()==0 or not ix.isValid():return
            key=self.visible[ix.row()]
            if not self.rows[key]['enabled']:return
            self.parent_key=key;self.switch('members')
        def enter_group(self):
            if self.running or self.kind!='groups' or len(self.selected)!=1 or not self.selected.issubset(self.visible):return
            self.parent_key=next(iter(self.selected))
            self.switch('members')
        def switch(self,kind):
            if self.running:return
            group=kind=='groups'
            self.title.setText('群組整理' if group else '好友整理')
            members=kind=='members'
            self.kind=kind
            self.apply.setObjectName('friendDelete' if kind=='friends' else 'danger')
            self.apply.style().unpolish(self.apply);self.apply.style().polish(self.apply)
            self.members.setVisible(group)
            self.copy_button.show()
            self.block.hide()
            for obj in (self.only,self.clear,self.apply):obj.setVisible(not members)
            self.query.setPlaceholderText('搜尋群員名稱或 MID 末六碼' if members else '搜尋名稱、完整 MID 或末六碼')
            for col in (0,2,6):self.table.setColumnHidden(col,members)
            for obj in [self.recent,self.mode,self.sort]:obj.setVisible(not members)
            self.table.setColumnHidden(5,members)
            self.apply.setText('退出群組' if group else '刪除好友')
            if members:self.title.setText('群組成員')
            self.back.setText('返回群組' if members else '返回')
            self.selected.clear()
            self.rows=self.cache.get(self.kind,{})
            self.hint.setText(('雙擊名稱可查看成員。「退出群組」只會讓自己退出。' if group else '僅列未封鎖好友。封鎖與刪除是兩種不同操作。')+' Shift 連選、Ctrl 加選，自動略過已處理項目。Ctrl+C 複製。')
            self.table.setColumnHidden(4,not group)
            self.mode.clear();self.mode.addItems(['全部','逾 90 天','逾 180 天','逾 365 天','時間未知']+(['5 人以下'] if group else []))
            self.sort.clear();self.sort.addItems(['原始順序','依名稱','最久未更新']+(['人數最少'] if group else []))
            self.only.setChecked(False);self.query.clear()
            if members:
                g=self.cache['groups'][self.parent_key]
                self.hint.setText(f"{g['name']}　｜　不列本人。群員 MID 僅顯示、搜尋及複製末六碼。")
            self.status.setText('切換頁面會清空勾選。資料僅留在本次登入。' if self.rows else '請按右上角「載入名單」。')
            self.draw()
            if self.kind not in self.cache:self.request('load')
        def draw(self,*_):
            q=self.query.text().strip().casefold();mode=self.mode.currentIndex()
            sort=self.sort.currentIndex();now=datetime.now().timestamp()*1000
            items=[]
            for key,r in self.rows.items():
                if q and q not in r['name'].casefold():
                    if q!=r['tag'].casefold() and (self.kind=='members' or q!=r['mid'].casefold()):continue
                if self.only.isChecked() and key not in self.selected:continue
                t=r.get('recent');n=r.get('count')
                if mode in (1,2,3) and (not t or now-t<=[0,90,180,365][mode]*86400000):continue
                if mode==4 and t!=0:continue
                if mode==5 and not (n and n<=5):continue
                checked=key in self.selected
                mark='☑' if checked else '☐' if r['enabled'] else '—'
                vals=(mark,r['name'],'' if self.kind=='members' else r['mid'],r['tag'],str(n or '—'),stamp(t) if t else '未知' if t==0 else '未查詢',r.get('result','—'))
                items.append(([0,r['name'].casefold(),t or float('inf'),n or float('inf')][max(0,sort)],key,(vals,'on' if checked else '' if r['enabled'] else 'off')))
            items.sort(key=lambda i:i[0])
            self.anchor=None
            self.visible=[k for _,k,_ in items]
            pos=self.table.verticalScrollBar().value()
            self.table.m.replace([v for _,_,v in items])
            self.table.verticalScrollBar().setValue(pos)
            self.table.restore_checks({j for j,k in enumerate(self.visible) if k in self.selected})
            self.refresh_actions()
        def export_list(self):
            from csv_export import export_csv
            if self.running:return
            members=self.kind=='members'
            title={'members':'群組成員','groups':'一般群組清單','friends':'好友清單'}[self.kind]
            fields=[('名稱','name'),('MID','mid'),('MID 末六碼','tag')]
            if self.kind=='groups':fields.append(('人數','count'))
            if not members:fields.append(('最近可見訊息','recent'))
            if members:fields=[('名稱','name'),('MID 末六碼','tag')]
            else:fields.append(('結果','result'))
            if self.kind=='friends':
                fields=[('名稱','name'),('完整 MID','mid'),('最近可見訊息','recent')]
            def rows(keys):
                for key in keys:
                    r=self.rows[key]
                    def value(field):
                        v=r.get(field)
                        if field=='recent':return stamp(v) if v else '未知' if v==0 else '未查詢'
                        if field=='tag':return str(v or '')[-6:]
                        return v
                    yield tuple(value(field) for _,field in fields)
            scopes={'目前篩選':lambda:rows(self.visible),'全部':lambda:rows(self.rows)}
            if self.table.isColumnHidden(0):
                scopes['已反白']=lambda:rows(self.visible[i.row()] for i in self.table.selectionModel().selectedRows())
            else:scopes['已勾選']=lambda:rows(k for k in self.rows if k in self.selected)
            export_csv(self,title,[h for h,_ in fields],scopes)
        def refresh_actions(self):
            self.csv_button.setEnabled(bool(self.rows) and not self.running)
            self.count.setText(f'顯示 {len(self.visible):,} / {len(self.rows):,}　·　已勾選 {len(self.selected)}　·　篩選外已勾選 {len(self.selected.difference(self.visible))}')
            self.load.setText('更新名單' if self.kind in self.cache or self.kind=='members' else '載入名單')
            for b in [self.clear,self.recent,self.apply]:b.setEnabled(bool(self.selected) and not self.running)
            if self.kind in ('friends','groups'):
                for button in (self.copy_button,self.apply,self.clear,self.recent):
                    button.setVisible(bool(self.selected))
                self.members.setVisible(self.kind=='groups' and bool(self.selected))
                self.block.setVisible(self.kind=='friends' and bool(self.selected))
            if self.kind=='friends':
                ready=bool(self.selected) and not self.running and all(self.rows.get(k,{}).get('enabled') for k in self.selected)
                self.block.setEnabled(ready);self.apply.setEnabled(ready)
            else:self.block.setEnabled(False)
            self.members.setEnabled(len(self.selected)==1 and self.selected.issubset(self.visible) and not self.running)
            if self.kind=='members':self.count.setText(f'顯示 {len(self.visible):,} / {len(self.rows):,} 人')
            for b in [self.load,self.table]:b.setEnabled(not self.running)
            self.halt.setVisible(self.running)
            for b in [self.mode,self.query,self.sort,self.only]:b.setEnabled(not self.running)
        def sync_checks(self,rows):
            if self.running:return
            self.selected.difference_update(self.visible)
            self.selected.update(self.visible[j] for j in rows if self.rows[self.visible[j]]['enabled'])
            self.table.show_checks(rows)
            self.refresh_actions()
        def toggle(self,ix):
            if self.running or not ix.isValid():return
            j=ix.row();k=self.visible[j]
            if not self.rows[k]['enabled']:return
            if self.anchor is not None and QApplication.keyboardModifiers()&Qt.ShiftModifier:
                a,b=sorted((self.anchor,j))
                self.selected.update(key for key in self.visible[a:b+1] if self.rows[key]['enabled'])
            else:self.selected.symmetric_difference_update({k})
            self.draw()
            if not self.only.isChecked():self.anchor=j
        def clear_selected(self):
            self.selected.clear();self.draw()
        def review(self,action):
            if self.running or not self.selected:return
            if action in ('block','delete') and (self.kind!='friends' or not (self.block if action=='block' else self.apply).isEnabled()):return
            title,warning={'block':('封鎖好友','將封鎖以下好友。'),'delete':('刪除好友','刪除後若要恢復好友關係，需重新加入。'),'leave':('退出群組','只有你會退出，重新加入可能需要邀請。')}[action]
            keys=[k for k in self.rows if k in self.selected]
            d=QDialog(self);d.setWindowTitle('核對名單 · '+title);d.resize(970,490);l=layout(d,pad=20)
            l.addWidget(label(f'{title} · 共 {len(keys)} 筆','title'))
            l.addWidget(label('離線演練，不會影響 LINE。' if host.demo else warning,'warn'))
            table=Grid(['名稱','完整 MID','末六碼','最近可見訊息'],[220,self.table.columnWidth(2),88,165],0)
            table.m.replace([((r['name'],r['mid'],r['tag'],stamp(r.get('recent'))),'') for r in (self.rows[k] for k in keys)])
            l.addWidget(table,1)
            check=QCheckBox((f'我要{title[:2]}以上 {len(keys)} 位好友，已核對篩選外的勾選' if self.kind=='friends' else '已核對以上所有項目，包含篩選外已選項目'));l.addWidget(check)
            foot=layout(h=True);l.addLayout(foot);foot.addStretch();foot.addWidget(btn('取消',d.reject))
            confirm=btn(('模擬' if host.demo else '確認')+title,d.accept,{'block':'friendBlock','delete':'friendDelete'}.get(action,'danger'))
            confirm.setEnabled(False);check.toggled.connect(confirm.setEnabled);foot.addWidget(confirm)
            if d.exec() and check.isChecked() and self.isVisible() and set(keys)==self.selected:self.request(action)
            d.deleteLater()
        def request(self,action):
            if self.running or host.busy:return
            keys=[k for k in self.rows if k in self.selected] if action!='load' else []
            if self.kind=='members' and action=='load':
                self.rows={};self.selected.clear()
            self.running=True;host.busy='personal';host.controls();self.completed=0;self.expected=0 if action=='load' else len(keys);self.uncertain=False
            self.halt.setEnabled(True);self.status.setText('處理中…');self.draw()
            host.proc.write((json.dumps(dict(op='personal',kind=self.kind,action=action,keys=keys,groupKey=self.parent_key))+'\n').encode())
        def handle(self,e):
            if 'progress' in e:self.status.setText(f"載入中　{e['progress']} / {e['total']}")
            if self.kind=='members' and 'count' in e:self.cache['groups'][self.parent_key]['count']=e['count']
            if 'rows' in e:
                self.rows={r['key']:r for r in e['rows']}
                metrics=self.table.fontMetrics()
                if self.kind!='members':
                    width=max((metrics.horizontalAdvance(r['mid']) for r in self.rows.values()),default=0)
                    self.table.setColumnWidth(2,max(342,width+26))
                    self.cache[self.kind]=self.rows
                self.selected.clear();self.mode.setCurrentIndex(0);self.query.clear();self.only.setChecked(False)
            if 'key' in e:
                k=e['key'];r=self.rows[k];self.completed+=1
                if 'result' in e:
                    r.update(enabled=False,result=e['result']);self.selected.discard(k)
                    self.uncertain|='未確認' in e['result']
                else:r['recent']=e['recent']
                self.status.setText(f'處理中　{self.completed} / {self.expected}')
            if e.get('done'):
                self.running=False;host.busy='';host.controls()
                self.status.setText('連線或資料異常，已停止。請核對 LINE。' if e.get('error') else '結果未確認，已停止。請至 LINE 核對。' if self.uncertain else '已停止，未送出的項目保留勾選。' if e.get('stopped') else f'已處理 {self.completed} 筆，請查看各列結果。' if self.expected else f'已讀取 {len(self.rows)} 筆。')
            if e.get('done') or 'key' in e and self.completed%10==0:self.draw()
        def stop(self):
            self.halt.setEnabled(False);self.status.setText('等待目前操作結束…')
            host.proc.write(b'{"op":"stop"}\n')
        def reject(self):
            if self.running:self.stop()
            elif self.kind=='members':self.switch('groups')
            else:host.open_overview()
    return Organizer()
