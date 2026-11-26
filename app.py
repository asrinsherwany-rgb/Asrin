"""CivicCloud Kurdistan | FastAPI civic reporting MVP."""
import os, io, json, secrets, hashlib, hmac, uuid, math
from datetime import datetime, timezone, timedelta
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, HTTPException, UploadFile, File, Form
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError
from PIL import Image, ImageOps, UnidentifiedImageError

ROOT=Path(__file__).resolve().parent
DATA=Path(os.getenv('DATA_DIR',str(ROOT/'data'))); DATA.mkdir(parents=True,exist_ok=True)
UPLOAD=DATA/'uploads'; UPLOAD.mkdir(exist_ok=True)
DB=os.getenv('DATABASE_URL', f'sqlite:///{DATA / "civiccloud.db"}')
if DB.startswith('postgres://'): DB=DB.replace('postgres://','postgresql+psycopg://',1)
if DB.startswith('postgresql://'): DB=DB.replace('postgresql://','postgresql+psycopg://',1)
engine=create_engine(DB, pool_pre_ping=True, connect_args={'check_same_thread':False} if DB.startswith('sqlite') else {})
DEMO=os.getenv('DEMO_MODE','true').lower()=='true'
BUCKET=os.getenv('S3_BUCKET',''); S3=None
if BUCKET:
 import boto3
 from botocore.config import Config
 S3=boto3.client('s3',endpoint_url=os.getenv('S3_ENDPOINT') or None,region_name=os.getenv('AWS_DEFAULT_REGION','us-east-1'),config=Config(s3={'addressing_style':'path'},request_checksum_calculation='when_required',response_checksum_validation='when_required'))
SECRET=os.getenv('SESSION_SECRET')
if not SECRET:
 if not DEMO: raise RuntimeError('SESSION_SECRET is required outside demo mode')
 secretfile=DATA/'session.key'
 if not secretfile.exists(): secretfile.write_text(secrets.token_hex(32))
 SECRET=secretfile.read_text().strip()
CATS=['Electricity','Water','Roads','Waste','Streetlights','Environment','Drainage','Traffic','Other']
STATES=['Pending','In review','In progress','Resolved']
CITIES=json.loads((ROOT/'static'/'places.json').read_text())
CITY={c['name']:c for c in CITIES}

def now(): return datetime.now(timezone.utc).isoformat(timespec='microseconds')
def q(sql,**p):
 with engine.begin() as c: return [dict(r) for r in c.execute(text(sql),p).mappings().all()]
def run(sql,**p):
 with engine.begin() as c: c.execute(text(sql),p)
def password(p,salt=None):
 salt=salt or secrets.token_hex(16)
 return salt+':'+hashlib.pbkdf2_hmac('sha256',p.encode(),bytes.fromhex(salt),300000).hex()
def verify(p,stored): return hmac.compare_digest(password(p,stored.split(':')[0]),stored)
def add_user(name,email,p,role='citizen'):
 uid=uuid.uuid4().hex; run('INSERT INTO users VALUES (:id,:n,:e,:p,:r)',id=uid,n=name,e=email,p=password(p),r=role); return uid

def init():
 for sql in [
 'CREATE TABLE IF NOT EXISTS users (id TEXT PRIMARY KEY,name TEXT NOT NULL,email TEXT UNIQUE NOT NULL,password TEXT NOT NULL,role TEXT NOT NULL)',
 'CREATE TABLE IF NOT EXISTS reports (id TEXT PRIMARY KEY,user_id TEXT NOT NULL REFERENCES users(id),title TEXT NOT NULL,description TEXT NOT NULL,category TEXT NOT NULL,city TEXT NOT NULL,governorate TEXT NOT NULL,lat DOUBLE PRECISION NOT NULL,lon DOUBLE PRECISION NOT NULL,status TEXT NOT NULL,priority TEXT NOT NULL,photo TEXT,after_photo TEXT,created TEXT NOT NULL,updated TEXT NOT NULL,resolved TEXT, demo INTEGER NOT NULL DEFAULT 0)',
 'CREATE TABLE IF NOT EXISTS updates (id TEXT PRIMARY KEY,report_id TEXT NOT NULL REFERENCES reports(id),message TEXT NOT NULL,status TEXT NOT NULL,created TEXT NOT NULL)',
 'CREATE TABLE IF NOT EXISTS votes (report_id TEXT NOT NULL REFERENCES reports(id),user_id TEXT NOT NULL REFERENCES users(id),PRIMARY KEY(report_id,user_id))',
 'CREATE INDEX IF NOT EXISTS idx_reports_city ON reports(city)', 'CREATE INDEX IF NOT EXISTS idx_updates_report ON updates(report_id)']:
  run(sql)
 admin=os.getenv('ADMIN_EMAIL','admin@civiccloud.demo' if DEMO else '').lower()
 ap=os.getenv('ADMIN_PASSWORD','AdminDemo2026!' if DEMO else '')
 if admin and ap and not q('SELECT id FROM users WHERE email=:e',e=admin): add_user('Operations administrator',admin,ap,'admin')
 if DEMO and not q('SELECT id FROM users WHERE email=:e',e='citizen@civiccloud.demo'):
  u=add_user('Demo citizen','citizen@civiccloud.demo','CitizenDemo2026!')
  samples=[('Water supply interruption','Water','Soran','Pending','High'),('Road surface damage','Roads','Erbil','In progress','Medium'),('Streetlight not working','Streetlights','Duhok','Resolved','Low'),('Waste collection needed','Waste','Sulaymaniyah','In review','Medium'),('Electricity supply outage','Electricity','Zakho','Pending','High'),('Blocked drainage channel','Drainage','Halabja','Resolved','High'),('Damaged roadside barrier','Roads','Koya','In progress','Medium'),('Overflowing waste bins','Waste','Ranya','Pending','Medium'),('Public park maintenance','Environment','Akre','Resolved','Low'),('Traffic signal malfunction','Traffic','Chamchamal','In review','High'),('Water pressure problem','Water','Shaqlawa','In progress','Medium'),('Streetlight repair','Streetlights','Kalar','Resolved','Low')]
  for i,(title,cat,city,status,priority) in enumerate(samples):
   p=CITY[city]; created=(datetime.now(timezone.utc)-timedelta(hours=9+i*8)).isoformat(timespec='microseconds'); resolved=now() if status=='Resolved' else None
   rid='CC-DEMO-'+str(i+1).zfill(3)
   run('INSERT INTO reports VALUES (:id,:u,:t,:d,:c,:city,:g,:lat,:lon,:s,:p,NULL,NULL,:cr,:up,:rs,1)',id=rid,u=u,t=title,d='Fictional sample report; not a verified incident.',c=cat,city=city,g=p['gov'],lat=p['lat']+0.007,lon=p['lon']+0.008,s=status,p=priority,cr=created,up=created,rs=resolved)

@asynccontextmanager
async def lifespan(app): init(); yield
app=FastAPI(title='CivicCloud Kurdistan',lifespan=lifespan)
app.add_middleware(SessionMiddleware,secret_key=SECRET,https_only=os.getenv('HTTPS_ONLY','false').lower()=='true',same_site='lax',max_age=86400)
app.mount('/static',StaticFiles(directory=ROOT/'static'),name='static')
@app.middleware('http')
async def headers(request,call_next):
 response=await call_next(request); response.headers['X-Content-Type-Options']='nosniff'; response.headers['Referrer-Policy']='strict-origin-when-cross-origin'; response.headers['X-Frame-Options']='DENY'
 if request.url.path.startswith('/api'): response.headers['Cache-Control']='no-store'
 return response

def user(req,required=False,admin=False):
 uid=req.session.get('uid'); rows=q('SELECT id,name,email,role FROM users WHERE id=:id',id=uid) if uid else []
 u=rows[0] if rows else None
 if required and not u: raise HTTPException(401,'Sign in to continue.')
 if admin and (not u or u['role']!='admin'): raise HTTPException(403,'Administrator access required.')
 return u

def csrf(req):
 token=req.session.get('csrf',''); sent=req.headers.get('X-CSRF-Token','')
 if not token or not hmac.compare_digest(token,sent): raise HTTPException(403,'Refresh the page and try again.')

def token(req):
 if not req.session.get('csrf'): req.session['csrf']=secrets.token_urlsafe(24)
 return req.session['csrf']

def get_report(rid):
 rows=q('SELECT * FROM reports WHERE id=:id',id=rid)
 if not rows: raise HTTPException(404,'Report not found.')
 return rows[0]

def safe_report(r,u=None):
 r=dict(r); owner=u and (u['id']==r['user_id'] or u['role']=='admin')
 r['mine']=bool(u and u['id']==r['user_id']); r['can_view_photo']=bool(owner)
 r['photo']=bool(r['photo']) if owner else False; r['after_photo']=bool(r['after_photo']) if owner else False
 r.pop('user_id',None)
 # Public map shows approximate coordinates and no free-text descriptions or titles from real users.
 if not owner and not r['demo']:
  r['lat']=round(r['lat'],2); r['lon']=round(r['lon'],2); r['title']=r['category']+' issue'; r['description']='Public summary; details are visible to the reporter and administrators.'
 r['votes']=int(r.get('votes',0)); return r

def save_photo(f):
 if not f or not f.filename: return None
 raw=f.file.read(8*1024*1024+1)
 if len(raw)>8*1024*1024: raise HTTPException(413,'Photo must be under 8 MB.')
 try:
  with Image.open(io.BytesIO(raw)) as im:
   if im.format not in ('JPEG','PNG','WEBP') or im.width*im.height>25_000_000: raise ValueError()
   im=ImageOps.exif_transpose(im).convert('RGB'); im.thumbnail((1600,1600)); out=io.BytesIO(); im.save(out,'JPEG',quality=86); b=out.getvalue()
 except (ValueError,UnidentifiedImageError,OSError,Image.DecompressionBombError): raise HTTPException(400,'Upload a valid JPEG, PNG or WebP image.')
 key=uuid.uuid4().hex+'.jpg'
 if S3: S3.put_object(Bucket=BUCKET,Key=key,Body=b,ContentType='image/jpeg')
 else: (UPLOAD/key).write_bytes(b)
 return key

def priority(cat,severity):
 if severity=='Urgent': return 'High'
 if severity=='Minor': return 'Low'
 return 'High' if cat in ('Electricity','Water','Drainage','Traffic') else 'Medium' if cat in ('Roads','Waste') else 'Low'

@app.get('/')
def index(): return FileResponse(ROOT/'templates'/'index.html')
@app.get('/api/session')
def session(req:Request): return {'user':user(req),'csrf':token(req),'demo':DEMO,'database':'SQLite (local)' if DB.startswith('sqlite') else 'PostgreSQL','storage':'Cloud object storage' if S3 else 'Local object files','compute':'FastAPI'}
@app.get('/api/health')
def health(): q('SELECT 1 AS ok'); return {'status':'ok','database':'sqlite' if DB.startswith('sqlite') else 'postgresql','storage':'s3' if S3 else 'local'}
@app.post('/api/login')
async def login(req:Request):
 csrf(req); d=await req.json(); e=str(d.get('email','')).strip().lower(); p=str(d.get('password',''))[:256]
 rows=q('SELECT * FROM users WHERE email=:e',e=e)
 if not rows or not verify(p,rows[0]['password']): raise HTTPException(401,'Incorrect email or password.')
 req.session.clear(); req.session['uid']=rows[0]['id']; return {'user':user(req),'csrf':token(req)}
@app.post('/api/register')
async def register(req:Request):
 csrf(req); d=await req.json(); n=str(d.get('name','')).strip(); e=str(d.get('email','')).strip().lower(); p=str(d.get('password',''))
 if not 2<=len(n)<=80 or not 5<=len(e)<=150 or '@' not in e or not 8<=len(p)<=128: raise HTTPException(400,'Enter a name, valid email and password of at least 8 characters.')
 try: uid=add_user(n,e,p)
 except IntegrityError: raise HTTPException(409,'Email already registered.')
 req.session.clear(); req.session['uid']=uid; return {'user':user(req),'csrf':token(req)}
@app.post('/api/logout')
def logout(req:Request): csrf(req); req.session.clear(); return {'csrf':token(req)}
@app.get('/api/reports')
def reports(req:Request):
 u=user(req); rows=q('SELECT r.*, (SELECT COUNT(*) FROM votes v WHERE v.report_id=r.id) AS votes FROM reports r ORDER BY created DESC')
 voted={r['report_id'] for r in q('SELECT report_id FROM votes WHERE user_id=:u',u=u['id'])} if u else set()
 return [dict(safe_report(r,u),voted=r['id'] in voted) for r in rows]
@app.post('/api/reports',status_code=201)
def create(req:Request,title:str=Form(...),description:str=Form(...),category:str=Form(...),city:str=Form(...),lat:float=Form(...),lon:float=Form(...),severity:str=Form('Normal'),photo:UploadFile|None=File(None)):
 csrf(req); u=user(req,True); title=title.strip(); description=description.strip()
 if not 4<=len(title)<=100 or not 10<=len(description)<=1200 or category not in CATS or city not in CITY or severity not in ('Minor','Normal','Urgent'): raise HTTPException(400,'Check title, description, category and district.')
 if not(math.isfinite(lat) and math.isfinite(lon) and 34.1<=lat<=37.5 and 42.2<=lon<=46.5): raise HTTPException(400,'Select a location within the regional map.')
 rid='CC-'+uuid.uuid4().hex[:10].upper(); t=now(); key=save_photo(photo)
 run('INSERT INTO reports VALUES (:id,:u,:t,:d,:c,:city,:g,:lat,:lon,\'Pending\',:p,:photo,NULL,:cr,:cr,NULL,0)',id=rid,u=u['id'],t=title,d=description,c=category,city=city,g=CITY[city]['gov'],lat=lat,lon=lon,p=priority(category,severity),photo=key,cr=t)
 run('INSERT INTO updates VALUES (:id,:r,:m,:s,:t)',id=uuid.uuid4().hex,r=rid,m='Report received by CivicCloud.',s='Pending',t=t)
 return safe_report(get_report(rid),u)
@app.get('/api/reports/{rid}/updates')
def updates(rid:str,req:Request):
 r=get_report(rid); u=user(req,True)
 if u['role']!='admin' and u['id']!=r['user_id']: raise HTTPException(403,'Private report history.')
 return q('SELECT message,status,created FROM updates WHERE report_id=:id ORDER BY created DESC',id=rid)
@app.post('/api/reports/{rid}/vote')
def vote(rid:str,req:Request):
 csrf(req); u=user(req,True); get_report(rid)
 try: run('INSERT INTO votes VALUES (:r,:u)',r=rid,u=u['id'])
 except IntegrityError: pass
 return {'ok':True}
@app.post('/api/reports/{rid}/status')
def status(rid:str,req:Request,status:str=Form(...),priority_value:str=Form(...),message:str=Form(''),after_photo:UploadFile|None=File(None)):
 csrf(req); u=user(req,True,True); r=get_report(rid)
 if status not in STATES or priority_value not in ('Low','Medium','High') or len(message)>500: raise HTTPException(400,'Invalid status, priority or note.')
 t=now(); key=save_photo(after_photo) or r['after_photo']; resolved=(r['resolved'] or t) if status=='Resolved' else None
 with engine.begin() as c:
  c.execute(text('UPDATE reports SET status=:s,priority=:p,updated=:t,resolved=:rs,after_photo=:a WHERE id=:id'),dict(s=status,p=priority_value,t=t,rs=resolved,a=key,id=rid))
  c.execute(text('INSERT INTO updates VALUES (:id,:r,:m,:s,:t)'),dict(id=uuid.uuid4().hex,r=rid,m=message.strip() or 'Status updated to '+status,s=status,t=t))
 return safe_report(get_report(rid),u)
@app.get('/api/reports/{rid}/photo/{kind}')
def photo(rid:str,kind:str,req:Request):
 r=get_report(rid); u=user(req,True)
 if u['role']!='admin' and u['id']!=r['user_id']: raise HTTPException(403,'Private attachment.')
 if kind not in ('before','after'): raise HTTPException(404)
 key=r['photo' if kind=='before' else 'after_photo']
 if not key: raise HTTPException(404)
 if S3: return Response(S3.get_object(Bucket=BUCKET,Key=key)['Body'].read(),media_type='image/jpeg')
 return FileResponse(UPLOAD/key,media_type='image/jpeg')
@app.get('/api/notifications')
def notifications(req:Request):
 u=user(req,True); return q('SELECT u.message,u.status,u.created,r.title,r.id AS report_id FROM updates u JOIN reports r ON r.id=u.report_id WHERE r.user_id=:id ORDER BY u.created DESC LIMIT 30',id=u['id'])
if __name__=='__main__':
 import uvicorn
 uvicorn.run('app:app',host='127.0.0.1',port=int(os.getenv('PORT','8000')))
