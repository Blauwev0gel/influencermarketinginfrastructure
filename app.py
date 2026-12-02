import os, sqlite3, secrets, hmac, re, datetime, json
from pathlib import Path
from flask import Flask, request, session, redirect, abort, render_template, Response, url_for
from markupsafe import escape
from xml.sax.saxutils import escape as xml

app=Flask(__name__)
app.secret_key=os.environ.get("IMI_SECRET") or secrets.token_hex(32)
app.config.update(SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE="Strict",SESSION_COOKIE_SECURE=os.getenv("IMI_SECURE","1")=="1",MAX_CONTENT_LENGTH=2*1024*1024)
DB=os.getenv("IMI_DB","data.sqlite3")
BASE=os.getenv("IMI_URL","http://localhost:8000").rstrip("/")
PASSWORD=os.getenv("IMI_PASSWORD","")
def now(): return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
def db():
    c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c
with db() as c:
    c.execute("""CREATE TABLE IF NOT EXISTS posts(id INTEGER PRIMARY KEY,title TEXT NOT NULL,slug TEXT UNIQUE NOT NULL,deck TEXT,body TEXT,kind TEXT,topic TEXT,status TEXT,published TEXT,updated TEXT,featured INTEGER DEFAULT 0,picks TEXT DEFAULT '[]',seo TEXT,description TEXT)""")
def public():
    with db() as c: return [dict(x) for x in c.execute("SELECT * FROM posts WHERE status IN ('published','scheduled') AND published<=? ORDER BY published DESC,id DESC",(now(),))]
def post(id):
    with db() as c: p=c.execute("SELECT * FROM posts WHERE id=?",(id,)).fetchone()
    if not p: abort(404)
    return dict(p)
def csrf():
    if "csrf" not in session: session["csrf"]=secrets.token_urlsafe(32)
    return session["csrf"]
app.jinja_env.globals.update(csrf=csrf,base=BASE,picks=lambda p:json.loads(p.get("picks") or "[]"))
def guard():
    if not session.get("editor"): abort(403)
def check():
    if not hmac.compare_digest(request.form.get("csrf",""),csrf()): abort(403)
@app.after_request
def headers(r):
    r.headers["X-Content-Type-Options"]="nosniff"
    r.headers["Referrer-Policy"]="strict-origin-when-cross-origin"
    if request.path.startswith("/admin"): r.headers["Cache-Control"]="no-store";r.headers["X-Robots-Tag"]="noindex,nofollow"
    return r
@app.get("/")
def home():
    ps=public(); lead=next((p for p in ps if p["featured"]),next((p for p in ps if p["kind"]!="Daily Brief"),None)); brief=next((p for p in ps if p["kind"]=="Daily Brief"),None)
    return render_template("site.html",mode="home",posts=ps,lead=lead,brief=brief,title="The business behind influence",date=datetime.date.today().strftime("%A, %d %B %Y"))
@app.get("/article/<slug>")
def article(slug):
    p=next((p for p in public() if p["slug"]==slug),None)
    if not p: abort(404)
    return render_template("site.html",mode="article",p=p,title=p["seo"] or p["title"],description=p["description"] or p["deck"],posts=[x for x in public() if x["id"]!=p["id"]][:3])
@app.get("/category/<kind>")
def category(kind):
    names={"daily-brief":"Daily Brief","opinion":"Opinion","analysis":"Analysis"}
    if kind not in names: abort(404)
    return render_template("site.html",mode="list",title=names[kind],posts=[p for p in public() if p["kind"]==names[kind]])
@app.get("/search")
def search():
    q=request.args.get("q","").lower()
    return render_template("site.html",mode="list",title="Search results",posts=[p for p in public() if q in (p["title"]+" "+p["body"]+" "+p["topic"]).lower()])
@app.get("/about")
def about(): return render_template("site.html",mode="about",title="About")
@app.route("/admin/login",methods=["GET","POST"])
def login():
    if request.method=="POST":
        check()
        if PASSWORD and hmac.compare_digest(request.form.get("password","").encode(),PASSWORD.encode()):
            session.clear();session["editor"]=True;return redirect("/admin")
        abort(403)
    return render_template("admin.html",mode="login")
@app.post("/admin/logout")
def logout(): check();session.clear();return redirect("/")
@app.get("/admin")
def admin():
    if not session.get("editor"): return redirect("/admin/login")
    with db() as c: ps=c.execute("SELECT * FROM posts ORDER BY updated DESC").fetchall()
    return render_template("admin.html",mode="list",posts=ps)
@app.get("/admin/edit")
def edit():
    guard(); id=request.args.get("id",type=int)
    p=post(id) if id else {"kind":request.args.get("kind","Opinion"),"picks":"[]"}
    return render_template("admin.html",mode="edit",p=p)
@app.get("/admin/preview/<int:id>")
def preview():
    guard();p=post(id);return render_template("site.html",mode="article",p=p,title=p["title"],posts=[],preview=True)
@app.post("/admin/save")
def save():
    guard();check();f=request.form; title=f.get("title","").strip();kind=f.get("kind");status=f.get("status")
    if not title or kind not in ("Opinion","Analysis","Daily Brief") or status not in ("draft","published","scheduled"): abort(400)
    id=f.get("id",type=int); old=post(id) if id else None
    slug=old["slug"] if old else re.sub(r"[^a-z0-9]+","-",title.lower()).strip("-")
    if not slug: slug=secrets.token_hex(5)
    date=f.get("published") or (old["published"] if old and old["status"]!="draft" else now())
    try:
        dt=datetime.datetime.fromisoformat(date)
        if dt.tzinfo is None: dt=dt.replace(tzinfo=datetime.timezone.utc)
        date=dt.astimezone(datetime.timezone.utc).isoformat(timespec="seconds")
    except ValueError: abort(400)
    if status=="scheduled" and date<=now(): abort(400,"Scheduled time must be in the future (UTC).")
    items=[]
    for t,u,c in zip(f.getlist("pick_title"),f.getlist("pick_url"),f.getlist("pick_comment")):
        if not (t or u or c): continue
        if not re.match(r"^https?://[^\s]+$",u): abort(400,"Reading links must use http or https.")
        items.append({"title":t,"url":u,"comment":c})
    if status!="draft" and not (items if kind=="Daily Brief" else f.get("body","").strip()): abort(400,"Add article content before publishing.")
    vals=(title,slug,f.get("deck",""),f.get("body",""),kind,f.get("topic","Industry"),status,date,now(),int("featured" in f),json.dumps(items),f.get("seo",""),f.get("description",""))
    try:
        with db() as c:
            if id: c.execute("UPDATE posts SET title=?,slug=?,deck=?,body=?,kind=?,topic=?,status=?,published=?,updated=?,featured=?,picks=?,seo=?,description=? WHERE id=?",vals+(id,))
            else: id=c.execute("INSERT INTO posts(title,slug,deck,body,kind,topic,status,published,updated,featured,picks,seo,description) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",vals).lastrowid
    except sqlite3.IntegrityError: abort(409,"Article slug already exists.")
    return redirect(url_for("edit",id=id))
@app.get("/rss.xml")
def rss():
    items="".join("<item><title>"+xml(p["title"])+"</title><link>"+xml(BASE+"/article/"+p["slug"])+"</link><guid>"+xml(BASE+"/article/"+p["slug"])+"</guid><description>"+xml(p["deck"])+"</description></item>" for p in public())
    return Response('<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>IMI</title><link>'+xml(BASE)+'</link><description>Influencer marketing commentary</description>'+items+'</channel></rss>',mimetype="application/rss+xml")
@app.get("/sitemap.xml")
def sitemap():
    return Response('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'+"".join("<url><loc>"+xml(BASE+x)+"</loc></url>" for x in ["/","/about"]+["/article/"+p["slug"] for p in public()])+"</urlset>",mimetype="application/xml")
@app.get("/robots.txt")
def robots(): return Response("User-agent: *\nDisallow: /admin\nSitemap: "+BASE+"/sitemap.xml\n",mimetype="text/plain")
if __name__=="__main__": app.run(host="127.0.0.1",port=8000)
