"""Local CSV export for explicit, permission-filtered column sets."""
import csv
import io
from datetime import datetime
from pathlib import Path
from PySide6.QtCore import QSaveFile,QIODevice,Qt
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLabel,QComboBox,
                               QPushButton,QFileDialog,QMessageBox)

from PySide6.QtCore import QSettings,QStandardPaths
from PySide6.QtWidgets import QLineEdit

def settings():
    return QSettings('Orbit','ManagerStable')

def downloads():
    folder=QStandardPaths.writableLocation(QStandardPaths.DownloadLocation)
    return Path(folder) if folder else Path.home()/'Downloads'

def folder():
    value=settings().value('export/folder','',type=str)
    return Path(value) if value and Path(value).is_dir() else downloads()

def configure(parent):
    d=QDialog(parent);d.setWindowTitle('設定');d.setMinimumWidth(510)
    box=QVBoxLayout(d);box.setContentsMargins(22,20,22,20);box.setSpacing(14)
    title=QLabel('匯出儲存位置');title.setObjectName('title');box.addWidget(title)
    hint=QLabel('CSV、PDF 和 Excel 共用此位置。每次匯出仍可另選資料夾。')
    hint.setWordWrap(True);box.addWidget(hint)
    field=QLineEdit();field.setReadOnly(True);box.addWidget(field)
    def display(path):
        field.setText(str(path));field.setToolTip(str(path));field.setCursorPosition(len(str(path)))
    display(folder())
    actions=QHBoxLayout();box.addLayout(actions)
    def choose():
        path=QFileDialog.getExistingDirectory(d,'選擇匯出資料夾',field.text())
        if path:display(Path(path))
    def store():
        path=Path(field.text());prefs=settings()
        if path==downloads():prefs.remove('export/folder')
        elif path.is_dir():prefs.setValue('export/folder',str(path))
        else:
            QMessageBox.warning(d,'無法儲存','資料夾不存在，請重新選擇。');return
        prefs.sync()
        if prefs.status()!=QSettings.NoError:
            QMessageBox.warning(d,'無法儲存','無法寫入本機設定。');return
        d.accept()
    def button(text,fn):
        b=QPushButton(text);b.setAutoDefault(False);b.clicked.connect(fn);actions.addWidget(b);return b
    button('選擇資料夾',choose);button('恢復預設下載位置',lambda:display(downloads()))
    actions.addStretch();button('取消',d.reject);button('儲存',store).setObjectName('primary')
    d.exec();d.deleteLater()

def cell(value):
    if value is None:return ''
    if isinstance(value,(int,float)):return value
    text=str(value).replace(chr(0),'')
    first=text.lstrip().lstrip(chr(0xfeff)).lstrip()
    if first.startswith(('=','+','-','@','＝','＋','－','＠')) or text.startswith(('\t','\r','\n')):
        return "'"+text
    return text

def write_csv(path,headers,rows):
    stream=io.StringIO(newline='')
    writer=csv.writer(stream)
    writer.writerow([cell(x) for x in headers])
    for row in rows:
        if len(row)!=len(headers):raise ValueError('columns')
        writer.writerow([cell(x) for x in row])
    data=stream.getvalue().encode('utf-8-sig')
    target=QSaveFile(str(path))
    if not target.open(QIODevice.WriteOnly):raise OSError(target.errorString())
    if target.write(data)!=len(data):
        target.cancelWriting()
        raise OSError(target.errorString())
    if not target.commit():raise OSError(target.errorString())

def export_csv(parent,title,headers,scopes):
    # Snapshot before entering the modal event loop, so the count stays accurate.
    headers=tuple(headers)
    snapshot={name:[tuple(row) for row in provider()] for name,provider in scopes.items()}
    if not any(snapshot.values()):
        QMessageBox.information(parent,'匯出資料','目前沒有可匯出的資料。')
        return
    d=QDialog(parent);d.setWindowTitle('匯出資料');d.setMinimumWidth(430)
    box=QVBoxLayout(d);box.setContentsMargins(22,20,22,20);box.setSpacing(13)
    def note(text,style=''):
        label=QLabel();label.setTextFormat(Qt.PlainText);label.setText(text)
        label.setObjectName(style);label.setWordWrap(True);box.addWidget(label)
        return label
    note(title,'title')
    from table_pdf import STYLES,write_pdf
    formats=QComboBox();formats.setObjectName('exportFormat')
    for index,style in enumerate(STYLES):formats.addItem('PDF  ·  A4 '+style,index)
    formats.addItem('CSV  ·  Excel 可開啟',-1)
    box.addWidget(formats)
    choice=QComboBox();choice.setObjectName('csvScope');box.addWidget(choice)
    for name,rows in snapshot.items():
        choice.addItem(f'{name}　·　{len(rows):,} 筆',name)
    note('欄位　'+'、'.join(headers),'small')
    note('僅匯出目前已載入的資料。已勾選範圍包含篩選外的勾選。' if any('勾選' in k for k in snapshot) else '僅匯出目前已載入的資料。','small')
    note('檔案可能包含個人資料，請妥善保管。','warn')
    foot=QHBoxLayout();box.addLayout(foot);foot.addStretch()
    cancel=QPushButton('取消');cancel.clicked.connect(d.reject);foot.addWidget(cancel)
    save=QPushButton('選擇儲存位置');save.setObjectName('primary')
    save.clicked.connect(d.accept);foot.addWidget(save)
    def refresh():
        save.setEnabled(bool(snapshot[choice.currentData()]))
    choice.currentIndexChanged.connect(refresh);refresh()
    try:
        if not d.exec():return
        scope=choice.currentData();rows=snapshot[scope]
        if not rows:return
        layout=formats.currentData()
        ext='csv' if layout<0 else 'pdf'
        suffix='' if layout<0 else '_'+STYLES[layout]
        filename=f'{title}_{scope}{suffix}_{datetime.now():%Y%m%d_%H%M%S}.{ext}'
        path,_=QFileDialog.getSaveFileName(parent,'儲存 '+ext.upper(),str(folder()/filename),f'{ext.upper()} (*.{ext})')
        if not path:return
        if not path.lower().endswith('.'+ext):
            path+='.'+ext
            if Path(path).exists() and QMessageBox.question(parent,'檔案已存在','要覆寫同名檔案嗎？',QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
        try:
            if layout<0:write_csv(path,headers,rows)
            else:write_pdf(path,title,scope,headers,rows,layout)
        except (OSError,ValueError,csv.Error,RuntimeError):
            QMessageBox.warning(parent,'匯出失敗','無法寫入檔案。請確認檔案未被占用，或選擇其他儲存位置。')
            return
        QMessageBox.information(parent,'匯出完成',f'已儲存 {len(rows):,} 筆資料。')
    finally:d.deleteLater()
