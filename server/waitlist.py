import csv, hmac, io, json, os, re, sqlite3
from pathlib import Path
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit
ROOT = Path(__file__).resolve().parents[1]
DB = Path(os.environ.get('WAITLIST_DB', str(ROOT / '.private/waitlist.sqlite3')))
def connect():
    DB.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    db=sqlite3.connect(DB,timeout=15)
    db.execute('PRAGMA journal_mode=WAL')
    db.execute('PRAGMA synchronous=FULL')
    db.execute('CREATE TABLE IF NOT EXISTS applications(id INTEGER PRIMARY KEY, created_at TEXT DEFAULT CURRENT_TIMESTAMP, name TEXT, email TEXT UNIQUE COLLATE NOCASE, autograph INTEGER, phone TEXT, telegram TEXT, consent_version TEXT, consent_at TEXT DEFAULT CURRENT_TIMESTAMP)')
    return db

def save(data):
    if not isinstance(data,dict) or data.get('consent') is not True or data.get('website'): raise ValueError()
    fields=[]
    for key,limit in [('name',100),('email',254),('phone',40),('telegram',64)]:
        value=data.get(key,'')
        if not isinstance(value,str) or len(value)>limit or any(ord(c)<32 for c in value): raise ValueError()
        fields.append(value.strip())
    name,email,phone,telegram=fields
    if not name or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email): raise ValueError()
    if not isinstance(data.get('autograph',False),bool): raise ValueError()
    with connect() as db:
        db.execute('INSERT INTO applications(name,email,autograph,phone,telegram,consent_version) VALUES(?,?,?,?,?,?) ON CONFLICT(email) DO NOTHING',(name,email.lower(),int(data.get('autograph',False)),phone,telegram,'2026-11-23-v1'))
    return {'ok':True}

def export_csv():
    out=io.StringIO(newline=''); writer=csv.writer(out)
    writer.writerow(['id','created_at','name','email','autograph','phone','telegram','consent_version','consent_at'])
    with connect() as db:
        for row in db.execute('SELECT * FROM applications ORDER BY id'):
            writer.writerow(["'"+v if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')) else v for v in row])
    return ('\ufeff'+out.getvalue()).encode('utf-8')

class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*a,**kw): super().__init__(*a,directory=str(ROOT),**kw)
    def log_message(self,*a): pass
    def end_headers(self):
        self.send_header('X-Content-Type-Options','nosniff'); super().end_headers()
    def reply(self,code,value):
        payload=json.dumps(value,ensure_ascii=False).encode()
        self.send_response(code); self.send_header('Content-Type','application/json; charset=utf-8'); self.send_header('Cache-Control','no-store'); self.send_header('Content-Length',str(len(payload))); self.end_headers(); self.wfile.write(payload)
    def do_POST(self):
        if self.path!='/api/book-waitlist': return self.reply(404,{'error':'Не найдено'})
        origin=self.headers.get('Origin')
        if origin and origin!=os.environ.get('WAITLIST_ORIGIN','http://'+self.headers.get('Host','')): return self.reply(403,{'error':'Недопустимый источник'})
        if not self.headers.get('Content-Type','').startswith('application/json'): return self.reply(415,{'error':'Нужен JSON'})
        try:
            length=int(self.headers.get('Content-Length','0'))
            if not 0<length<=8192: return self.reply(413,{'error':'Размер запроса превышен'})
            result=save(json.loads(self.rfile.read(length)))
        except (ValueError,UnicodeError): return self.reply(400,{'error':'Проверьте поля и согласие'})
        except (sqlite3.Error,OSError): return self.reply(503,{'error':'Сохранение недоступно'})
        return self.reply(200,result)
    def do_GET(self):
        path=unquote(urlsplit(self.path).path)
        if path=='/api/book-waitlist/export.csv':
            token=os.environ.get('WAITLIST_ADMIN_TOKEN','')
            if len(token)<32 or not hmac.compare_digest(self.headers.get('Authorization',''),'Bearer '+token): return self.reply(401,{'error':'Нужен доступ администратора'})
            try: payload=export_csv()
            except (sqlite3.Error,OSError): return self.reply(503,{'error':'Выгрузка недоступна'})
            self.send_response(200); self.send_header('Content-Type','text/csv; charset=utf-8'); self.send_header('Content-Disposition','attachment; filename="book-waitlist.csv"'); self.send_header('Cache-Control','no-store'); self.end_headers(); self.wfile.write(payload); return
        if any(p.startswith('.') or p in ('server','src','scripts','tests','docs','node_modules') for p in Path(path).parts): return self.reply(404,{})
        if not path.endswith('/') and Path(path).suffix not in {'.html','.css','.js','.jpg','.jpeg','.png','.webp','.avif','.svg','.ico','.woff','.woff2','.pdf'}: return self.reply(404,{})
        super().do_GET()
    def do_HEAD(self): self.reply(405,{})
    def list_directory(self,path): self.reply(404,{})
if __name__=='__main__':
    print('http://127.0.0.1:8765/predzapis-debug-vygoraniya/',flush=True)
    ThreadingHTTPServer(('127.0.0.1',int(os.environ.get('PORT','8765'))),Handler).serve_forever()
