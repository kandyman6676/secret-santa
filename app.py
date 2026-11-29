import os, sqlite3, secrets, hmac, hashlib, time
from pathlib import Path
from flask import Flask, request, session, jsonify, send_from_directory
from werkzeug.security import generate_password_hash, check_password_hash
app=Flask(__name__)
app.secret_key=os.environ['SECRET_KEY']
ADMIN=os.environ['ADMIN_PASSWORD']
if len(app.secret_key)<32 or app.secret_key.startswith('replace-'): raise RuntimeError('Set a random session secret of at least 32 characters')
if len(ADMIN)<12 or ADMIN.casefold()=='christmas' or ADMIN.startswith('replace-'): raise RuntimeError('Set a unique admin password of at least 12 characters')
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Strict', SESSION_COOKIE_SECURE=os.getenv('SECURE_COOKIE','1')=='1')
DB=Path(os.getenv('DB_PATH','data/santa.db')); DB.parent.mkdir(parents=True,exist_ok=True)
def db():
 c=sqlite3.connect(DB,timeout=20); c.row_factory=sqlite3.Row; return c
with db() as c:
 c.execute('CREATE TABLE IF NOT EXISTS people (name TEXT PRIMARY KEY COLLATE NOCASE, password TEXT NOT NULL, recipient TEXT, revealed INTEGER NOT NULL DEFAULT 0)')
 c.execute('CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY,value TEXT)')
 if not c.execute("SELECT 1 FROM meta WHERE key='initialized'").fetchone():
  c.execute("INSERT INTO meta VALUES ('initialized','1')")
def credential(value): return hmac.new(app.secret_key.encode(),value.encode(),hashlib.sha256).hexdigest()
@app.before_request
def validate_session():
 if not session.get('name'): return
 if session.get('admin'): value=ADMIN
 else:
  with db() as c: row=c.execute('SELECT password FROM people WHERE name=?',(session['name'],)).fetchone()
  value=row['password'] if row else None
 if value is None or not hmac.compare_digest(session.get('credential',''),credential(value)): session.clear()
def error(msg,status=400): return jsonify(error=msg),status
@app.after_request
def headers(r):
 r.headers['Cache-Control']='no-store'; r.headers['X-Content-Type-Options']='nosniff'; r.headers['Referrer-Policy']='no-referrer'; r.headers['X-Frame-Options']='DENY'; return r
@app.before_request
def csrf():
 if request.method=='POST' and request.headers.get('X-Santa-Request')!='1': return error('Invalid request',403)
@app.get('/')
def home(): return send_from_directory('templates','index.html')
# Lightweight per-IP login throttling; production proxy should also rate limit.
attempts={}
@app.post('/api/login')
def login():
 key=request.remote_addr; now=time.monotonic(); a=[x for x in attempts.get(key,[]) if now-x<60]; attempts[key]=a
 if len(a)>=12:return error('Too many attempts. Try again in a minute.',429)
 a.append(now)
 d=request.get_json() or {}; name=str(d.get('name','')).strip(); pw=str(d.get('password',''))
 with db() as c: p=c.execute('SELECT * FROM people WHERE name=?',(name,)).fetchone()
 admin=name.casefold()=='admin' and hmac.compare_digest(pw.encode(),ADMIN.encode())
 if not admin and (not p or not check_password_hash(p['password'],pw)): return error('Incorrect username or password.',401)
 session.clear();session['name']='admin' if admin else p['name'];session['admin']=admin
 session['credential']=credential(ADMIN if admin else p['password'])
 return jsonify(ok=True)
@app.post('/api/logout')
def logout(): session.clear();return jsonify(ok=True)
@app.get('/api/state')
def state():
 name=session.get('name'); admin=session.get('admin',False)
 if not name:return error('Please log in.',401)
 with db() as c:
  rows=c.execute('SELECT name,recipient,revealed FROM people ORDER BY rowid').fetchall()
  p=next((x for x in rows if x['name']==name),None)
  if not admin and not p:session.clear();return error('Account removed.',401)
  return jsonify(name=name,admin=admin,names=[x['name'] for x in rows],count=sum(x['revealed'] for x in rows),locked=any(x['recipient'] for x in rows),recipient=p['recipient'] if p and p['revealed'] else None)
@app.post('/api/draw')
def draw():
 if not session.get('name') or session.get('admin'):return error('Participant login required.',403)
 with db() as c:
  c.execute('BEGIN IMMEDIATE'); rows=c.execute('SELECT * FROM people ORDER BY rowid').fetchall(); names=[x['name'] for x in rows]; name=session['name']
  if name not in names:return error('Account removed.',401)
  if any(x['name']==name and x['revealed'] for x in rows):return error('Your draw is already saved. Log in to view your recipient.',409)
  if len(names)<2:return error('At least two participants are needed.')
  if not any(x['recipient'] for x in rows):
   shuffled=names.copy(); rng=secrets.SystemRandom()
   while True:
    rng.shuffle(shuffled)
    if all(a!=b for a,b in zip(names,shuffled)):break
   c.executemany('UPDATE people SET recipient=? WHERE name=?',zip(shuffled,names))
  c.execute('UPDATE people SET revealed=1 WHERE name=?',(name,)); recipient=c.execute('SELECT recipient FROM people WHERE name=?',(name,)).fetchone()[0]
  return jsonify(recipient=recipient)
@app.post('/api/admin')
def admin():
 if not session.get('admin'):return error('Administrator login required.',403)
 d=request.get_json() or {}; action=d.get('action'); name=str(d.get('name','')).strip()
 with db() as c:
  c.execute('BEGIN IMMEDIATE')
  if action=='reset':
   if not hmac.compare_digest(str(d.get('password','')).encode(),ADMIN.encode()):return error('Incorrect admin password.',403)
   c.execute('UPDATE people SET recipient=NULL,revealed=0')
  elif action in ('add','remove'):
   if c.execute('SELECT 1 FROM people WHERE recipient IS NOT NULL LIMIT 1').fetchone():return error('Reset the draw before changing the participant list.')
   if not name or len(name)>80 or name.casefold()=='admin':return error('Invalid participant name.')
   if action=='add':
    pw=d.get('newPassword','christmas')
    if not isinstance(pw,str) or not 8<=len(pw)<=128:return error('Use a password of 8–128 characters.')
    try:c.execute('INSERT INTO people(name,password) VALUES (?,?)',(name,generate_password_hash(pw)))
    except sqlite3.IntegrityError:return error('Name already exists.')
   else:c.execute('DELETE FROM people WHERE name=?',(name,))
  elif action=='password':
   pw=d.get('newPassword','')
   if not isinstance(pw,str) or not 8<=len(pw)<=128:return error('Use a password of 8–128 characters.')
   if not c.execute('UPDATE people SET password=? WHERE name=?',(generate_password_hash(pw),name)).rowcount:return error('Unknown participant.')
  else:return error('Unknown action.')
 return jsonify(ok=True)
