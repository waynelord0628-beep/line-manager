"""Build the portable Windows application."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QImage, QColor
from light import Orbit

os.chdir(Path(__file__).resolve().parent)
node=shutil.which('node.exe')
if not node or subprocess.check_output([node,'-p','process.arch'],text=True).strip()!='x64':
    raise SystemExit('Node.js x64 required')
subprocess.run([shutil.which('npm.cmd'),'run','build'],check=True)
Path('build').mkdir(exist_ok=True)
app=QApplication(['icon','-platform','offscreen'])
orb=Orbit()
orb.resize(256,256)
image=QImage(256,256,QImage.Format_ARGB32)
image.fill(QColor('#f7f3ef'))
orb.render(image)
if not image.save('build/orbit.ico'):
    raise RuntimeError('Failed to save icon')
subprocess.run([sys.executable,'-m','PyInstaller','--noconfirm','--onefile','--windowed',
    '--distpath',os.environ.get('COMMUNITY_DIST','dist'),
    '--noupx','--name','LINE-Manager','--specpath','build',
    '--icon',str(Path('build/orbit.ico').resolve()),
    '--add-binary',node+';.',
    '--add-data',str(Path('connector.mjs').resolve())+';.',
    '--exclude-module','tkinter','--exclude-module','numpy','--exclude-module','pandas','--exclude-module','matplotlib',
    '多人管理.pyw'],check=True)
