"""Silent launch reel using actual MarkItDown issue evidence. Requires Pillow/ffmpeg."""
from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
import json,os,subprocess,tempfile
from decimal import Decimal
ROOT=Path(__file__).resolve().parents[1]
r=json.loads((ROOT/'lab/markitdown_results.json').read_text())
a,b=r['cases'];change=a['actual']['findings'][0];delta=Decimal(change['actual'])-Decimal(change['expected'])
assert all(c['actual']['status']=='FAIL' and c['faithful_control']['status']=='PASS' for c in r['cases'])
F=Path(os.environ.get('RR_FONT_DIR','/usr/share/fonts/truetype/artifacts'))
W,H=1080,1920; GREEN='#C9FF39';WHITE='#F5F5F2';DIM='#A5ABA6';RED='#FF7769'
def font(n,bold=False,mono=False):return ImageFont.truetype(str(F/('dm-mono/DMMono_400Regular.ttf' if mono else 'inter/Inter_700Bold.ttf' if bold else 'inter/Inter_400Regular.ttf')),n)
def txt(d,x,y,s,n=40,c=WHITE,bold=False,mono=False,anchor=None):d.text((x,y),s,font=font(n,bold,mono),fill=c,anchor=anchor)
def box(d,x,y,w,h,fill='#131A16',outline='#36443A'):d.rounded_rectangle((x,y,x+w,y+h),30,fill=fill,outline=outline,width=2)
def base(n):
 im=Image.new('RGB',(W,H),'#0A100E');d=ImageDraw.Draw(im)
 for x in range(24,W,64):d.line((x,0,x,H),fill='#171D19')
 for y in range(24,H,64):d.line((0,y,W,y),fill='#171D19')
 d.rounded_rectangle((68,142,142,216),16,fill=GREEN);d.line((87,160,110,179,87,198),fill='#101510',width=8);d.line((121,160,121,198),fill='#101510',width=8)
 txt(d,164,159,'ReportRift',42,bold=True)
 txt(d,1009,168,f'LAB 003 / {n:02d}',25,DIM,mono=True,anchor='ra')
 d.line((68,1590,1012,1590),fill='#36443A',width=2)
 txt(d,68,1628,'ACTUAL PUBLIC ISSUE FIXTURES',26,DIM,True,True)
 txt(d,68,1680,'MarkItDown 0.1.10 · no model calls',32,DIM)
 return im,d
def heading(d,lines,y=300):
 for i,(line,col) in enumerate(lines):txt(d,68,y+i*100,line,78,col,True)
frames=[]
def scene(n,sec):
 im,d=base(n);frames.append((im,sec));return d
d=scene(1,3.4);heading(d,[('Your AI reads',WHITE),('this number.',WHITE),('Is it right?',GREEN)])
box(d,68,690,944,450);txt(d,105,730,'ORIGINAL XLSX',30,DIM,True,True);txt(d,105,824,'123456789.123',76,WHITE,True,True);txt(d,105,981,'Looks straightforward.',37,DIM)
txt(d,68,1240,'The converter loses precision.',49,RED,True);txt(d,68,1320,'Actual GitHub issue #2532.',35,DIM)
d=scene(2,4.5);heading(d,[('Same file.',WHITE),('Different value.',GREEN)])
box(d,68,600,944,680);txt(d,104,648,'SOURCE',30,DIM,mono=True);txt(d,104,712,'123456789.123',67,WHITE,True,True)
txt(d,104,845,'MARKITDOWN OUTPUT',30,DIM,mono=True);txt(d,104,910,'1.234568e+08',65,RED,True,True)
txt(d,104,1030,'123456800',62,RED,True,True);txt(d,104,1180,f'+{delta}  /  FAIL',47,RED,True)
txt(d,68,1380,'Not just a change in formatting.',40,WHITE)
d=scene(3,4.2);heading(d,[('It also loses',WHITE),('literal data.',GREEN)])
box(d,68,600,944,555);txt(d,104,648,'ORIGINAL',30,DIM,mono=True);txt(d,104,730,'NA  |  NULL  |  blank',48,WHITE,True,True)
txt(d,104,880,'CONVERTED',30,DIM,mono=True);txt(d,104,960,'NaN |  NaN   |  NaN',48,RED,True,True)
txt(d,68,1240,'Three distinct cells changed.',45,WHITE,True);txt(d,68,1320,'Actual GitHub issue #2498.',35,DIM)
d=scene(4,4.5);heading(d,[('Conversion is',WHITE),('not proof.',GREEN)])
box(d,68,620,944,700);txt(d,104,657,'REPORTRIFT / VERIFICATION',31,DIM,True,True)
for i,(label,status) in enumerate([('Precision loss','FAIL'),('Literal value loss','FAIL'),('Faithful output #1','PASS'),('Faithful output #2','PASS'),('Equivalent numeric spelling','PASS')]):
 y=752+i*108;txt(d,104,y,label,40,WHITE);txt(d,980,y,status,39,GREEN if status=='PASS' else RED,True,True,anchor='ra')
txt(d,68,1400,'2/2 external issue fixtures reproduced.',33,DIM)
d=scene(5,5.0);heading(d,[('Your AI says',WHITE),('“done.”',WHITE),('Prove it.',GREEN)])
box(d,68,690,944,425);txt(d,104,736,'ONE CLI. ONE SKILL.',39,GREEN,True)
txt(d,104,821,'Reviewed delivery contracts',40,WHITE,True);txt(d,104,895,'Exact changes and receipts',40,WHITE,True);txt(d,104,969,'Local. No API keys.',40,WHITE,True)
txt(d,68,1210,'github.com/danielfullsite',38,DIM,mono=True);txt(d,68,1280,'/reportrift',58,GREEN,True,True)
txt(d,68,1458,'Fixture-only extraction; complements conversion.',29,DIM)
out=ROOT.parent/'ReportRift_Real_Proof_Reel.mp4'
with tempfile.TemporaryDirectory() as temp:
 p=Path(temp);lines=[]
 for i,(im,sec) in enumerate(frames):
  image=p/f'{i}.png';im.save(image)
  lines.extend([f"file '{image}'",f'duration {sec}'])
 lines.append(f"file '{p/f'{len(frames)-1}.png'}'")
 (p/'concat.txt').write_text('\n'.join(lines)+'\n')
 subprocess.run(['ffmpeg','-y','-loglevel','error','-f','concat','-safe','0','-i',str(p/'concat.txt'),'-r','24','-c:v','libx264','-preset','fast','-crf','21','-pix_fmt','yuv420p','-movflags','+faststart',str(out)],check=True)
frames[1][0].resize((540,960)).save(ROOT.parent/'ReportRift_Real_Proof_Frame.png')
print(out)
