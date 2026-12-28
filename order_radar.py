import os, re, sqlite3, urllib.request, urllib.parse, xml.etree.ElementTree as ET, html
from datetime import datetime, timezone

KEYWORDS = {'python':5,'fastapi':7,'django':4,'postgres':5,'postgresql':5,'api':3,'backend':5,'rag':8,'llm':7,'embeddings':7,'нейросет':6,'чат-бот':5,'telegram':4,'бот':3,'автоматизац':4}
NEGATIVE = {'обзвон':-8,'холодн':-7,'лидоген':-7,'продаж':-5,'cloudflare':-8,'арбитраж':-10}

def clean(x): return re.sub(r'\s+',' ',html.unescape(x or '')).strip()
def fetch(url):
    req=urllib.request.Request(url,headers={'User-Agent':'OrderRadar/1.0'})
    with urllib.request.urlopen(req,timeout=20) as r: return r.read()
def parse(source,payload):
    root=ET.fromstring(payload); items=root.findall('.//item') or root.findall('.//{http://www.w3.org/2005/Atom}entry'); out=[]
    for item in items:
        def find(*names):
            for n in names:
                node=item.find(n) or item.find('{http://www.w3.org/2005/Atom}'+n)
                if node is not None and (node.text or node.attrib.get('href')): return node.text or node.attrib.get('href','')
            return ''
        title,link=clean(find('title')),clean(find('link')); summary=clean(find('description','summary','content'))
        if title and link: out.append((title,link,summary))
    return out
def notify(text):
    token,chat=os.getenv('RADAR_BOT_TOKEN'),os.getenv('RADAR_CHAT_ID')
    if not token or not chat: return False
    data=urllib.parse.urlencode({'chat_id':chat,'text':text,'disable_web_page_preview':'true'}).encode()
    req=urllib.request.Request('https://api.telegram.org/bot'+token+'/sendMessage',data=data,method='POST')
    with urllib.request.urlopen(req,timeout=20) as r: return r.status==200
def main():
    feeds=[x.strip() for x in os.getenv('RADAR_FEEDS','').split(',') if x.strip()]
    if not feeds: print('Задайте RADAR_FEEDS'); return 2
    db=sqlite3.connect(os.getenv('RADAR_DB','state/order_radar.sqlite3')); db.execute('create table if not exists seen(url text primary key, first_seen text not null)'); fresh=[]
    for feed in feeds:
        try: rows=parse(feed,fetch(feed))
        except Exception as e: print('[WARN]',feed,e); continue
        for title,url,summary in rows:
            if db.execute('select 1 from seen where url=?',(url,)).fetchone(): continue
            db.execute('insert or ignore into seen values (?,?)',(url,datetime.now(timezone.utc).isoformat())); text=(title+' '+summary).lower(); score=max(0,sum(v for k,v in KEYWORDS.items() if k in text)+sum(v for k,v in NEGATIVE.items() if k in text)); fresh.append((score,title,url))
    db.commit(); ranked=sorted(fresh,reverse=True)[:5]
    if not ranked: print('Новых заказов нет.'); return 0
    msg='Новые заказы (автоотклики выключены):\n'+'\n'.join(f'{i}. [{s}] {t}\n{u}' for i,(s,t,u) in enumerate(ranked,1)); print(msg); print('Уведомление отправлено.' if notify(msg) else 'Telegram не настроен.'); return 0
if __name__=='__main__': raise SystemExit(main())
