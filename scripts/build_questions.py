import json, time, re, html, concurrent.futures, subprocess
import requests
from bs4 import BeautifulSoup
from deep_translator import GoogleTranslator
from pathlib import Path
S=requests.Session()
S.headers['User-Agent']='Darenoe educational art quiz (https://github.com/kazuma-hara/darenoe)'
def get(url, **params):
 for i in range(3):
  try:
   r=S.get(url,params=params,timeout=8);r.raise_for_status();return r.json()
  except Exception:
   time.sleep(2**i)
 return {}
def clean(s): return BeautifulSoup(s or '', 'html.parser').get_text(' ',strip=True)
def translate(s):
 for i in range(3):
  try:
   t=GoogleTranslator(source='en',target='ja').translate(s[:3500])
   if t and re.search('[ぁ-んァ-ン]',t): return t
  except Exception: time.sleep(2**i)
 return None
def wiki(title,artist):
 d=get('https://en.wikipedia.org/w/api.php',action='query',generator='search',gsrsearch='"'+title+'" "'+artist+'" painting',gsrlimit=3,prop='extracts|info',exintro=1,explaintext=1,inprop='url',format='json')
 norm=lambda s:re.sub(r'[^a-z0-9]','',s.lower())
 for p in d.get('query',{}).get('pages',{}).values():
  b=p.get('extract','')
  if len(norm(title))>=5 and norm(title) in norm(p.get('title','')) and norm(artist.split()[-1]) in norm(b) and re.search('painting|canvas',b,re.I) and len(b)>100:
   return b[:1800],p.get('fullurl'),'Wikipedia (CC BY-SA 4.0)'
 return None
def build():
 out=json.loads(Path('starter.json').read_text(encoding='utf-8'));seen={(x['title'].casefold(),x['artist'].casefold()) for x in out}
 def add(title,artist,date,img,url,desc,source,sourceurl):
  key=(title.casefold(),artist.casefold())
  if key in seen or not img or not artist or len(desc)<100:return
  ja=translate(desc)
  if not ja:return
  artistja=translate(artist)
  if not artistja:return
  seen.add(key)
  out.append(dict(title=title,artist=artist,artistJa=artistja,date_display=date,src=img,url=url,note=dict(body=ja,source=source,url=sourceurl,translated=True)))
  print(len(out),title,flush=True)
  if len(out)%5==0:
   Path('questions.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
   subprocess.run(['git','add','questions.json'],check=True)
   subprocess.run(['git','commit','-m','Publish '+str(len(out))+' questions'],check=True)
   subprocess.run(['git','pull','--rebase'],check=True)
   subprocess.run(['git','push'],check=True)
 # AIC official commentary, with broad date range.
 query={'bool':{'filter':[{'term':{'is_public_domain':True}},{'term':{'artwork_type_title':'Painting'}},{'range':{'date_start':{'gte':1400,'lte':1910}}},{'exists':{'field':'image_id'}},{'exists':{'field':'description'}}]}}
 fields='id,title,artist_title,date_display,image_id,is_public_domain,artwork_type_title,date_start,description'
 for page in range(1,101):
  d=get('https://api.artic.edu/api/v1/artworks/search',query=json.dumps(query),fields=fields,limit=100,page=page)
  rows=d.get('data',[])
  if not rows:break
  for x in rows:
   if not x.get('is_public_domain') or not x.get('image_id') or not x.get('artist_title') or x.get('artwork_type_title')!='Painting':continue
   url='https://www.artic.edu/artworks/'+str(x['id'])
   add(x['title'],x['artist_title'],x.get('date_display',''),'https://www.artic.edu/iiif/2/'+x['image_id']+'/full/843,/0/default.jpg',url,clean(x.get('description')),'Art Institute of Chicago',url)
   if len(out)>=500:break
  if len(out)>=500:break
 # Met candidates: require artwork-specific Wikipedia commentary.
 for artist in ['Rembrandt','Vermeer','Rubens','Velázquez','Goya','Turner','Constable','Botticelli','Raphael','Titian','El Greco','Caravaggio','Monet','Van Gogh','Degas','Renoir','Cézanne','Manet','Millet','Courbet','Delacroix']:
  if len(out)>=500:break
  ids=get('https://collectionapi.metmuseum.org/public/collection/v1/search',q=artist,artistOrCulture='true',hasImages='true',departmentId=11).get('objectIDs') or []
  for id in ids[:12]:
   d=get('https://collectionapi.metmuseum.org/public/collection/v1/objects/'+str(id))
   if not d.get('isPublicDomain') or d.get('classification')!='Paintings' or not 1400<=d.get('objectBeginDate',0)<=1910:continue
   title=d.get('title','');name=d.get('artistDisplayName','')
   if not name or not d.get('primaryImageSmall'):continue
   w=wiki(title,name)
   if w:add(title,name,d.get('objectDate',''),d['primaryImageSmall'],d.get('objectURL',''),w[0],w[2],w[1])
   if len(out)>=500:break
 if len(out)!=500 or len({x['artist'] for x in out})<4:raise RuntimeError('Bank validation failed: '+str(len(out)))
 Path('questions.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
build()
