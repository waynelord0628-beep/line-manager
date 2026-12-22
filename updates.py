"""Stable public Windows releases only. No LINE account data enters this module."""
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
from threading import Event, Thread
from urllib.parse import urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request

from PySide6.QtCore import QObject, Signal, QTimer, QProcess
from PySide6.QtWidgets import QFileDialog, QMessageBox, QPushButton

VERSION = '1.0.0'
REPO = 'waynelord0628-beep/line-manager'
LATEST = f'https://api.github.com/repos/{REPO}/releases/latest'
ASSET = 'LINE-Manager.exe'
MAX_SIZE = 350 * 1024 * 1024


class Redirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        url = urlsplit(newurl)
        if url.scheme != 'https' or url.netloc not in {
            'github.com', 'release-assets.githubusercontent.com', 'objects.githubusercontent.com'
        }:
            raise ValueError('unexpected redirect')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url):
    req = Request(url, headers={'User-Agent': 'LINE-Manager/'+VERSION})
    return build_opener(Redirects()).open(req, timeout=15)


def release(info, current=VERSION):
    tag = info['tag_name']
    if info.get('draft') or info.get('prerelease'):
        return None
    if not re.fullmatch(r'v[0-9]{1,6}\.[0-9]{1,6}\.[0-9]{1,6}',tag):
        raise ValueError('bad tag')
    if tuple(map(int,tag[1:].split('.'))) <= tuple(map(int,current.split('.'))):
        return None
    asset, = [x for x in info['assets'] if x['name']==ASSET]
    url = f'https://github.com/{REPO}/releases/download/{tag}/{ASSET}'
    if (asset['browser_download_url']!=url or not 0<asset['size']<=MAX_SIZE
        or not re.fullmatch('sha256:[a-f0-9]{64}',asset['digest'])):
        raise ValueError('unexpected release')
    return tag,url,asset['size'],asset['digest'][7:]


def sha(path):
    with path.open('rb') as data:
        return hashlib.file_digest(data,'sha256').hexdigest()


def download(info, folder, cancel, progress, opener=fetch):
    tag,url,size,digest = info
    path = Path(folder)/f'LINE-Manager-{tag}.exe'
    if path.exists():
        if not path.is_symlink() and path.is_file() and sha(path)==digest:
            return path
        raise FileExistsError(path)
    tmp = tempfile.NamedTemporaryFile(dir=folder,suffix='.part',delete=False)
    try:
        with tmp, opener(url) as src:
            total = 0
            while not cancel.is_set():
                chunk = src.read(256*1024)
                if not chunk:
                    break
                total += len(chunk)
                if total>size:
                    raise ValueError('size')
                tmp.write(chunk)
                progress(total*100//size)
        if cancel.is_set() or total!=size or sha(Path(tmp.name))!=digest:
            raise ValueError('incomplete')
        # Windows rename fails if another file appeared at the destination.
        os.rename(tmp.name,path)
        return path
    finally:
        Path(tmp.name).unlink(missing_ok=True)


class Updates(QObject):
    finished = Signal(str,object)
    progress = Signal(int)

    def __init__(self,w):
        super().__init__(w)
        self.w = w
        self.info = self.path = None
        self.job = ''
        self.cancel = Event()
        self.button = QPushButton('v'+VERSION+' · 檢查更新')
        self.button.clicked.connect(self.clicked)
        self.finished.connect(self.done)
        self.progress.connect(self.show_percent)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.check)
        if w.demo:
            self.button.setText('v'+VERSION+' · 離線演練')
            self.button.setEnabled(False)
        else:
            QTimer.singleShot(1200,self.check)
            self.timer.start(86400000)

    def check(self):
        if not self.job and not self.path and not self.info and not self.w.demo:
            self.start('check')

    def start(self,kind,folder=None):
        self.job = kind
        self.cancel.clear()
        self.button.setEnabled(kind=='download')
        self.button.setText('檢查中…' if kind=='check' else '取消下載')
        def work():
            try:
                if kind=='check':
                    with fetch(LATEST) as src:
                        result = release(json.loads(src.read(1048576)))
                else:
                    result = download(self.info,folder,self.cancel,self.progress.emit)
            except Exception:
                result = False
            if not self.cancel.is_set() or kind=='download':
                self.finished.emit(kind,result)
        Thread(target=work,daemon=True).start()

    def show_percent(self,n):
        if self.job=='download' and not self.cancel.is_set():
            self.button.setText(f'{n}% · 取消下載')

    def done(self,kind,result):
        self.job = ''
        self.button.setEnabled(True)
        if kind=='check':
            self.info = result or None
            caption = '重試檢查' if result is False else '可更新至 '+result[0] if result else '已是最新版'
        elif result:
            self.path = result
            caption = '開啟新版 '+self.info[0]
            self.button.setToolTip(str(result))
        else:
            caption = '重新下載' if self.cancel.is_set() else '下載或驗證失敗 · 重試'
        self.button.setText('v'+VERSION+' · '+caption)

    def clicked(self):
        if self.job=='download':
            self.cancel.set()
            self.button.setText('正在取消…')
            return
        if self.job:
            return
        if not self.info:
            self.check()
            return
        if not self.path:
            folder = QFileDialog.getExistingDirectory(self.w,'選擇新版儲存資料夾，保留原版')
            if folder:
                self.start('download',folder)
            return
        if self.w.inflight or (self.w.online and any(r['status']=='pending' for r in self.w.outbox.records())):
            QMessageBox.information(self.w,'公告排程','請等公告發送完成或取消排程，再切換版本。')
            return
        if self.w.busy and self.w.busy!='closed':
            QMessageBox.information(self.w,'請稍候','請等目前操作完成後再切換版本。')
            return
        msg = '開啟新版會關閉目前程式並清除未匯出的結果，需重新登入。下次請使用新版檔案。\n'+str(self.path)
        if QMessageBox.question(self.w,'開啟新版',msg,QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:
            return
        try:
            if sha(self.path)!=self.info[3] or self.path.is_symlink():
                raise ValueError()
            started = QProcess.startDetached(str(self.path),[])
            if not (started[0] if isinstance(started,tuple) else started):
                raise OSError()
        except (OSError,ValueError):
            self.path = None
            self.button.setText('無法開啟新版 · 重新下載')
            return
        self.w.close()
