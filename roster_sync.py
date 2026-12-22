from datetime import datetime, timedelta
from PySide6.QtCore import QTimer, QSettings, Qt
from PySide6.QtWidgets import (QApplication, QComboBox, QDialog, QHBoxLayout,
    QLabel, QPushButton, QSpinBox, QVBoxLayout)


class RosterSync:
    def __init__(self, window, app_name):
        self.w = window
        self.settings = None if window.demo else QSettings('Orbit', app_name)
        self.amount, self.unit = 3, '小時'
        if self.settings:
            try:
                amount, unit = self.settings.value('rosterInterval','3 小時').split()
                if unit in ('小時','天') and 0 <= int(amount) <= 9999:
                    self.amount, self.unit = int(amount), unit
            except (ValueError, AttributeError):
                pass
        self.last = {}
        self.loaded = {}
        self.running = False
        self.button = QPushButton()
        self.button.clicked.connect(self.edit)
        self.timer = QTimer(window)
        self.timer.timeout.connect(self.check)
        self.timer.start(15000)
        self.display()

    def display(self):
        self.button.setText(f'每 {self.amount} {self.unit}同步' if self.amount else '手動更新')
        when = self.last.get(self.w.current)
        detail = ''
        if self.amount and when:
            due = when + timedelta(hours=self.amount * (24 if self.unit=='天' else 1))
            detail = f'　下次預計 {due:%Y/%m/%d %H:%M}'
        self.button.setToolTip('設定目前聊天室名單的更新間隔'+detail)

    def edit(self):
        d = QDialog(self.w)
        d.setWindowTitle('名單自動同步')
        root = QVBoxLayout(d)
        root.setContentsMargins(22,20,22,20)
        root.setSpacing(14)
        root.addWidget(QLabel('更新間隔'))
        mode = QComboBox()
        presets = [(0,'小時'),(1,'小時'),(3,'小時'),(6,'小時'),(12,'小時'),(1,'天')]
        mode.addItems(['僅手動更新']+[f'每 {n} {u}' for n,u in presets[1:]]+['自訂間隔'])
        root.addWidget(mode)
        row = QHBoxLayout()
        amount = QSpinBox()
        amount.setRange(1,9999)
        amount.setValue(self.amount or 1)
        amount.setPrefix('每  ')
        amount.setMinimumHeight(36)
        unit = QComboBox()
        unit.addItems(['小時','天'])
        unit.setCurrentText(self.unit)
        row.addWidget(amount,1)
        row.addWidget(unit)
        root.addLayout(row)
        def custom(idx):
            amount.setVisible(idx==len(presets))
            unit.setVisible(idx==len(presets))
        current = (self.amount,self.unit)
        mode.setCurrentIndex(presets.index(current) if current in presets else len(presets))
        mode.currentIndexChanged.connect(custom)
        custom(mode.currentIndex())
        note = QLabel('設定適用所有聊天室，只同步目前已載入的名單。\n從上次載入起算，每天為 24 小時。\n程式關閉時不更新，操作中則延後。')
        note.setObjectName('small')
        root.addWidget(note)
        actions = QHBoxLayout()
        actions.addStretch()
        for text,fn in [('取消',d.reject),('儲存',d.accept)]:
            b = QPushButton(text)
            if text=='儲存':b.setObjectName('primary')
            b.clicked.connect(fn)
            actions.addWidget(b)
        root.addLayout(actions)
        if d.exec():
            idx = mode.currentIndex()
            self.amount,self.unit = presets[idx] if idx<len(presets) else (amount.value(),unit.currentText())
            if self.settings:
                self.settings.setValue('rosterInterval',f'{self.amount} {self.unit}')
                self.settings.sync()
            self.display()
            QTimer.singleShot(0,self.check)
        d.deleteLater()

    def check(self, now=None):
        w = self.w
        if not self.amount or self.running or w.personal_page or w.busy or not w.v or w.current not in self.last:
            return
        if QApplication.activeModalWidget() or QApplication.activePopupWidget() or QApplication.mouseButtons()!=Qt.NoButton:
            return
        elapsed = ((now or datetime.now())-self.last[w.current]).total_seconds()
        if elapsed < self.amount * (86400 if self.unit=='天' else 3600):
            return
        self.running = True
        w.send('load')
        w.status.setText('正在同步目前聊天室名單…')

    def finish(self, kind):
        auto = self.running
        if kind in ('groups','closed'):
            self.last.clear()
            self.loaded.clear()
        elif kind=='rows' or auto:
            # A stopped or failed refresh should not immediately restart.
            self.last[self.w.current] = datetime.now()
            if kind=='rows':
                self.loaded[self.w.current]=self.last[self.w.current]
        self.running = False
        self.display()
        return auto
