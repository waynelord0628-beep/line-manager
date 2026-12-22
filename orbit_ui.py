"""Orbit native dashboard. No web view or network assets."""
import json, math
from datetime import datetime,timezone,timedelta
from PySide6.QtCore import Qt,QDate,QRectF,QPointF,QSize,QTimer
from PySide6.QtGui import QColor,QPen,QPainter,QPainterPath,QFont,QLinearGradient,QRadialGradient,QIcon,QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QWidget,QPushButton,QFrame,QLabel,QVBoxLayout,QHBoxLayout,
    QGridLayout,QComboBox,QScrollArea,QDateEdit,QToolTip,QSizePolicy)

CARDS=('#8056d8','#ed5266','#f28a23','#148c89')
CARD_TINT=('#eee8ff','#ffe5eb','#fff0dc','#daf5ef')
RING=('#c44161','#158d87','#7960d5','#e69324')
CORAL=CARDS[1]
ICON_INDEX={'chat':2,'overview':0,'people':3,'trend':1,'megaphone':2,'groups':0,'user':1}
ICONS={
'settings':'M3 5h4m4 0h10M3 12h10m4 0h4M3 19h4m4 0h10M7 5a2 2 0 1 0 4 0a2 2 0 1 0 -4 0M13 12a2 2 0 1 0 4 0a2 2 0 1 0 -4 0M7 19a2 2 0 1 0 4 0a2 2 0 1 0 -4 0',
'overview':'M4 20v-7h3v7z M11 20V8h3v12z M18 20V3h3v17z',
'people':'M2 20v-2q0-5 7-5t7 5v2 M9 3a4 4 0 1 0 .1 0 M16 4q6 3 0 7 M18 14q4 1 4 6',
'trend':'M2 18l7-8 5 4 7-10 M15 4h6v6',
'megaphone':'M3 9h6l11-5v16L9 15H3z M9 9v6 M5 15l2 6h3l-2-6',
'chat':'M5 17a9 8 0 1 1 5 2l-6 2z M8 9h8M8 13h5',
'swap':'M3 7h17l-4-4 M21 17H4l4 4',
'moon':'M21 15A10 10 0 0 1 9 3a9 9 0 1 0 12 12z',
'groups':'M2 4h15v11H9l-5 4v-4H2z M19 8h3v12h-3v2l-4-2h-4v-3',
'user':'M12 3a4 4 0 1 0 .1 0 M4 21q0-7 8-7t8 7',
 'update':'M4 12a8 8 0 1 1 2 5 M4 5v7h7',
'calendar':'M3 5h18v16H3z M3 10h18 M8 3v4 M16 3v4'}
def ico(key,color):
    pic=QPixmap(48,48);pic.fill(Qt.transparent)
    p=QPainter(pic)
    svg=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{ICONS[key]}" fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    QSvgRenderer(svg.encode()).render(p);p.end()
    return QIcon(pic)

def row(widget=None,pad=0,gap=9,vertical=False):
    l=(QVBoxLayout if vertical else QHBoxLayout)(widget)
    l.setContentsMargins(pad,pad,pad,pad);l.setSpacing(gap)
    return l
def button(name,fn,style=''):
    b=QPushButton(name);b.setObjectName(style);b.clicked.connect(lambda:fn())
    b.setCursor(Qt.PointingHandCursor);return b
def text(p,x,y,w,h,value,size=12,bold=False,color=None,align=Qt.AlignLeft):
    f=QFont('Microsoft JhengHei UI');f.setPixelSize(size);f.setBold(bold);p.setFont(f)
    if color:p.setPen(QColor(color))
    p.drawText(QRectF(x,y,w,h),int(align|Qt.AlignVCenter),str(value))
def rect(p,x,y,w,h,r,c):
    p.setPen(Qt.NoPen);p.setBrush(QColor(c));p.drawRoundedRect(QRectF(x,y,w,h),r,r)
def fontlabel(title,style):
    v=QLabel(title);v.setObjectName(style);return v
def qdate(n):return QDate(1970,1,1).addDays(n)
def today():
    t=datetime.now(timezone(timedelta(hours=8)))
    return QDate(t.year,t.month,t.day)
def asday(d):return QDate(1970,1,1).daysTo(d)

class Logo(QWidget):
    def __init__(self):
        super().__init__();self.setFixedHeight(78);self.dark=False
    def paintEvent(self,e):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing)
        factor=min(1,self.width()/151,self.height()/68)
        p.translate(0,(self.height()-68*factor)/2);p.scale(factor,factor)
        p.save();p.translate(32,35);p.rotate(-36)
        p.setPen(QPen(QColor('#ff6140'),2));p.drawEllipse(QRectF(-33,-8,66,16))
        g=QRadialGradient(-7,-14,39)
        for stop,c in [(0,'#ffbd74'),(.58,'#ff5936'),(1,'#b91235')]:g.setColorAt(stop,QColor(c))
        p.setBrush(g);p.setPen(Qt.NoPen);p.drawEllipse(QPointF(),22,22)
        p.setBrush(Qt.NoBrush);p.setPen(QPen(QColor('white'),2.4));p.drawArc(QRectF(-30,-8,60,16),180*16,180*16)
        p.restore();text(p,50,1,20,22,'✦',16,True,'#ff6832')
        text(p,68,8,118,38,'LINE',30,True,'#ffe3dc' if self.dark else '#450619')
        text(p,69,45,112,22,'管理後台',14,True,'#e7c1bd' if self.dark else '#6d3441')
        p.end()

class NavButton(QPushButton):
    def paintEvent(self,event):
        from PySide6.QtWidgets import QStyle,QStyleOptionButton,QStylePainter
        from PySide6.QtGui import QPalette
        opt=QStyleOptionButton();self.initStyleOption(opt)
        icon=self.icon();opt.icon=QIcon();opt.text=''
        painter=QStylePainter(self)
        painter.drawControl(QStyle.CE_PushButton,opt)
        painter.drawPixmap(14,(self.height()-22)//2,22,22,icon.pixmap(QSize(44,44),QIcon.Normal if self.isEnabled() else QIcon.Disabled))
        painter.setPen(opt.palette.color(QPalette.ButtonText))
        painter.drawText(46,0,self.width()-50,self.height(),Qt.AlignLeft|Qt.AlignVCenter,self.text())
        painter.end()

class Sidebar(QFrame):
    def __init__(self,w,css):
        super().__init__();self.w=w;self.css=css;self.dark=False;self.setObjectName('orbitNav')
        self.setFixedWidth(193);self.nav=row(self,10,8,True);self.logo=Logo();self.nav.addWidget(self.logo)
        self.buttons={}
        self.add('overview','社群總覽',w.open_overview)
        self.add('people','成員管理',w.back_to_members)
        self.add('trend','活躍分析',w.dashboard)
        if hasattr(w,'open_announcements'):
            self.add('megaphone','公告中心',w.open_announcements)
            self.add('chat','社群整理',w.open_directory)
            self.add('groups','群組整理',lambda:w.open_personal('groups'))
            self.add('user','好友整理',lambda:w.open_personal('friends'))
        self.nav.addStretch()
        from csv_export import configure
        self.add('settings','設定',lambda:configure(w))
        self.add('moon','深色模式',self.switch)
        w.updates.button.setIcon(ico('update','#865399'))
        w.updates.button.setIconSize(QSize(21,21))
        self.nav.addWidget(w.updates.button)
        self.apply()
    def fit(self,width,height):
        narrow=width<1060
        size=152 if narrow else 193
        self.setFixedWidth(size)
        self.nav.setSpacing(3 if height<560 else 4 if height<620 else 8)
        self.logo.setFixedHeight(52 if height<560 else 78)
        for button in self.buttons.values():
            button.setFixedSize(size-20,36 if height<560 else 41 if height<620 else 46)
        update=self.w.updates.button
        update.setFixedWidth(size-20)
        update.setIconSize(QSize(0,0) if narrow else QSize(21,21))
    def add(self,key,title,fn):
        b=NavButton(title);b.setObjectName('orbitNavItem');b.clicked.connect(lambda:fn())
        b.setCursor(Qt.PointingHandCursor);b.setFixedHeight(46);b.setFixedWidth(self.width()-20)
        b.setIconSize(QSize(21,21));self.buttons[key]=b;self.nav.addWidget(b)
    def select(self,key):
        if getattr(self,'_active',None)==(key,self.dark):return
        self._active=(key,self.dark)
        personal=key in ('groups','user')
        theme='dark' if self.dark else key if personal else 'main'
        if getattr(self,'_theme',None)!=theme:
            self._theme=theme
            style=STYLE
            if self.dark:style+=DARK
            elif personal:style+=PERSONAL.replace('@tint','#ffe5e9' if key=='groups' else '#def5ef')
            self.w.setStyleSheet(self.css+'\n'+style)
        colors=RING if personal else CARDS
        for k,b in self.buttons.items():
            active=k==key
            b.setProperty('active',active)
            b.setIcon(ico(k,('#ffae95' if active else '#f1e0dc') if self.dark else (colors[ICON_INDEX[k]] if k in ICON_INDEX else '#4b2631')))
            b.style().unpolish(b);b.style().polish(b)
    def switch(self):
        self.dark=not self.dark;self.apply()
    def apply(self):
        self.logo.dark=self.dark;self.logo.update()
        self.buttons['moon'].setText('淺色模式' if self.dark else '深色模式')
        self.select(self.w.personal_page or ('overview' if self.w.overview_mode else 'trend' if self.w.view_analysis else 'people'))
        self.w.board.update_cards()

STYLE="""
QWidget#base {background:#f7f6fb}
QFrame#orbitNav {background:#fff;border-right:1px solid #e6e1ee}
QPushButton#orbitNavItem {text-align:left;padding:6px 11px;font-size:16px;border:none;background:transparent}
QPushButton#orbitNavItem:hover {background:#fff2eb}
QPushButton#orbitNavItem[active="true"]{background:#eee8ff;color:#6e42bf}
QPushButton#orbitNavItem:disabled {color:#ab9999}
QPushButton#version {text-align:left;font-size:12px;padding:5px 11px;border:none;background:transparent;color:#92404b}
QLabel#orbitTitle {font-weight:800;color:#30243f;font-size:28px}
QLabel#section {font-weight:700;color:#30243f;font-size:17px}
QFrame#panel {background:white;border:1px solid #e6e1ee;border-radius:15px}
QPushButton#period {padding:5px 14px;border-radius:15px}
QPushButton#period:checked,QPushButton#primary{background:#6e42bf;color:white;border-color:#6e42bf}
QComboBox#mini,QDateEdit {padding:4px 8px;min-height:20px;background:white;border:1px solid #e6d9d5;border-radius:8px}
QScrollArea#canvas,QWidget#content {background:transparent;border:none}
QPushButton#stop:disabled{color:#968784;background:#f3eeeb;border-color:#e8ddd9}
"""
PERSONAL="""
QWidget#base {background:#fdf8f0}
QFrame#orbitNav {border-right:1px solid #eee2d5}
QHeaderView::section {background:@tint;color:#392832;font-weight:bold}
QPushButton#orbitNavItem[active="true"],QLabel#badge {background:@tint;color:#392832}
QTableView {alternate-background-color:#fdf8f0;color:#392832}
QLabel#orbitTitle {color:#392832}
QPushButton#primary {background:#a1274b;border-color:#a1274b}
"""
DARK="""
QTableView {alternate-background-color:#382d33}
*{color:#faeae5}
QWidget#base,QDialog {background:#211a1e}
QFrame#panel,QFrame#card,QFrame#orbitNav,QPushButton,QLineEdit,QComboBox,QDateEdit,QComboBox#mini,QPushButton#period,QPlainTextEdit,QTableView,QListWidget,QAbstractItemView,QHeaderView::section{background:#30262b;color:#f7dfd8;border-color:#543e46}
QPushButton#orbitNavItem[active="true"],QPushButton#orbitNavItem:hover,QPushButton:hover{background:#633641;color:#ffdec9}
QPushButton#period:checked,QPushButton#primary,QPushButton#danger{background:#9c2042;color:white}
QLabel#section,QLabel#orbitTitle,QLabel#title,QLabel#hero,QLabel#num {color:#ffe4d9}
QLabel#small,QPushButton#version,QPushButton#link {color:#d6b4ae}
QLabel#warn {color:#ff9b7e}
QLabel#badge {background:#663441;color:#ffdac9}
QPushButton:disabled {color:#ae9499;background:#30272a}
"""
def spark(p,points,base,color=CORAL):
    if not points:return
    path=QPainterPath(points[0])
    for a,b in zip(points,points[1:]):
        x=(a.x()+b.x())/2
        path.cubicTo(x,a.y(),x,b.y(),b.x(),b.y())
    area=QPainterPath(path);area.lineTo(points[-1].x(),base);area.lineTo(points[0].x(),base);area.closeSubpath()
    g=QLinearGradient(0,min(pt.y() for pt in points),0,base+1)
    g.setColorAt(0,QColor('#48'+color[1:]));g.setColorAt(1,QColor('#05'+color[1:]))
    p.fillPath(area,g);p.setBrush(Qt.NoBrush);p.setPen(QPen(QColor(color),2.25));p.drawPath(path)
    if len(points)==1:p.setBrush(QColor(color));p.drawEllipse(points[0],3,3)

class Plot(QWidget):
    def __init__(self,board,key):
        super().__init__();self.board=board;self.key=key;self.hover=-1;self.setMouseTracking(True)
        self.setMinimumHeight(104 if isinstance(key,int) else 144)
        self.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Expanding)
        self.hits=[]
    def leaveEvent(self,e):
        self.hover=-1;self.update();QToolTip.hideText()
    def mouseMoveEvent(self,e):
        for j,(box,tip,target) in enumerate(self.hits):
            if box.contains(e.position()):
                self.hover=j;self.update();self.setCursor(Qt.PointingHandCursor if target is not None else Qt.ArrowCursor)
                QToolTip.showText(e.globalPosition().toPoint(),tip,self)
                return
        self.leaveEvent(e)
    def mousePressEvent(self,e):
        if e.button()!=Qt.LeftButton:return
        for box,tip,target in self.hits:
            if box.contains(e.position()) and target is not None:
                if self.key=='rank':self.board.locate(target)
                if self.key=='trend':self.board.set_days(*target)
                return
    def paintEvent(self,e):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing)
        try:self.draw(p)
        finally:p.end()
    def draw(self,p):
        b=self.board;d=b.data;key=self.key;w,h=self.width(),self.height()
        self.hits=[]
        dark=getattr(getattr(b.w,'sidebar',None),'dark',False)
        ink,muted,line,paper=('#ffe7df','#dcbab4','#513a42','#30262b') if dark else ('#30243f','#786e82','#e6e1ee','#ffffff')
        if isinstance(key,int):
            p.setBrush(QColor(paper));p.setPen(QPen(QColor(line),1));p.drawRoundedRect(QRectF(.5,.5,w-1,h-1),14,14)
            rect(p,13,13,32,32,9,'#693744' if dark else CARD_TINT[key])
            ico(['people','chat','chat','swap'][key],CARDS[key]).paint(p,19,19,20,20)
            text(p,54,13,w-56,23,['成員總數','發言人數','訊息總數','加入 / 離開'][key],14,True,ink)
            vals=d['totals'] if d else [0]*4
            value=[f'{len(b.w.rows):,}' if b.w.v else '—',f'{vals[1]:,}',f'{vals[0]:,}',f'{vals[2]:,} / {vals[3]:,}'][key]
            if not d and key:value='—'
            text(p,53,34,w-54,37,value,min(29,int((w-54)/max(len(value)*.62,1))),True,ink)
            cap=['目前名單','目前成員','去重後','可見事件'][key]
            if d and key in (1,2) and d['previous']:
                before=d['previous'][2-key];cur=vals[2-key]
                if before:cap=f'較前期 {(cur/before-1)*100:+.1f}%'
            text(p,16,h-31,w-20,20,cap,11,False,muted)
            if d and w>174:
                values=[(x[2]-x[3] if key==0 else x[2-key] if key<3 else x[2]+x[3]) for x in d['series']]
                if key==0:
                    for i in range(1,len(values)):values[i]+=values[i-1]
                stride=max(1,math.ceil(len(values)/22))
                values=[sum(values[i:i+stride])/len(values[i:i+stride]) for i in range(0,len(values),stride)]
                span=min(92,w-114)
                spark(p,[QPointF(w-span-14+i*span/max(1,len(values)-1),h-15-(v-min(values))*23/max(1,max(values)-min(values))) for i,v in enumerate(values)],h-9,CARDS[key])
            return
        if not d:
            text(p,0,0,w,h,'尚未載入統計',13,False,muted,Qt.AlignCenter);return
        if key=='trend':
            step=[1,7,30][b.period.currentIndex()]
            series=d['series'];n=len(series)
            step=max(step,math.ceil(n/max(1,w//3)))
            values=[sum(x[0] for x in series[i:i+step]) for i in range(0,n,step)]
            top=max(4,max(values));scale=10**max(0,len(str(top))-2);top=math.ceil(top/(4*scale))*4*scale
            base=h-27;left=45;right=w-18;dx=(right-left)/max(1,len(values)-1)
            for i in range(5):
                y=base-(base-11)*i/4
                text(p,0,y-9,left-7,18,f'{int(top*i/4):,}',11,False,muted,Qt.AlignRight)
                p.setPen(QPen(QColor(line),1,Qt.DashLine));p.drawLine(QPointF(left,y),QPointF(right,y))
            points=[QPointF(left+dx*i if len(values)>1 else (left+right)/2,base-(base-11)*v/top) for i,v in enumerate(values)]
            spark(p,points,base)
            for i,pt in enumerate(points):
                a=d['start']+i*step;end=min(a+step-1,d['end'])
                if i%max(1,math.ceil(len(values)/max(2,w//70)))==0:
                    text(p,pt.x()-22,base+3,44,21,qdate(a).toString('MM/dd'),11,False,muted,Qt.AlignCenter)
                desc=qdate(a).toString('yyyy/MM/dd')+(' – '+qdate(end).toString('MM/dd') if end>a else '')
                self.hits.append((QRectF(max(left-10,pt.x()-dx/2),0,min(right+10,pt.x()+dx/2)-max(left-10,pt.x()-dx/2),base+4),desc+f'　{values[i]:,} 則',(a,end)))
                if self.hover==i:
                    p.setPen(QPen(QColor(CORAL),1,Qt.DashLine));p.drawLine(pt,QPointF(pt.x(),base))
                    p.setBrush(QColor(CORAL));p.setPen(QPen(QColor(paper),2));p.drawEllipse(pt,5,5)
        elif key=='ring':
            total=d['totals'][0];diam=min(w*.445,h-8,205);x=diam/2+3;y=h/2
            r=diam*.411;thick=diam*.17;angle=90*16
            for i,(v,title) in enumerate(zip(d['kinds'],['一般訊息','圖片','貼圖','其他'])):
                a=round(v*5760/max(total,1))
                pen=QPen(QColor(RING[i]),thick+(4 if self.hover==i else 0));pen.setCapStyle(Qt.FlatCap)
                p.setPen(pen);p.setBrush(Qt.NoBrush);p.drawArc(QRectF(x-r,y-r,r*2,r*2),angle,-a);angle-=a
                left=diam+14;pos=y+(i-1.5)*min(h/5,37)
                rect(p,left,pos-5,10,10,3,RING[i])
                text(p,left+15,pos-11,64,22,title,12,False,ink)
                text(p,left+65,pos-11,w-left-68,22,f'{v/max(1,total):.1%}   {v:,}' if w-left>=177 else f'{v:,}',12,True,ink,Qt.AlignRight)
                self.hits.append((QRectF(left,pos-14,w-left,28),f'{title}　{v:,} 則　{v/max(1,total):.1%}',None))
            text(p,0,y-22,2*x,18,'訊息總數',11,False,muted,Qt.AlignCenter)
            text(p,0,y-4,2*x,28,f'{total:,}',min(21,int(diam/8)),True,ink,Qt.AlignCenter)
        elif key=='heat':
            dx=(w-35)/24;dy=(h-41)/7;cap=max(d['heat']) or 1
            for i,n in enumerate(d['heat']):
                dow,hr=divmod(i,24);x=32+dx*hr;y=dow*dy
                day='週'+'一二三四五六日'[dow]
                if not hr:text(p,0,y,30,dy,day,11,False,muted)
                if dow==6 and (dx>=18 or hr%2==0):text(p,x-3,y+dy,dx+5,16,f'{hr:02}',10,False,muted,Qt.AlignCenter)
                q=(n/cap)**.65
                a=QColor('#4f3039' if dark else '#fff3d9');z=QColor('#ed4373')
                tint=QColor(*[round(v+(u-v)*q) for v,u in zip(a.getRgb()[:3],z.getRgb()[:3])])
                rect(p,x,y,dx-2,dy-2,3,tint)
                self.hits.append((QRectF(x,y,dx,dy),f'{day} {hr:02}:00　{n:,} 則',None))
            text(p,30,h-20,w-30,19,'台灣時間',11,False,muted)
            text(p,w-173,h-20,36,19,'較低',11,False,muted)
            g=QLinearGradient(w-140,0,w-37,0);g.setColorAt(0,a);g.setColorAt(1,z)
            p.setPen(Qt.NoPen);p.setBrush(g);p.drawRoundedRect(QRectF(w-140,h-14,103,7),3,3)
            text(p,w-30,h-20,30,19,'較高',11,False,muted)
        else:
            limit=[5,10,20][b.limit.currentIndex()]
            text(p,4,0,32,20,'#',12,False,muted);text(p,43,0,80,20,'成員',12,False,muted)
            text(p,w-143,0,68,20,'發言數',12,False,muted,Qt.AlignRight)
            text(p,w-73,0,66,20,'佔比',12,False,muted,Qt.AlignRight)
            if not d['rank']:text(p,0,20,w,h-20,'期間內查無成員發言',13,False,muted,Qt.AlignCenter)
            dy=(h-22)/limit
            for i,(ident,n) in enumerate(d['rank'][:limit]):
                if ident not in b.w.rows:continue
                name=b.w.rows[ident]['name'];y=22+i*dy;mid=y+dy/2
                if i==self.hover:rect(p,0,y,w,dy,5,'#553339' if dark else '#fff0e8')
                p.setPen(QPen(QColor(line),.65));p.drawLine(0,int(y),w,int(y))
                text(p,4,y,25,dy,i+1,13,True,['#dc890e','#9b919d','#c56740'][i] if i<3 else muted)
                rr=min(13,dy*.39)
                rect(p,32,mid-rr,rr*2,rr*2,rr,CARDS[i%4])
                text(p,32,mid-rr,rr*2,rr*2,name.split('～')[-1][:1],11,True,'#ffffff',Qt.AlignCenter)
                text(p,66,y,w-210,dy,p.fontMetrics().elidedText(name,Qt.ElideMiddle,max(40,w-222)),12,True,ink)
                text(p,w-143,y,68,dy,f'{n:,}',12,True,ink,Qt.AlignRight)
                text(p,w-73,y,66,dy,f"{n/max(1,d['totals'][0]):.1%}",12,False,muted,Qt.AlignRight)
                self.hits.append((QRectF(0,y,w,dy),name+' · 點選查看成員',ident))

class Overview(QWidget):
    def __init__(self,w):
        super().__init__();self.w=w;self.data=None;self.ticket=0;self.days=90;self.plots=[]
        l=row(self,0,9,True)
        bar=row();l.addLayout(bar)
        bar.addWidget(fontlabel('社群總覽','orbitTitle'));bar.addStretch()
        self.hint=fontlabel('選擇聊天室後載入總覽','small');bar.addWidget(self.hint)
        self.run=button('載入總覽',w.load_overview,'primary');bar.addWidget(self.run)
        options=row();l.addLayout(options)
        self.periods={}
        for days in [7,30,90,365,0,-1]:
            title=f'{days} 天' if days>0 else '全部' if not days else '自訂區間'
            b=button(title,lambda days=days:self.range(days),'period');b.setCheckable(True)
            b.setChecked(days==90);self.periods[days]=b;options.addWidget(b)
        self.dates=QWidget();r=row(self.dates,0,4);options.addWidget(self.dates)
        self.start=QDateEdit(today().addDays(-29));self.end=QDateEdit(today())
        for field in (self.start,self.end):
            field.setDisplayFormat('yyyy/MM/dd');field.setCalendarPopup(True)
            field.setMinimumDate(QDate(2010,1,1));field.setMaximumDate(today());r.addWidget(field)
        r.addWidget(button('套用',self.request,'link'));self.dates.hide()
        options.addStretch()
        scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setObjectName('canvas');scroll.setFrameShape(QFrame.NoFrame)
        l.addWidget(scroll,1)
        content=QWidget();content.setObjectName('content');scroll.setWidget(content)
        grid=row(content,2,12,True)
        cards=row(None,0,12);grid.addLayout(cards)
        for i in range(4):
            chart=Plot(self,i);chart.setFixedHeight(109);self.plots.append(chart);cards.addWidget(chart,1)
        self.period=QComboBox();self.period.addItems(['每日','每 7 天','每 30 天'])
        self.limit=QComboBox();self.limit.addItems(['前 5 名','前 10 名','前 20 名'])
        for pairs in [(('trend','發言趨勢',60,self.period),('ring','訊息類型',40,None)),(('heat','活躍時段',55,None),('rank','發言排行榜',45,self.limit))]:
            panels=row(None,0,12);grid.addLayout(panels,1)
            for key,title,size,extra in pairs:
                frame=QFrame();frame.setObjectName('panel');panels.addWidget(frame,size)
                body=row(frame,14,7,True)
                top=row();body.addLayout(top);top.addWidget(fontlabel(title,'section'));top.addStretch()
                if extra:
                    extra.setObjectName('mini');top.addWidget(extra)
                chart=Plot(self,key);body.addWidget(chart,1);self.plots.append(chart)
                if key=='rank':self.rank=chart
        self.period.currentIndexChanged.connect(self.update_cards)
        self.limit.currentIndexChanged.connect(self.resize_rank)
    def resize_rank(self):
        self.rank.setMinimumHeight([151,308,578][self.limit.currentIndex()]);self.update_cards()
    def update_cards(self,*args):
        for c in self.plots:c.hover=-1;c.update()
    def locate(self,ident):
        if ident not in self.w.rows:return
        self.w.back_to_members()
        self.w.only.setChecked(False);self.w.search.setText(self.w.pmid(ident))
        if ident in self.w.visible:self.w.grid.scrollTo(self.w.grid.m.index(self.w.visible.index(ident),0))
    def set_days(self,a,b):
        self.start.setDate(qdate(a));self.end.setDate(qdate(b));self.range(-1);self.request()
    def range(self,n):
        self.days=n
        for v,b in self.periods.items():b.setChecked(v==n)
        self.dates.setVisible(n==-1)
        if n!=-1:self.request()
    def clear(self):
        self.ticket+=1;self.data=None
        self.hint.setText('選擇聊天室並載入名單後，即可分析活躍度。')
        self.update_cards()
    def request(self):
        w=self.w
        if not w.v or w.v not in w.analyses:
            self.clear()
            if w.v:self.hint.setText('此聊天室尚無統計，按「載入總覽」開始讀取。')
            return
        self.ticket+=1;self.end.setMaximumDate(today());self.start.setMaximumDate(today())
        last=asday(today());first=last-self.days+1
        if self.days==0:first=last=None
        if self.days==-1:
            first,last=asday(self.start.date()),asday(self.end.date())
            if first>last:
                self.hint.setText('開始日期不能晚於結束日期。');return
        self.hint.setText('正在讀取本機統計…')
        w.proc.write((json.dumps(dict(op='overview',index=w.current,v=w.v,ticket=self.ticket,start=first,end=last))+'\n').encode())
    def receive(self,e):
        if e['v']!=self.w.v or e['index']!=self.w.current or e['ticket']!=self.ticket:return
        self.data=d=e['data']
        if not d:self.hint.setText('無法讀取本機統計，請重新更新。')
        else:
            title=qdate(d['start']).toString('yyyy/MM/dd')+' – '+qdate(d['end']).toString('yyyy/MM/dd')
            if d['gap']:title+='　·　紀錄可能不完整'
            elif d['first']>d['start']:title+='　·　最早紀錄 '+qdate(d['first']).toString('yyyy/MM/dd')
            self.hint.setText(title)
        self.update_cards()
