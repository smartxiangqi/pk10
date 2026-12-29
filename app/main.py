import os,json,sqlite3,hashlib,hmac,secrets,time,base64,urllib.request
from pathlib import Path
from datetime import datetime,timezone
from typing import Optional
from fastapi import FastAPI,HTTPException,Header,Depends,Query
from fastapi.responses import HTMLResponse,FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel,Field

ROOT=Path(__file__).resolve().parent.parent
DATA=Path(os.getenv("PK10_DB",str(ROOT/"data"/"pk10.sqlite3")))
DATA.parent.mkdir(parents=True,exist_ok=True)
SECRET=os.getenv("PK10_SECRET","dev-only-change-this-secret")
ADMIN=os.getenv("PK10_ADMIN_USER","admin")
ADMIN_PASSWORD=os.getenv("PK10_ADMIN_PASSWORD","ChangeMe123!")
app=FastAPI(title="PK10 综合模拟平台",description="仅使用虚构模拟数据，不提供真实投注或资金服务")
app.mount("/static",StaticFiles(directory=str(ROOT/"app"/"static")),name="static")
def now(): return datetime.now(timezone.utc).isoformat(timespec="seconds")
def db():
 c=sqlite3.connect(DATA);c.row_factory=sqlite3.Row;return c
def ph(p,s=None):
 s=s or secrets.token_hex(16)
 return s+"$"+hashlib.pbkdf2_hmac("sha256",p.encode(),s.encode(),180000).hex()
def check(p,v):
 try:
  s,h=v.split("$",1);return hmac.compare_digest(ph(p,s).split("$",1)[1],h)
 except:return False
def init():
 c=db();c.executescript("""
 CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,username TEXT UNIQUE,password TEXT,admin INTEGER DEFAULT 0,active INTEGER DEFAULT 1,points INTEGER DEFAULT 1000,created TEXT);
 CREATE TABLE IF NOT EXISTS draws(id INTEGER PRIMARY KEY,issue TEXT UNIQUE,numbers TEXT,created TEXT);
 CREATE TABLE IF NOT EXISTS notices(id INTEGER PRIMARY KEY,title TEXT,body TEXT,published INTEGER DEFAULT 1,created TEXT);
 CREATE TABLE IF NOT EXISTS logs(id INTEGER PRIMARY KEY,action TEXT,detail TEXT,created TEXT);
 CREATE TABLE IF NOT EXISTS macau_draws(id INTEGER PRIMARY KEY,issue TEXT UNIQUE,numbers TEXT,draw_time TEXT,raw TEXT,fetched_at TEXT);
 """)
 if not c.execute("select id from users where username=?",(ADMIN,)).fetchone():c.execute("insert into users(username,password,admin,points,created) values(?,?,1,0,?)",(ADMIN,ph(ADMIN_PASSWORD),now()))
 if not c.execute("select id from draws limit 1").fetchone():
  samples=[[3,8,1,6,10,2,9,4,7,5],[7,2,9,1,5,10,3,8,4,6],[4,10,6,2,8,1,5,9,3,7],[9,5,2,7,1,4,10,6,8,3],[1,6,10,3,7,9,2,5,8,4]]
  for i,n in enumerate(samples,1):c.execute("insert into draws(issue,numbers,created) values(?,?,?)",(f"SIM-{datetime.now().strftime('%Y%m%d')}-{i:03}",json.dumps(n),now()))
 if not c.execute("select id from notices limit 1").fetchone():c.execute("insert into notices(title,body,created) values(?,?,?)",("欢迎使用 PK10 模拟平台","所有期号、号码均为虚构模拟数据，不代表任何真实开奖。",now()))
 c.commit();c.close()
def token(u):
 p=base64.urlsafe_b64encode(json.dumps({"id":u["id"],"exp":int(time.time())+43200}).encode()).decode().rstrip("=")
 return p+"."+hmac.new(SECRET.encode(),p.encode(),hashlib.sha256).hexdigest()
def auth(authorization:Optional[str]=Header(None)):
 try:
  p,s=authorization[7:].split(".");assert hmac.compare_digest(s,hmac.new(SECRET.encode(),p.encode(),hashlib.sha256).hexdigest())
  uid=json.loads(base64.urlsafe_b64decode(p+"="*(-len(p)%4)))["id"]
  c=db();u=c.execute("select id,username,admin,active,points,created from users where id=?",(uid,)).fetchone();c.close()
  if not u or not u["active"]:raise ValueError()
  return dict(u)
 except:raise HTTPException(401,"请先登录或重新登录")
def isadmin(u=Depends(auth)):
 if not u["admin"]:raise HTTPException(403,"需要管理员权限")
 return u
def log(c,a,action,detail):c.execute("insert into logs(action,detail,created) values(?,?,?)",(action,detail,now()))
class Cred(BaseModel):
 username:str=Field(min_length=3,max_length=32,pattern=r"^[A-Za-z0-9_]+$")
 password:str=Field(min_length=8,max_length=128)
class LoginCred(BaseModel):
 username:str=Field(min_length=3,max_length=32,pattern=r"^[A-Za-z0-9_]+$")
 password:str=Field(min_length=1,max_length=128)
class Draw(BaseModel):
 issue:str=Field(min_length=1,max_length=50)
 numbers:list[int]
class Notice(BaseModel):
 title:str=Field(min_length=1,max_length=100)
 body:str=Field(min_length=1,max_length=3000)
 published:bool=True
@app.on_event("startup")
def startup():init()
@app.get("/",response_class=HTMLResponse)
def home():return (ROOT/"app/static/index.html").read_text(encoding="utf8")

MACAU_PK10_API="https://macaumarksix.com/api/macaujc5.com"
_macau_cache={"at":0,"data":None}
def fetch_macau_pk10():
 now_ts=time.time()
 if _macau_cache["data"] and now_ts-_macau_cache["at"]<20:
  return _macau_cache["data"]
 req=urllib.request.Request(MACAU_PK10_API,headers={"User-Agent":"PK10-Simulation/1.0","Accept":"application/json"})
 try:
  with urllib.request.urlopen(req,timeout=8) as response:
   payload=json.loads(response.read(1024*256).decode("utf-8"))
 except Exception as e:
  raise HTTPException(502,"第三方开奖接口暂时无法访问")
 item=payload[0] if isinstance(payload,list) and payload else payload
 if not isinstance(item,dict):
  raise HTTPException(502,"第三方接口返回格式不正确")
 issue=str(item.get("expect") or "").strip()
 draw_time=str(item.get("openTime") or "").strip()
 code=str(item.get("openCode") or "").strip()
 try:
  numbers=[int(x.strip()) for x in code.split(",")]
  if len(numbers)!=10 or sorted(numbers)!=list(range(1,11)) or not issue or not draw_time:
   raise ValueError()
  datetime.strptime(draw_time,"%Y-%m-%d %H:%M:%S")
 except Exception:
  raise HTTPException(502,"第三方接口数据校验失败，未展示未经验证的号码")
 fetched=now()
 data={"issue":issue,"numbers":numbers,"draw_time":draw_time,"fetched_at":fetched,"source":MACAU_PK10_API,"simulated":False}
 c=db()
 c.execute("insert into macau_draws(issue,numbers,draw_time,raw,fetched_at) values(?,?,?,?,?) on conflict(issue) do update set numbers=excluded.numbers,draw_time=excluded.draw_time,raw=excluded.raw,fetched_at=excluded.fetched_at",(issue,json.dumps(numbers),draw_time,json.dumps(item,ensure_ascii=False),fetched))
 c.commit();c.close()
 _macau_cache.update({"at":now_ts,"data":data})
 return data
@app.get("/api/macau/latest")
def macau_latest():
 return fetch_macau_pk10()
@app.get("/api/macau/history")
def macau_history(limit:int=Query(50,ge=1,le=200)):
 c=db();rs=c.execute("select issue,numbers,draw_time,fetched_at from macau_draws order by draw_time desc,id desc limit ?",(limit,)).fetchall();c.close()
 return [{"issue":r["issue"],"numbers":json.loads(r["numbers"]),"draw_time":r["draw_time"],"fetched_at":r["fetched_at"],"simulated":False} for r in rs]

@app.get("/api/health")
def health():return {"status":"ok","mode":"simulation"}
@app.post("/api/register")
def register(b:Cred):
 c=db()
 try:
  cur=c.execute("insert into users(username,password,created) values(?,?,?)",(b.username,ph(b.password),now()));c.commit()
  u=dict(c.execute("select id,username,admin,active,points,created from users where id=?",(cur.lastrowid,)).fetchone())
  return {"token":token(u),"user":u}
 except sqlite3.IntegrityError:raise HTTPException(409,"用户名已存在")
 finally:c.close()
@app.post("/api/login")
def login(b:LoginCred):
 c=db();r=c.execute("select * from users where username=?",(b.username,)).fetchone();c.close()
 if not r or not r["active"] or not check(b.password,r["password"]):raise HTTPException(401,"用户名或密码错误")
 u={k:r[k] for k in ("id","username","admin","active","points","created")}
 return {"token":token(u),"user":u}
@app.get("/api/me")
def me(u=Depends(auth)):return u
@app.get("/api/draws")
def draws(q:str="",limit:int=Query(100,ge=1,le=500)):
 c=db();rs=c.execute("select * from draws where issue like ? order by id desc limit ?",("%"+q+"%",limit)).fetchall();c.close()
 return [{"id":r["id"],"issue":r["issue"],"numbers":json.loads(r["numbers"]),"simulated":True,"created":r["created"]} for r in rs]
@app.get("/api/stats")
def stats():
 c=db();rs=c.execute("select numbers from draws order by id desc limit 100").fetchall();c.close();freq=[0]*10;big=small=odd=even=0
 for r in rs:
  ns=json.loads(r["numbers"])
  for n in ns:freq[n-1]+=1
  s=ns[0]+ns[1];big+=s>=12;small+=s<12;odd+=s%2;even+=s%2==0
 return {"periods":len(rs),"frequency":freq,"top2":{"big":big,"small":small,"odd":odd,"even":even}}
@app.get("/api/notices")
def notices():
 c=db();rs=c.execute("select * from notices where published=1 order by id desc").fetchall();c.close()
 return [dict(id=r["id"],title=r["title"],body=r["body"],created=r["created"]) for r in rs]
@app.get("/api/admin/overview")
def overview(a=Depends(isadmin)):
 c=db();d={t:c.execute("select count(*) from "+t).fetchone()[0] for t in ("users","draws","notices","logs")};c.close();return d
@app.get("/api/admin/users")
def users(a=Depends(isadmin)):
 c=db();r=c.execute("select id,username,admin,active,points,created from users order by id desc").fetchall();c.close();return [dict(x) for x in r]
@app.patch("/api/admin/users/{uid}/status")
def user_status(uid:int,b:dict,a=Depends(isadmin)):
 active=b.get("active")
 if not isinstance(active,bool) or uid==a["id"] and not active:raise HTTPException(400,"状态参数无效")
 c=db();cur=c.execute("update users set active=? where id=?",(int(active),uid))
 if not cur.rowcount:c.close();raise HTTPException(404,"用户不存在")
 log(c,a,"user_status",str(uid));c.commit();c.close();return {"ok":True}
def valid_nums(ns):
 if len(ns)!=10 or sorted(ns)!=list(range(1,11)):raise HTTPException(422,"号码必须为 1 至 10 且不重复")
@app.post("/api/admin/draws")
def add_draw(b:Draw,a=Depends(isadmin)):
 valid_nums(b.numbers);c=db()
 try:c.execute("insert into draws(issue,numbers,created) values(?,?,?)",(b.issue,json.dumps(b.numbers),now()));log(c,a,"draw_add",b.issue);c.commit();return {"ok":True}
 except sqlite3.IntegrityError:raise HTTPException(409,"期号已存在")
 finally:c.close()
@app.put("/api/admin/draws/{did}")
def edit_draw(did:int,b:Draw,a=Depends(isadmin)):
 valid_nums(b.numbers);c=db();cur=c.execute("update draws set issue=?,numbers=? where id=?",(b.issue,json.dumps(b.numbers),did))
 if not cur.rowcount:c.close();raise HTTPException(404,"记录不存在")
 log(c,a,"draw_edit",b.issue);c.commit();c.close();return {"ok":True}
@app.delete("/api/admin/draws/{did}")
def del_draw(did:int,a=Depends(isadmin)):
 c=db();cur=c.execute("delete from draws where id=?",(did,))
 if not cur.rowcount:c.close();raise HTTPException(404,"记录不存在")
 log(c,a,"draw_delete",str(did));c.commit();c.close();return {"ok":True}
@app.get("/api/admin/notices")
def admin_notices(a=Depends(isadmin)):
 c=db();r=c.execute("select * from notices order by id desc").fetchall();c.close();return [dict(x) for x in r]
@app.post("/api/admin/notices")
def add_notice(b:Notice,a=Depends(isadmin)):
 c=db();cur=c.execute("insert into notices(title,body,published,created) values(?,?,?,?)",(b.title,b.body,int(b.published),now()));log(c,a,"notice_add",b.title);c.commit();c.close();return {"ok":True,"id":cur.lastrowid}
@app.put("/api/admin/notices/{nid}")
def edit_notice(nid:int,b:Notice,a=Depends(isadmin)):
 c=db();cur=c.execute("update notices set title=?,body=?,published=? where id=?",(b.title,b.body,int(b.published),nid))
 if not cur.rowcount:c.close();raise HTTPException(404,"公告不存在")
 log(c,a,"notice_edit",b.title);c.commit();c.close();return {"ok":True}
@app.delete("/api/admin/notices/{nid}")
def del_notice(nid:int,a=Depends(isadmin)):
 c=db();c.execute("delete from notices where id=?",(nid,));log(c,a,"notice_delete",str(nid));c.commit();c.close();return {"ok":True}
@app.get("/api/admin/logs")
def logs(a=Depends(isadmin)):
 c=db();r=c.execute("select * from logs order by id desc limit 300").fetchall();c.close();return [dict(x) for x in r]
@app.get("/api/admin/backup")
def backup(a=Depends(isadmin)):return FileResponse(DATA,filename="pk10-backup.sqlite3")
