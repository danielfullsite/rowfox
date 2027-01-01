"""Render launch assets from the committed benchmark results.
Optional Pillow and Inter / DM Mono fonts. No network.
"""
from PIL import Image, ImageDraw, ImageFont
import csv,json,math,os
from decimal import Decimal
from pathlib import Path
root=Path(__file__).resolve().parents[1]
d=json.loads((root/'lab/real_world_results.json').read_text())
fonts=Path(os.environ.get('RR_FONT_DIR','/usr/share/fonts/truetype/artifacts'))
def font(size,bold=False,mono=False):
    return ImageFont.truetype(str(fonts/('dm-mono/DMMono_400Regular.ttf' if mono else 'inter/Inter_700Bold.ttf' if bold else 'inter/Inter_400Regular.ttf')),size)
W,H=1200,650
INK='#F5F5F2'; DIM='#999EA3'; GREEN='#A7F3D0'; RED='#FF7769'; O='#C9FF39'
def base():
    img=Image.new('RGB',(W,H));p=img.load()
    for y in range(H):
        for x in range(W):
            aura=max(0,1-math.hypot((x-1000)/850,(y-100)/550))*9
            p[x,y]=(10+int(aura),12+int(aura*1.3),12+int(aura))
    draw=ImageDraw.Draw(img)
    for x in range(24,W,48):draw.line((x,0,x,H),fill='#171C1B',width=1)
    for y in range(24,H,48):draw.line((0,y,W,y),fill='#171C1B',width=1)
    draw.rounded_rectangle((14,14,W-15,H-15),27,outline='#343C37',width=2)
    return img,draw
def text(draw,x,y,s,size=20,color=INK,bold=False,mono=False,anchor=None):
    draw.text((x,y),s,font=font(size,bold,mono),fill=color,anchor=anchor)
def logo(draw,x,y):
    draw.rounded_rectangle((x,y,x+39,y+39),9,fill=O)
    draw.line((x+9,y+9,x+20,y+20,x+9,y+30),fill='#101510',width=4)
    draw.line((x+24,y+9,x+24,y+30),fill='#101510',width=4)
    text(draw,x+53,y+7,'ReportRift',25,bold=True)
def pill(draw,x,y,label,fill,fg='#101510'):
    box=draw.textbbox((0,0),label,font=font(15,True))
    draw.rounded_rectangle((x,y,x+box[2]+28,y+30),15,fill=fill)
    text(draw,x+14,y+6,label,15,fg,True)

img,dr=base();logo(dr,45,42)
text(dr,1154,54,'BENCHMARK / 001',16,DIM,mono=True,anchor='ra')
text(dr,45,120,'18/18',100,O,True)
text(dr,51,249,'correct gate decisions',29,INK,True)
text(dr,52,295,'on 1,461 historical NOAA observations',19,DIM)
text(dr,52,330,'18 authored cases · same task · pinned versions',16,DIM)
dr.rounded_rectangle((46,397,439,551),16,fill='#141C16',outline='#303B30')
text(dr,65,414,'4 unsafe accepts',26,RED,True)
text(dr,65,455,'csv-diff as a gate',19,INK)
text(dr,65,491,'ReportRift: 0/14 unsafe accepts',15,GREEN)
text(dr,496,121,'CORRECT ACCEPT / BLOCK',16,DIM,mono=True)
labels=[('ReportRift '+d['versions']['reportrift'],'reportrift',O),('csv-diff 1.2','csv_diff','#747F7D'),('pandas 2.2.3 + custom','pandas_diy',GREEN)]
for i,(label,key,col) in enumerate(labels):
    y=167+i*126
    dr.rounded_rectangle((485,y,1150,y+106),13,fill='#131A16',outline='#303B30')
    text(dr,505,y+12,label,21,INK,True)
    n=d['summary'][key]['correct_accept_or_block']
    for k in range(18):
        x=505+k*28
        dr.rounded_rectangle((x,y+52,x+20,y+77),4,fill=col if k<n else '#2C3430')
    text(dr,1125,y+65,f'{n}/18',24,col,True,anchor='rm')
text(dr,46,593,'Injected mutations, real data. pandas DIY ties ReportRift. csv-diff is not designed as a policy validator.',17,DIM)
img.save(root/'assets/real-benchmark.png',optimize=True)

img,dr=base();logo(dr,45,42)
pill(dr,984,45,'OPEN SOURCE',O)
text(dr,46,133,'Your AI says',61,INK,True)
text(dr,46,207,'“done.”',83,INK,True)
text(dr,46,310,'Prove it.',78,O,True)
text(dr,49,433,'Compare the work to the source.',21,INK)
text(dr,49,469,'Run the human-reviewed contract.',21,INK)
text(dr,49,505,'Keep evidence you can replay.',21,INK)
dr.rounded_rectangle((660,142,1150,551),19,fill='#121915',outline='#38483C',width=2)
text(dr,681,164,'SOURCE / AGENT EXPORT',17,DIM,mono=True)
dr.line((681,205,1127,205),fill='#303C32',width=1)
text(dr,681,221,'2012-01-02',20,INK,mono=True);text(dr,855,220,'10.9',20,INK,mono=True);text(dr,1108,220,'9.9',20,RED,mono=True,anchor='ra')
text(dr,681,263,'2012-01-03',20,INK,mono=True);text(dr,855,262,'0.8',20,INK,mono=True);text(dr,1108,262,'1.8',20,RED,mono=True,anchor='ra')
dr.line((681,310,1127,310),fill='#303C32',width=1)
text(dr,681,325,'Rainfall subtotal',18,DIM);text(dr,855,325,'11.7',20,INK,mono=True);text(dr,1108,325,'11.7',20,GREEN,mono=True,anchor='ra')
dr.rounded_rectangle((681,379,1128,499),11,fill='#211A16',outline='#63372F')
text(dr,701,397,'FAIL',37,RED,True)
text(dr,701,454,'2 changed cells · same total',20,INK)
text(dr,45,592,'One CLI  /  Agent skill  /  MCP  /  No runtime dependencies for CSV, TSV or JSON',17,DIM)
text(dr,1150,570,'REAL DATA + INJECTED CHANGE',12,DIM,mono=True,anchor='ra')
img.save(root/'assets/hero.png',optimize=True)

# An original proof card based on the separately measured 7-case edit gate.
ed=json.loads((root/'lab/authorized_changes_results.json').read_text())
img,dr=base();logo(dr,45,42)
text(dr,1154,54,'APPROVED CHANGE / LAB 002',16,DIM,mono=True,anchor='ra')
text(dr,45,128,'One approved',61,INK,True)
text(dr,45,203,'change.',69,O,True)
text(dr,48,303,'Everything else stays.',32,INK,True)
text(dr,49,354,'A file diff sees a change.',21,DIM)
text(dr,49,389,'A contract knows what was approved.',21,DIM)
passed=sum(c['reviewed_delivery']==c['expected'] for c in ed['cases'])
pill(dr,49,484,f'{passed}/{len(ed["cases"])} EXPECTED OUTCOMES',O)
dr.rounded_rectangle((610,139,1146,549),20,fill='#131A16',outline='#36443A')
labels=[('Approved edit','correct'),('No edit made','unchanged'),('Second cell changed','unapproved_cell'),('Missing row','missing_row'),('Duplicate row','duplicate_row'),('Bad metadata','wrong_metadata'),('Incomplete report','incomplete_report')]
for i,(name,key) in enumerate(labels):
    y=163+i*52
    case=next(x for x in ed['cases'] if x['case']==key)
    status=case['reviewed_delivery'];col=GREEN if status=='PASS' else RED
    text(dr,634,y+10,name,19,INK)
    text(dr,1123,y+11,status,18,col,True,mono=True,anchor='ra')
    if i<len(labels)-1:dr.line((632,y+47,1122,y+47),fill='#303C32',width=1)
text(dr,46,594,'1,461 historical NOAA observations. Authored hypothetical edit and controls. Not an AI production failure rate.',16,DIM)
img.save(root/'assets/approved-change.png',optimize=True)

# Actual released MarkItDown reproductions, from its observed converter outputs.
mi=json.loads((root/'lab/markitdown_results.json').read_text())
a,b=mi['cases'];delta=Decimal(a['actual']['findings'][0]['actual'])-Decimal(a['actual']['findings'][0]['expected'])
img,dr=base();logo(dr,45,42)
text(dr,1154,54,'REAL UPSTREAM ISSUES / LAB 003',16,DIM,mono=True,anchor='ra')
text(dr,46,120,'Conversion',58,INK,True)
text(dr,46,189,'is not proof.',63,O,True)
text(dr,48,285,'MarkItDown 0.1.10',23,INK,True)
text(dr,48,322,'Actual XLSX converter output',19,DIM)
pill(dr,49,401,'2/2 REPRODUCED',O)
text(dr,49,467,'Faithful outputs: 2/2 PASS',19,GREEN)
text(dr,49,503,'Equivalent spelling: PASS',19,GREEN)
dr.rounded_rectangle((576,133,1150,345),16,fill='#131A16',outline='#36443A')
text(dr,598,151,'ISSUE #2532  /  NUMERIC PRECISION',15,DIM,mono=True)
text(dr,598,194,'123456789.123',30,INK,True,mono=True)
text(dr,598,238,'123456800',30,RED,True,mono=True)
text(dr,1130,275,f'+{delta}  FAIL',23,RED,True,anchor='ra')
dr.rounded_rectangle((576,366,1150,548),16,fill='#131A16',outline='#36443A')
text(dr,598,384,'ISSUE #2498  /  DISTINCT TEXT VALUES',15,DIM,mono=True)
text(dr,598,429,'NA  |  NULL  |  blank',24,INK,True,mono=True)
text(dr,598,474,'NaN |  NaN   |  NaN',24,RED,mono=True)
text(dr,1128,513,'FAIL',23,RED,True,anchor='ra')
text(dr,46,592,'Actual public fixtures; fixture-only Markdown extraction. ReportRift complements conversion; it does not replace it.',16,DIM)
img.save(root/'assets/markitdown-proof.png',optimize=True)
