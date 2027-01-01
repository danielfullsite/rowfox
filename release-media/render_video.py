"""Render a silent 9:16 launch demo from ReportRift's actual synthetic results."""
import math,subprocess
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from reportrift.core import read_table,compare
W,H=1080,1920
FPS=24
ROOT=Path(__file__).resolve().parents[1]
src=read_table(ROOT/"examples/source.csv")
bad=compare(src,read_table(ROOT/"examples/draft.json"),"id",["amount"])
good=compare(src,read_table(ROOT/"examples/fixed.json"),"id",["amount"])
assert bad["status"]=="FAIL" and bad["totals"][0]["equal"] and good["status"]=="PASS"
F="/usr/share/fonts/truetype/artifacts/"
fonts={}
def font(sz,bold=False,mono=False):
    k=(sz,bold,mono)
    if k not in fonts:
        f=F+("dm-mono/DMMono_400Regular.ttf" if mono else "space-grotesk/SpaceGrotesk_700Bold.ttf" if bold else "inter/Inter_400Regular.ttf")
        fonts[k]=ImageFont.truetype(f,sz)
    return fonts[k]
WHITE="#f6f7fb";MUTED="#aab4d0";PURPLE="#a79cff";RED="#ff8586";GREEN="#67edbe";PANEL="#151e37";LINE="#36405f"
bg=Image.new("RGB",(W,H),"#0a1021")
d=ImageDraw.Draw(bg)
for y in range(H):
    t=y/H
    d.line((0,y,W,y),fill=(int(15+10*(1-t)),int(20+4*(1-t)),int(39+19*(1-t))))
# decorative orbits, masked away from body content
for r in [135,210,285,360,435]:
    d.ellipse((1000-r,50-r,1000+r,50+r),outline="#303158",width=2)
def box(d,xy,r=24,fill=PANEL,outline=LINE,width=2):d.rounded_rectangle(xy,radius=r,fill=fill,outline=outline,width=width)
def txt(d,xy,s,size,color=WHITE,bold=False,mono=False,anchor=None):
    d.text(xy,s,font=font(size,bold,mono),fill=color,anchor=anchor)
def multiline(d,xy,lines,size,color=WHITE,bold=True,spacing=None):
    x,y=xy
    for line in lines:
        txt(d,(x,y),line,size,color,bold)
        y+=spacing or int(size*1.12)
def label(d,xy,s):txt(d,xy,s,24,PURPLE,True)
def logo(d,x,y,scale=1):
    n=int(76*scale);box(d,(x,y,x+n,y+n),int(18*scale),"#2b3258","#6c6fac",2)
    for i in range(3):
        yy=y+int((20+i*17)*scale)
        d.line((x+int(14*scale),yy,x+int(34*scale),yy),fill="#e4e6f7",width=int(6*scale))
        d.line((x+int(43*scale),yy,x+int(62*scale),yy),fill=RED if i==1 else "#e4e6f7",width=int(6*scale))
def progress(d,t):
    d.rounded_rectangle((68,1645,1012,1653),radius=4,fill="#2b3550")
    d.rounded_rectangle((68,1645,68+int(944*t/26),1653),radius=4,fill=PURPLE)
    logo(d,68,1680,.45);txt(d,(112,1680),"ReportRift",29,WHITE,True)
    txt(d,(1012,1680),"SYNTHETIC DEMO",20,MUTED,True,anchor="ra")
def tag(d,xy,s,fill="#203d39",color=GREEN):
    x,y=xy;w=font(28,True).getlength(s)+46;box(d,(x,y,x+w,y+56),23,fill,fill);txt(d,(x+23,y+11),s,28,color,True)
def heading(d,titles,sub=None,y=245):
    multiline(d,(68,y),titles,81,WHITE,True,91)
    if sub:
        yy=y+len(titles)*91+25
        multiline(d,(68,yy),sub,36,MUTED,False,49)
def statcard(d,x,y,w,label_,amount,sub,accent=WHITE):
    box(d,(x,y,x+w,y+202),26)
    txt(d,(x+26,y+20),label_,24,MUTED,True);txt(d,(x+26,y+68),amount,65,accent,True);txt(d,(x+26,y+155),sub,22,MUTED)
def table(d,x,y,w,title,rows,highlight=False):
    box(d,(x,y,x+w,y+460),24)
    txt(d,(x+24,y+23),title,25,MUTED,True)
    d.line((x+24,y+71,x+w-24,y+71),fill=LINE,width=2)
    txt(d,(x+22,y+90),"ID",24,MUTED,True);txt(d,(x+w-25,y+90),"AMOUNT",24,MUTED,True,anchor="ra")
    for i,(id,amt,kind) in enumerate(rows):
        yy=y+145+i*86
        if kind=="lost":
            box(d,(x+13,yy-7,x+w-13,yy+59),12,"#342335","#754353")
            txt(d,(x+24,yy+7),id,32,RED,True);txt(d,(x+w-26,yy+7),"MISSING",20,RED,True,anchor="ra")
        else:
            if kind=="changed":box(d,(x+13,yy-7,x+w-13,yy+59),12,"#342335","#754353")
            color=RED if kind=="changed" else WHITE
            txt(d,(x+24,yy+5),id,33,color,True);txt(d,(x+w-26,yy+5),amt,31,color,True,anchor="ra")
    d.line((x+24,y+402,x+w-24,y+402),fill=LINE,width=2)
    txt(d,(x+23,y+416),"TOTAL",24,MUTED,True);txt(d,(x+w-24,y+413),"$200",34,GREEN,True,anchor="ra")
def frame(t):
    im=bg.copy();d=ImageDraw.Draw(im);progress(d,t);label(d,(68,112),"UNIT TESTS FOR AI DELIVERABLES")
    if t<3.4:
        heading(d,["Your AI says","it's done."])
        box(d,(68,535,1012,930),32,"#17243e","#39476b")
        txt(d,(102,570),"AI ASSISTANT",26,MUTED,True);tag(d,(100,633),"COMPLETE")
        txt(d,(100,730),"Total revenue",37,MUTED,False)
        txt(d,(100,788),"$200.00",92,WHITE,True)
        if t>1.3:multiline(d,(68,1100),["But one order","disappeared."],67,RED,True,78)
        if t>2.25:txt(d,(68,1375),"The total still matches.",39,WHITE,True)
    elif t<8.3:
        heading(d,["Same total.","Different truth."],["One exported row vanished.","Another amount changed."])
        table(d,68,665,456,"ORIGINAL",[("A","100.00","ok"),("B","90.00","ok"),("C","10.00","ok")])
        table(d,556,665,456,"AI OUTPUT",[("A","100.00","ok"),("B","100.00","changed"),("C","","lost")])
        box(d,(68,1200,1012,1456),24,"#362439","#754353")
        txt(d,(100,1234),"Totals check: PASS",45,GREEN,True)
        txt(d,(100,1309),"Row-level truth: FAIL",45,RED,True)
        txt(d,(100,1383),"A single aggregate can hide errors.",32,WHITE)
    elif t<13.55:
        heading(d,["One command.","Real evidence."],["No AI judge, no API fees."])
        box(d,(68,624,1012,1490),26,"#0e1729","#39425e")
        for i,c in enumerate(["#fb8586","#f1d07b","#74d8a8"]):d.ellipse((94+i*27,647,111+i*27,664),fill=c)
        txt(d,(100,703),"$ reportrift compare source.csv",29,PURPLE,True,True)
        txt(d,(100,750),"  draft.json --key id --numeric amount",25,PURPLE,False,True)
        tag(d,(99,840),bad["status"],"#452b3c",RED)
        txt(d,(100,944),f"source {bad['source_rows']} rows -> candidate {bad['candidate_rows']}",34,WHITE,True,True)
        if t>9.15:txt(d,(100,1025),"MISSING_ROW   C",39,RED,True,True)
        if t>10.1:
            txt(d,(100,1110),"CHANGED_CELL  B / amount",33,RED,True,True)
            txt(d,(100,1160),"90.00 -> 100.00",45,WHITE,True,True)
        if t>11.35:txt(d,(100,1280),"Total: 200 -> 200 (same)",34,GREEN,True,True)
        txt(d,(100,1410),"Exit code 1",31,RED,True,True)
    elif t<17.7:
        heading(d,["Fix it.","Run it again."],["The corrected export passes."])
        box(d,(68,650,1012,1308),30,"#112d31","#286c63")
        tag(d,(100,687),good["status"])
        txt(d,(100,787),f"{good['matched_rows']}/{good['source_rows']} rows matched",68,WHITE,True)
        for i,(x,s) in enumerate([("0","missing"),("0","added"),("0","changed")]):
            statcard(d,100+i*295,945,270,s,x,"",GREEN)
        txt(d,(100,1210),"Exit code 0 · declared checks only",28,GREEN,True)
        multiline(d,(68,1410),["Trust the checked evidence.","Not a confidence score."],37,MUTED,False,51)
    elif t<22.4:
        heading(d,["Give agents","unit tests."],["One portable delivery contract.","Every important check is repeatable."])
        items=[("01","Pin the original","SHA-256 binds the reviewed source."),("02","Check the actual output","Rows, grouped totals, report claims."),("03","Replay the receipt","Changed input bytes invalidate it.")]
        for i,(n,a,b) in enumerate(items):
            y=700+i*235;box(d,(68,y,1012,y+205),23)
            txt(d,(98,y+26),n,52,PURPLE,True);txt(d,(211,y+29),a,41,WHITE,True)
            txt(d,(211,y+101),b,29,MUTED)
    else:
        logo(d,68,277,1.65)
        multiline(d,(68,443),["ReportRift."],102,WHITE,True,113)
        multiline(d,(68,594),["Give your AI agent","unit tests for its work."],62,WHITE,True,72)
        box(d,(68,835,1012,1069),24,"#151e37","#4e4b8a")
        txt(d,(100,875),"One CLI + one portable skill",41,PURPLE,True)
        txt(d,(100,958),"Local • no API keys • open-source license",31,WHITE,True)
        box(d,(68,1173,1012,1356),25,"#a79cff","#a79cff")
        txt(d,(540,1213),"github.com/danielfullsite",37,"#131830",True,anchor="ma")
        txt(d,(540,1270),"/reportrift",55,"#131830",True,anchor="ma")
        txt(d,(68,1453),"Run the synthetic demo in seconds.",39,MUTED,False)
    return im
out=ROOT.parent/"ReportRift_Launch_Reel.mp4"
cmd=["ffmpeg","-y","-loglevel","error","-f","rawvideo","-pixel_format","rgb24","-video_size",f"{W}x{H}","-framerate",str(FPS),"-i","-","-c:v","libx264","-preset","fast","-crf","22","-pix_fmt","yuv420p","-movflags","+faststart",str(out)]
proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
for i in range(FPS*26):
    im=frame(i/FPS)
    if i in [24,120,245,350,475,589]:
        im.save(ROOT.parent/f"rift-reel-frame-{i}.png")
    proc.stdin.write(im.tobytes())
proc.stdin.close();assert proc.wait()==0
print(out)
