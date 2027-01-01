"""Build the portable version for browser arcades."""
import base64
import json
from pathlib import Path

root = Path(__file__).parent
base = 'https://danielfullsite.github.io/rowfox/olympics/'
def read(name):
    return (root/name).read_text()

html = read('index.html')
icon = 'data:image/svg+xml;base64,' + base64.b64encode(read('fox.svg').encode()).decode()
html = html.replace('href="fox.svg"',f'href="{icon}"').replace('src="fox.svg"',f'src="{icon}"')
html = html.replace('<link rel="stylesheet" href="style.css">','<style>'+read('style.css')+'</style>')
html = html.replace('<script defer src="app.js"></script>', '')
for link in ['manual.html', 'results.json']:
    html = html.replace('href="'+link+'"','href="'+base+link+'"')
js = read('app.js').split("fetch('results.json')")[0]
js = js.replace("location.origin+location.pathname","'"+base+"'")
data = json.dumps(json.loads(read('results.json')), separators=(',',':')).replace('<',r'\u003c')
html = html.replace('</body>','<script>'+js+'init('+data+');</script></body>')
(root/'portable.html.txt').write_text(html)
