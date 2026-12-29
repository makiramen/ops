"""Food Quality tab: reference dish photos (29/12/2026, Michael: "Drive photos we are missing").
Reads data/food_quality/dishes.json, and for every dish photo (a Drive file id in Sophie's "All menu items" folder) not yet in
data/food_quality/photos/, asks the Food Quality web app for it (op=ref, runs as Michael so no sharing is needed), resizes it to
1200 px and saves <file id>.jpg. FQ_API and FQ_KEY are read from site_cc/src.html. Never fails the run: a photo that cannot be read is skipped."""
import json,os,re,sys,base64,io,urllib.request,urllib.parse
from PIL import Image,ImageOps
ROOT=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
src=open(os.path.join(ROOT,'site_cc','src.html'),encoding='utf-8').read()
m=re.search(r"var FQ_API='([^']*)',FQ_KEY='([^']*)'",src)
if not m or not m.group(1):print('FQ_API not set yet, nothing to do');sys.exit(0)
API,KEY=m.group(1),m.group(2)
out=os.path.join(ROOT,'data','food_quality','photos');os.makedirs(out,exist_ok=True)
ids=sorted({d['photo'] for d in json.load(open(os.path.join(ROOT,'data','food_quality','dishes.json'),encoding='utf-8'))['dishes'] if d.get('photo')})
force='--force' in sys.argv;ok=bad=0
for i in ids:
    p=os.path.join(out,i+'.jpg')
    if os.path.exists(p) and not force:continue
    try:
        j=json.load(urllib.request.urlopen(API+'?'+urllib.parse.urlencode({'key':KEY,'op':'ref','id':i}),timeout=120))
        if not j.get('ok'):raise RuntimeError(j.get('error'))
        im=ImageOps.exif_transpose(Image.open(io.BytesIO(base64.b64decode(j['b64'])))).convert('RGB');im.thumbnail((1200,1200))
        im.save(p,'JPEG',quality=80,optimize=False);ok+=1;print('saved',i,j.get('name'))
    except Exception as e:
        bad+=1;print('!! skipped',i,e)
print(f'{ok} photos saved, {bad} skipped, {len(ids)} on the dish list')
