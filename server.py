import os, secrets, asyncio, json, time, urllib.request, urllib.error, logging
log = logging.getLogger("uvicorn.error")
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.responses import FileResponse, JSONResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
app=FastAPI()
app.mount("/assets", StaticFiles(directory="static"), name="assets")
names={1:"Milano",2:"Napoli",3:"Torino"}
peers={}
modes={1:"waiting",2:"waiting",3:"waiting"}
KEY=os.getenv('ROOM_KEY','')
BUILD=os.getenv('RENDER_GIT_COMMIT') or secrets.token_hex(12)
@app.get('/version')
def version(): return JSONResponse({'version':BUILD},headers={'Cache-Control':'no-store'})
def authorized(key): return bool(KEY) and secrets.compare_digest(key,KEY)
@app.get('/')
def home(): return {'status':'online','project':'Ultra Interactive'}
@app.get('/totem')
def totem(): return HTMLResponse(open('static/totem.html',encoding='utf-8').read().replace('__BUILD_VERSION__',BUILD),headers={'Cache-Control':'no-store'})
@app.get('/ice')
async def ice(key:str):
 if not authorized(key): raise HTTPException(403)
 token=os.getenv('TURN_TOKEN_ID','').strip(); api=os.getenv('TURN_API_TOKEN','').strip()
 if not token or not api: return {'iceServers':[{'urls':'stun:stun.cloudflare.com:3478'}]}
 def fetch():
  req=urllib.request.Request(
   f'https://rtc.live.cloudflare.com/v1/turn/keys/{token}/credentials/generate-ice-servers',
   data=json.dumps({'ttl':86400}).encode('utf-8'),
   headers={'Authorization':f'Bearer {api}','Content-Type':'application/json','Accept':'application/json','User-Agent':'UltraVideoRoom/1.1'}, method='POST')
  try:
   with urllib.request.urlopen(req,timeout=15) as r:
    result=json.load(r)
    if not result.get('iceServers'): raise ValueError('Missing iceServers')
    log.info('Cloudflare TURN OK')
    return result
  except urllib.error.HTTPError as e:
   log.error('Cloudflare TURN HTTP %s; CF-RAY=%s; token lengths=%s/%s',e.code,e.headers.get('CF-RAY'),len(token),len(api))
   raise HTTPException(502,detail=f'Cloudflare TURN HTTP {e.code}') from None
  except (urllib.error.URLError,TimeoutError,ValueError) as e:
   log.error('Cloudflare TURN failure: %s',type(e).__name__)
   raise HTTPException(502,detail='Cloudflare TURN connection or response error') from None
 return await asyncio.to_thread(fetch)
async def broadcast():
 for ws in list(peers.values()):
  try: await ws.send_json({'type':'peers','ids':list(peers),'names':names,'effects':effects,'modes':modes})
  except Exception: pass
@app.websocket('/ws/{id}')
async def socket(ws:WebSocket,id:int):
 if id not in (1,2,3) or not authorized(ws.query_params.get('key','')): await ws.close(code=1008); return
 await ws.accept()
 name=ws.query_params.get('name','').strip()
 if id==3 and name.casefold()=='roma': name='Torino'
 if name and len(name)<=40: names[id]=name
 old=peers.get(id)
 peers[id]=ws
 modes[id]="waiting"
 if old and old is not ws:
  try: await old.close(code=4000)
  except Exception: pass
 await broadcast()
 if old:
  for n,target in list(peers.items()):
   if n!=id:
    try: await target.send_json({'type':'peer-reset','from':id})
    except Exception: pass
 try:
  while peers.get(id) is ws:
   msg=await ws.receive_json()
   if peers.get(id) is not ws: break
   if msg.get('type')=='ping':
    await ws.send_json({'type':'pong'}); continue
   if msg.get('type')=='print-ready':
    job=print_job
    if job and msg.get('job')==job['id'] and job['targets'].get(id) is ws:
     job['ready'][id]=msg.get('ready') is True
    continue
   target=peers.get(msg.get('to'))
   if target and msg.get('type') in ('offer','answer','ice','reconnect'):
    try: await target.send_json({'type':msg['type'],'from':id,'data':msg.get('data')})
    except Exception: pass
 except (WebSocketDisconnect,RuntimeError): pass
 finally:
  if peers.get(id) is ws: peers.pop(id); await broadcast()

EFFECTS={'orecchini-a-pallina', 'sopracciglia-xxl', 'occhiali-enormi-buffi', 'ciuffo-pop', 'barba-lunghissima', 'cappello-di-natale', 'coroncina-di-agrifoglio', 'none', 'baffi-e-naso-da-coniglio', 'cappello-da-elfo', 'guance-a-cuore', 'orecchie-da-cervo'}
effects={1:'none',2:'none',3:'none'}
@app.get('/tablet')
def tablet(): return FileResponse('static/tablet.html')
@app.get('/modes')
def get_modes(key:str):
 if not authorized(key): raise HTTPException(403)
 return JSONResponse(modes,headers={'Cache-Control':'no-store'})
@app.post('/modes/{id}/{mode}')
async def set_mode(id:int,mode:str,key:str):
 if not authorized(key): raise HTTPException(403)
 if id not in modes or mode not in ('waiting','call'): raise HTTPException(400)
 if id not in peers: raise HTTPException(409,detail='Totem non connesso')
 modes[id]=mode
 await peers[id].send_json({'type':'mode','mode':mode})
 return {'ok':True}
@app.get('/effects')
def get_effects(key:str):
 if not authorized(key): raise HTTPException(403)
 return effects
@app.post('/effects/{id}/{effect}')
async def set_effect(id:int,effect:str,key:str):
 if not authorized(key): raise HTTPException(403)
 if id not in effects or effect not in EFFECTS: raise HTTPException(400)
 effects[id]=effect
 for ws in list(peers.values()):
  try: await ws.send_json({'type':'effects','effects':effects})
  except Exception: pass
 return {'ok':True}

class NameInput(BaseModel):
 name: str
@app.post('/names/{id}')
async def set_name(id:int, body:NameInput,key:str):
 if not authorized(key): raise HTTPException(403)
 if id not in names or not body.name.strip() or len(body.name)>40: raise HTTPException(400)
 names[id]='Torino' if id==3 and body.name.strip().casefold()=='roma' else body.name.strip()
 for ws in list(peers.values()):
  try: await ws.send_json({'type':'names','names':names})
  except Exception: pass
 return {'ok':True}
@app.get('/names')
def get_names(key:str):
 if not authorized(key): raise HTTPException(403)
 return names

print_job=None
print_lock=asyncio.Lock()
print_until=0.0
@app.get('/clock')
def clock(key:str):
 if not authorized(key): raise HTTPException(403)
 return JSONResponse({'now':int(time.time()*1000)},headers={'Cache-Control':'no-store'})

@app.post('/print/{id}')
async def request_print(id:int,key:str):
 global print_job,print_until
 if not authorized(key): raise HTTPException(403)
 if id not in (1,2,3): raise HTTPException(400)
 if print_lock.locked() or time.monotonic()<print_until: raise HTTPException(409,detail='Stampa in corso')
 async with print_lock:
  if time.monotonic()<print_until: raise HTTPException(409,detail='Stampa in corso')
  if set(peers)!={1,2,3}: raise HTTPException(409,detail='Attendere tutti e tre i totem')
  job={'id':secrets.token_hex(12),'targets':dict(peers),'ready':{},'requester':id}
  print_job=job
  committed=False
  async def emit(message):
   await asyncio.wait_for(asyncio.gather(*(w.send_json(message) for w in job['targets'].values())),timeout=2)
  try:
   await emit({'type':'print-prepare','job':job['id'],'requester':id})
   deadline=time.monotonic()+6
   while len(job['ready'])<3 and time.monotonic()<deadline and False not in job['ready'].values(): await asyncio.sleep(.05)
   if job['ready']!={1:True,2:True,3:True} or any(peers.get(n) is not w for n,w in job['targets'].items()): raise HTTPException(409,detail='Telecamere non pronte')
   capture_at=int(time.time()*1000)+4500
   print_until=time.monotonic()+32
   photo_jobs[job['id']]=(time.time(),id)
   await emit({'type':'print','job':job['id'],'captureAt':capture_at,'requester':id})
   committed=True
   return {'ok':True,'job':job['id'],'captureAt':capture_at,'requester':id}
  except (RuntimeError,asyncio.TimeoutError,WebSocketDisconnect): raise HTTPException(409,detail='Connessione non disponibile') from None
  finally:
   if not committed:
    try: await emit({'type':'print-cancel','job':job['id']})
    except Exception: pass
   print_job=None

# Private-by-link photo gallery, temporary storage outside static assets.
from pathlib import Path
from fastapi import Request
from fastapi.responses import Response
import re, io, qrcode
PHOTO_DIR=Path(os.getenv('PHOTO_DIR','/tmp/edison-photos'))
PHOTO_DIR.mkdir(parents=True,exist_ok=True)
PHOTO_TTL=86400
photo_jobs={}
def photo_path(job,station):
 if not re.fullmatch(r'[a-f0-9]{24}',job) or station not in (1,2,3): raise HTTPException(404)
 return PHOTO_DIR/f'{job}-{station}.jpg'
def clean_photos():
 now=time.time()
 for p in PHOTO_DIR.glob('*.jpg'):
  if now-p.stat().st_mtime>PHOTO_TTL: p.unlink(missing_ok=True)
 for j,t in list(photo_jobs.items()):
  if now-t[0]>120: photo_jobs.pop(j,None)
@app.post('/photo/{job}/{station}')
async def save_photo(job:str,station:int,key:str,request:Request):
 if not authorized(key): raise HTTPException(403)
 clean_photos()
 p=photo_path(job,station)
 if job not in photo_jobs: raise HTTPException(404)
 if photo_jobs[job][1]!=station: raise HTTPException(403)
 data=bytearray()
 async for chunk in request.stream():
  data.extend(chunk)
  if len(data)>5_000_000: raise HTTPException(413)
 if not data.startswith(b'\xff\xd8') or not data.endswith(b'\xff\xd9'): raise HTTPException(400)
 from PIL import Image
 try:
  with Image.open(io.BytesIO(data)) as im:
   if im.size!=(1240,1844): raise ValueError('size')
   im.load()
   strip=im.crop((0,0,620,1844)).convert('RGB')
   buf=io.BytesIO(); strip.save(buf,format='JPEG',quality=95)
 except (OSError,ValueError): raise HTTPException(400,detail='Foto non valida')
 p.write_bytes(buf.getvalue())
 return {'url':f'/gallery/{job}/{station}'}
@app.get('/photo/{job}/{station}')
def get_photo(job:str,station:int,download:bool=False):
 p=photo_path(job,station)
 if not p.exists() or time.time()-p.stat().st_mtime>PHOTO_TTL: raise HTTPException(404)
 # Support photos uploaded before V30 as well.
 from PIL import Image
 with Image.open(p) as im:
  if im.size==(1240,1844):
   b=io.BytesIO(); im.crop((0,0,620,1844)).convert('RGB').save(b,format='JPEG',quality=95)
   headers={'Cache-Control':'private, no-store','X-Robots-Tag':'noindex'}
   if download: headers['Content-Disposition']='attachment; filename="VivaEdison.jpg"'
   return Response(b.getvalue(),media_type='image/jpeg',headers=headers)
 return FileResponse(p,media_type='image/jpeg',filename='VivaEdison.jpg' if download else None,headers={'Cache-Control':'private, no-store','X-Robots-Tag':'noindex'})
@app.get('/qr/{job}/{station}')
def photo_qr(job:str,station:int,request:Request):
 p=photo_path(job,station)
 if not p.exists(): raise HTTPException(404)
 url=os.getenv('PUBLIC_BASE_URL','https://ultra-video-room.onrender.com' if os.getenv('RENDER') else str(request.base_url)).rstrip('/')+f'/gallery/{job}/{station}'
 # Render terminates HTTPS at its proxy.
 if os.getenv('RENDER'): url=url.replace('http://','https://',1)
 b=io.BytesIO();qrcode.make(url).save(b,format='PNG');return Response(b.getvalue(),media_type='image/png',headers={'Cache-Control':'no-store'})
@app.get('/gallery/{job}/{station}')
def gallery(job:str,station:int):
 p=photo_path(job,station)
 if not p.exists() or time.time()-p.stat().st_mtime>PHOTO_TTL: raise HTTPException(404,detail='Foto non disponibile')
 return HTMLResponse(Path('static/gallery.html').read_text().replace('__PHOTO__',f'/photo/{job}/{station}'),headers={'Cache-Control':'no-store','X-Robots-Tag':'noindex, nofollow','Referrer-Policy':'no-referrer'})

# Live calibration: persistent disk recommended; never overwrite bundled defaults.
import math, tempfile, threading
CAL_PATH=Path(os.getenv('CALIBRATION_PATH','/tmp/edison-calibration.json'))
CAL_DEFAULT=Path('static/calibration.json')
CAL_LOCK=threading.Lock()
CAL_RANGES={'anchor':(0,477),'scale':(.1,4),'x':(-2,2),'y':(-2,2),'z':(-2,2),'rx':(-180,180),'ry':(-180,180),'rz':(-180,180)}
def read_calibration():
 return json.loads((CAL_PATH if CAL_PATH.exists() else CAL_DEFAULT).read_text(encoding='utf-8'))
@app.get('/api/calibration')
def get_calibration():
 return JSONResponse(read_calibration(),headers={'Cache-Control':'no-store'})
@app.put('/api/calibration')
async def put_calibration(request:Request):
 admin=os.getenv('CALIBRATION_ADMIN_KEY','')
 if not admin or not secrets.compare_digest(request.headers.get('X-Calibration-Key',''),admin): raise HTTPException(403,detail='Clave de calibración incorrecta o no configurada')
 raw=bytearray()
 async for chunk in request.stream():
  raw.extend(chunk)
  if len(raw)>65536: raise HTTPException(413)
 try:
  data=json.loads(raw); base=json.loads(CAL_DEFAULT.read_text(encoding='utf-8'))
  if set(data)!=set(base): raise ValueError()
  for variant, models in base.items():
   if set(data[variant])!=set(models): raise ValueError()
   for name in models:
    p=data[variant][name]
    if not isinstance(p,dict) or not set(('anchor','scale','x','y','rx','ry','rz')).issubset(p): raise ValueError()
    for k,v in p.items():
     if k in ('followX','followY','followZ'):
      if type(v) is not bool: raise ValueError()
     elif k in CAL_RANGES:
      lo,hi=CAL_RANGES[k]
      if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi or (k=='anchor' and int(v)!=v): raise ValueError()
     else: raise ValueError()
 except (ValueError,TypeError,KeyError,AttributeError,OverflowError): raise HTTPException(400,detail='Calibración inválida')
 with CAL_LOCK:
  CAL_PATH.parent.mkdir(parents=True,exist_ok=True)
  fd,tmp=tempfile.mkstemp(dir=CAL_PATH.parent)
  try:
   with os.fdopen(fd,'w',encoding='utf-8') as f: json.dump(data,f,ensure_ascii=False,indent=2); f.flush(); os.fsync(f.fileno())
   os.replace(tmp,CAL_PATH)
  finally:
   if os.path.exists(tmp): os.unlink(tmp)
 return {'ok':True}
