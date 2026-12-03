import os,json,time,math,hashlib,sqlite3,threading,urllib.request,urllib.parse,urllib.error,socket
from datetime import datetime,timezone,timedelta
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
ROOT=Path(__file__).resolve().parent
MODELS=dict(gfs025=.25,ecmwf_ifs025=.25,ecmwf_ifs=.07,ecmwf_aifs025_single=.25,icon_global=.12,cmc_gem_gdps=.15,jma_gsm=.5,ukmo_global_deterministic_10km=.09,meteofrance_arpege_world=.25,cma_grapes_global=.125,ncep_aigfs025=.25,bom_access_global=.15)
HOSTS={'live':'api','archive':'historical-forecast-api','run':'single-runs-api'}
DB=os.getenv('RAIN_CACHE',str(ROOT/'forecast-cache.sqlite3'))
LIMIT=int(os.getenv('RAIN_DAILY_POINT_LIMIT','6000'))
KEY=os.getenv('OPEN_METEO_API_KEY','')
LOCK=threading.Lock()
SLOTS=threading.BoundedSemaphore(3)
class APIError(Exception):
 def __init__(self,status,code,message):self.status=status;self.code=code;super().__init__(message)
def db():
 c=sqlite3.connect(DB,timeout=10)
 c.execute('CREATE TABLE IF NOT EXISTS cache(k TEXT PRIMARY KEY,t REAL,data TEXT)')
 c.execute('CREATE TABLE IF NOT EXISTS quota(day TEXT PRIMARY KEY,n INTEGER)')
 return c
def finite(v):return type(v) in (int,float) and math.isfinite(v)
def hour(s):
 try:
  d=datetime.strptime(s,'%Y-%m-%dT%H:%M').replace(tzinfo=timezone.utc)
  if d.minute:raise ValueError()
  return d
 except (ValueError,TypeError):raise APIError(400,'invalid_date','Waktu harus ISO UTC dan jam bulat.')
def prepare(p):
 if not isinstance(p,dict):raise APIError(400,'invalid_request','JSON objek diperlukan.')
 m=p.get('model');s=p.get('source');a=hour(p.get('start'));b=hour(p.get('end'))
 if m not in MODELS or s not in HOSTS:raise APIError(400,'invalid_model','Model atau sumber tidak didukung.')
 if b<=a or b-a>timedelta(days=31 if s=='archive' else 16):raise APIError(400,'invalid_range','Rentang waktu tidak valid atau terlalu panjang.')
 q={'models':m,'hourly':'precipitation','timezone':'GMT','precipitation_unit':'mm','start_hour':(a+timedelta(hours=1)).strftime('%Y-%m-%dT%H:%M'),'end_hour':b.strftime('%Y-%m-%dT%H:%M')}
 if s=='run':
  if hour(p.get('run'))>a:raise APIError(400,'invalid_run','Inisialisasi harus sebelum awal periode.')
  q['run']=p['run']
 if 'bbox' in p:
  bb=p['bbox']
  if not isinstance(bb,list) or len(bb)!=4 or not all(map(finite,bb)):raise APIError(400,'invalid_bbox','Bounding box tidak valid.')
  so,w,n,e=bb
  if not(-13<=so<n<=9 and 93<=w<e<=143 and n-so<=6 and e-w<=6):raise APIError(400,'invalid_bbox','Perbesar peta untuk memilih area.')
  step=MODELS[m];cost=(math.ceil((n-so)/step)+1)*(math.ceil((e-w)/step)+1)
  if cost>400:raise APIError(400,'invalid_bbox','Area terlalu luas untuk model ini.')
  q['bounding_box']=','.join(map(str,bb))
 else:
  pts=p.get('points')
  if not isinstance(pts,list) or not 1<=len(pts)<=25 or any(not isinstance(t,list) or len(t)!=2 or not all(map(finite,t)) or not(-13<=t[0]<=9 and 93<=t[1]<=143) for t in pts):raise APIError(400,'invalid_points','Pilih 1–25 koordinat Indonesia.')
  q.update(latitude=','.join(str(t[0]) for t in pts),longitude=','.join(str(t[1]) for t in pts),elevation=','.join(['nan']*len(pts)),cell_selection='nearest');cost=len(pts)
 cost*=max(1,math.ceil((b-a).total_seconds()/(14*86400)))
 host=HOSTS[s]
 if KEY:host='customer-'+host;q['apikey']=KEY
 return 'https://'+host+'.open-meteo.com/v1/forecast?'+urllib.parse.urlencode(q),cost,s
def parse_upstream(data):
 if isinstance(data,dict) and data.get('error'):raise APIError(422,'upstream_rejected',str(data.get('reason','Data ditolak API'))[:400])
 seq=data if isinstance(data,list) else [data]
 if not seq or len(seq)>400:raise APIError(502,'invalid_response','Jumlah grid respons tidak valid.')
 for d in seq:
  if not isinstance(d,dict) or not finite(d.get('latitude')) or not finite(d.get('longitude')) or d.get('utc_offset_seconds')!=0 or d.get('hourly_units',{}).get('precipitation')!='mm':raise APIError(502,'invalid_response','Metadata API tidak valid.')
  h=d.get('hourly',{});t=h.get('time');v=h.get('precipitation')
  if not isinstance(t,list) or not isinstance(v,list) or len(t)!=len(v) or not all(isinstance(x,str) for x in t) or not all(x is None or finite(x) and x>=0 for x in v):raise APIError(502,'invalid_response','Time series API tidak valid.')
 return data
def retrieve(url):
 for attempt in range(2):
  try:
   req=urllib.request.Request(url,headers={'Accept':'application/json','User-Agent':'RainForecast-Indonesia/5.0'})
   with urllib.request.urlopen(req,timeout=18) as r:
    raw=r.read(12*1024*1024+1)
    if len(raw)>12*1024*1024:raise APIError(502,'response_too_large','Perkecil area atau rentang.')
    return parse_upstream(json.loads(raw))
  except urllib.error.HTTPError as e:
   try:reason=json.loads(e.read(8192)).get('reason','')
   except Exception:reason=''
   if KEY:reason=reason.replace(KEY,'[redacted]')
   if e.code==429:raise APIError(429,'upstream_quota','Kuota Open-Meteo tercapai.')
   if 400<=e.code<500:raise APIError(422,'upstream_rejected',f'Open-Meteo HTTP {e.code}: {reason[:350]}')
   if attempt:raise APIError(503,'upstream_unavailable',f'Open-Meteo HTTP {e.code}')
  except (urllib.error.URLError,TimeoutError) as e:
   if isinstance(getattr(e,'reason',e),socket.gaierror):raise APIError(503,'dns','DNS Open-Meteo gagal pada server.')
   if attempt:raise APIError(503,'network','Server gagal menghubungi Open-Meteo.')
  except (json.JSONDecodeError,UnicodeError):raise APIError(502,'invalid_json','Respons API bukan JSON valid.')
  time.sleep(1.2)
def forecast(p):
 url,cost,s=prepare(p);k=hashlib.sha256(url.encode()).hexdigest();ttl=600 if s=='live' else 86400
 with db() as c:
  row=c.execute('SELECT t,data FROM cache WHERE k=?',(k,)).fetchone()
  if row and time.time()-row[0]<ttl:return json.loads(row[1]),'HIT'
 if not SLOTS.acquire(timeout=2):raise APIError(503,'busy','Server sibuk; coba kembali.')
 try:
  day=datetime.now(timezone.utc).date().isoformat()
  with LOCK,db() as c:
   row=c.execute('SELECT n FROM quota WHERE day=?',(day,)).fetchone();used=row[0] if row else 0
   if used+cost>LIMIT:raise APIError(429,'local_quota','Kuota harian aplikasi tercapai.')
   c.execute('INSERT OR REPLACE INTO quota VALUES (?,?)',(day,used+cost))
   c.execute('DELETE FROM quota WHERE day<>?',(day,))
  data=retrieve(url)
  with db() as c:
   c.execute('INSERT OR REPLACE INTO cache VALUES (?,?,?)',(k,time.time(),json.dumps(data,allow_nan=False)))
   c.execute('DELETE FROM cache WHERE t<?',(time.time()-7*86400,))
   c.execute('DELETE FROM cache WHERE k IN (SELECT k FROM cache ORDER BY t DESC LIMIT -1 OFFSET 500)')
  return data,'MISS'
 finally:SLOTS.release()
class Handler(BaseHTTPRequestHandler):
 def send_json(self,obj,status=200,cache='NONE'):
  body=json.dumps(obj,ensure_ascii=False,allow_nan=False).encode()
  self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.send_header('X-Rain-Cache',cache);self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(body)
 def do_GET(self):
  path=urllib.parse.urlsplit(self.path).path
  if path=='/api/health':return self.send_json({'status':'ok','backend':'RainForecast 5','upstream':'not tested by health','commercial_key_configured':bool(KEY)})
  if path in ('/','/index.html'):
   body=(ROOT/'index.html').read_bytes();self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-cache');self.end_headers();self.wfile.write(body);return
  self.send_json({'error':True,'reason':'Halaman tidak ditemukan.'},404)
 def do_POST(self):
  if self.path!='/api/forecast':return self.send_json({'error':True,'reason':'Endpoint tidak ditemukan.'},404)
  try:
   if self.headers.get('Content-Type','').split(';')[0]!='application/json':raise APIError(415,'content_type','Gunakan application/json.')
   n=int(self.headers.get('Content-Length','0'))
   if not 0<n<=20000:raise APIError(400,'body_size','Ukuran request tidak valid.')
   data,cache=forecast(json.loads(self.rfile.read(n)));self.send_json(data,cache=cache)
  except APIError as e:self.send_json({'error':True,'code':e.code,'reason':str(e)},e.status)
  except (ValueError,TypeError):self.send_json({'error':True,'code':'invalid_json','reason':'JSON tidak valid.'},400)
  except (BrokenPipeError,ConnectionResetError):pass
  except Exception as e:
   print('Internal error:',type(e).__name__,flush=True);self.send_json({'error':True,'code':'server_error','reason':'Kesalahan internal server.'},500)
if __name__=='__main__':
 import argparse,webbrowser
 p=argparse.ArgumentParser();p.add_argument('--open',action='store_true');p.add_argument('--host',default=os.getenv('HOST','127.0.0.1'));p.add_argument('--port',type=int,default=int(os.getenv('PORT','8765')));a=p.parse_args()
 with db():pass
 server=ThreadingHTTPServer((a.host,a.port),Handler)
 if a.open:threading.Timer(.5,lambda:webbrowser.open(f'http://127.0.0.1:{a.port}/')).start()
 server.serve_forever()
