"""Print local export snapshots with the same column permissions as CSV."""
from datetime import datetime
from PySide6.QtCore import QSaveFile,QIODevice,QMarginsF,QPointF,QRectF,Qt
from PySide6.QtGui import QPdfWriter,QFont,QColor,QPageSize,QPageLayout,QPainter,QTextLayout,QTextOption

STYLES=('橫式全欄',)

def write_pdf(path,title,scope,headers,rows,style):
    file=QSaveFile(str(path))
    if not file.open(QIODevice.WriteOnly):raise OSError(file.errorString())
    try:
        _render(file,[(title,scope,headers,rows)],style)
        if not file.commit():raise OSError(file.errorString())
    except Exception:
        file.cancelWriting()
        raise

def _render(file,sections,style):
    pdf=QPdfWriter(file)
    pdf.setTitle('LINE 管理後台｜'+sections[0][0]);pdf.setCreator('LINE 管理後台')
    pdf.setResolution(144)
    pdf.setPageLayout(QPageLayout(QPageSize(QPageSize.A4),QPageLayout.Landscape,QMarginsF(0,0,0,0),QPageLayout.Point))
    p=QPainter(pdf)
    if not p.isActive():raise OSError('PDF')
    p.setRenderHint(QPainter.Antialiasing)
    W,H=pdf.width(),pdf.height()
    margin=60;usable=W-margin*2;bottom=H-104
    accent='#593DA8'
    ink='#202137';muted='#59617A';rule='#DDE1EB'
    stamp=datetime.now().strftime('%Y/%m/%d   %H:%M')
    def font(n,bold=False):
        f=QFont('Microsoft JhengHei');f.setPixelSize(n);f.setBold(bold);return f
    def rect(x,y,w,h,c):p.fillRect(QRectF(x,y,w,h),QColor(c))
    def text(x,y,t,size=20,color=ink,b=False):
        p.setPen(QColor(color));p.setFont(font(size,b));p.drawText(QPointF(x,y),str(t))
    def wrap(v,width,size,bold=False):
        string=str(v if v is not None else '').replace('\r\n','\n').replace('\r','\n').replace('\n','\u2028').replace('\t','  ')
        layout=QTextLayout(string,font(size,bold),pdf)
        option=QTextOption();option.setAlignment(Qt.AlignLeft|Qt.AlignAbsolute);option.setWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)
        layout.setTextOption(option);layout.beginLayout();lines=[]
        while True:
            line=layout.createLine()
            if not line.isValid():break
            line.setLineWidth(width-4);lines.append(line)
        layout.endLayout()
        return layout,lines
    def weights(fields):
        def weight(k):
            if k in ('7 天','30 天','90 天','總計'):return 68
            if '末六' in k or '末八' in k:return 79
            if k in ('MID','PMID','完整 MID'):return 232
            if k in ('名稱','社群暱稱','來源聊天室','發送對象','說明','所屬社群'):return 175
            if '時間' in k or '發言' in k or '訊息' in k or k=='加入聊天室':return 111
            return 84
        ws=[weight(k) for k in fields]
        return [usable*v/sum(ws) for v in ws]
    page=0;y=0
    def start():
        nonlocal page,y
        if page and not pdf.newPage():raise OSError('page')
        page+=1
        rect(margin,46,9,23,accent);text(margin+23,65,'LINE   /   管理後台     •     '+STYLES[style],19,accent,True)
        text(W-margin-195,65,stamp,18,muted)
        text(margin,123,title,37,ink,True)
        text(margin,163,scope+'     /     '+format(len(rows),',')+' 筆',20,muted)
        rect(margin,H-78,usable,2,rule)
        text(margin,H-42,'僅供管理使用    /    請妥善保管匯出資料',17,muted)
        text(W-margin-100,H-42,'P.   '+str(page).zfill(2),19,accent,True)
        y=190
        band(headers,widths,accent,True,True)
    def band(values,widths,bg,head=False,force=False):
        nonlocal y
        size=19 if head else 20
        cells=[wrap(v,w-22,size,head) for v,w in zip(values,widths)]
        count=max(1,max(len(lines) for _,lines in cells))
        step=max(30,max((int(line.height())+3 for _,lines in cells for line in lines),default=30))
        if not force and y+count*step+20>bottom and y>260 and count*step+20<=bottom-245:start()
        first=0
        while first<count:
            room=(bottom-y-20)//step
            if room<1:start();continue
            take=min(room,count-first);height=take*step+20
            rect(margin,y,usable,height,bg)
            x=margin
            for (layout,lines),width in zip(cells,widths):
                p.setPen(QColor('white' if head else ink))
                # Centre each cell's own visible lines, even when another column wraps.
                visible=lines[first:first+take]
                if visible:
                    block=(len(visible)-1)*step+visible[-1].height()
                    top=y+(height-block)/2
                    for j,line in enumerate(visible):
                        line.draw(p,QPointF(x+11,top+j*step))
                x+=width
            y+=height;rect(margin,y-1,usable,1,rule);first+=take
            if first<count:start()
    try:
        for title,scope,headers,rows in sections:
            if not headers:raise ValueError('headers')
            widths=weights(headers)
            start()
            for index,row in enumerate(rows,1):
                if len(row)!=len(headers):raise ValueError('columns')
                bg='#F7F8FC' if index%2==0 else '#FFFFFF'
                band(row,widths,bg)
    finally:
        p.end()
