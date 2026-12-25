"""Public OpenAlex metadata, explicitly OA PDFs, or local submissions. No paper upload."""
import argparse
import csv
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import socket
import time
import unicodedata
from urllib.parse import quote, urljoin, urlsplit
import pymupdf
import requests

if __package__:
    from .audit import inspect
else:
    from audit import inspect

API='https://api.openalex.org/'
LIMIT=80*1024*1024

def save(path,obj):
    tmp=path.with_suffix(path.suffix+'.tmp')
    tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf8')
    tmp.replace(path)

def table(path,rows,fields):
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore')
        w.writeheader()
        for row in rows:
            w.writerow({k:("'"+s if s.lstrip().startswith(('=','+','-','@')) else s)
                        for k in fields if (s:=str(row.get(k) or ''))})

def api(path,**query):
    key=os.getenv('OPENALEX_API_KEY')
    if key:
        query['api_key']=key
    for i in range(3):
        try:
            r=requests.get(API+path,params=query,timeout=25,allow_redirects=False)
            if r.status_code==200:
                return r.json()
            if r.status_code<500 and r.status_code!=429:
                raise RuntimeError(f'OpenAlex HTTP {r.status_code}')
        except requests.RequestException:
            pass
        time.sleep(2**i)
    raise RuntimeError('OpenAlex 查询失败或限流，请检查网络及 OPENALEX_API_KEY')

def ident(value,prefix):
    x=value.rstrip('/').rsplit('/',1)[-1].upper()
    if not re.fullmatch(prefix+r'\d+',x):
        raise ValueError('OpenAlex ID 格式不符')
    return x

def norm(x):
    return re.sub(r'[\W_]','',unicodedata.normalize('NFKC',x).casefold())

def authors(work):
    return [dict(id=x['author'].get('id'),name=x['author']['display_name'],
                 orcid=x['author'].get('orcid'),
                 institutions=[i['display_name'] for i in x.get('institutions',[])])
            for x in work.get('authorships',[])]

def resolve(args,out):
    if args.author:
        return ident(args.author,'A'),[]
    if args.name:
        if not args.institution:
            raise ValueError('--name 需要 --institution')
        orgs_found=api('institutions',search=args.institution,per_page=25)['results']
        org_matches=[o for o in orgs_found if norm(o['display_name'])==norm(args.institution)]
        filters={}
        if len(org_matches)==1:
            filters['filter']='affiliations.institution.id:'+ident(org_matches[0]['id'],'I')
        items=api('authors',search=args.name,per_page=100,**filters)['results']
        candidates=[]
        for x in items:
            orgs={i['institution']['display_name'] for i in x.get('affiliations',[]) if i.get('institution')}
            orgs.update(i['display_name'] for i in x.get('last_known_institutions',[]))
            names=[x['display_name']]+(x.get('display_name_alternatives') or [])
            exact=any(norm(y)==norm(args.name) for y in names) and any(norm(o)==norm(args.institution) for o in orgs)
            candidates.append(dict(id=x['id'],name=x['display_name'],orcid=x.get('orcid'),
                                   institutions=sorted(orgs),count=x.get('works_count'),exact=exact))
        save(out/'candidates.json',candidates)
        exact=[c for c in candidates if c['exact']]
        if len(exact)!=1 or len(items)>=100:
            return None,[]
        return ident(exact[0]['id'],'A'),[]
    if not args.paper:
        return None,[]
    raw=args.paper.strip()
    doi=re.sub(r'^(?:doi:\s*|https?://(?:dx\.)?doi\.org/)','',raw,flags=re.I)
    if re.match(r'^10\.\d{4,9}/',doi):
        work=api('works/https://doi.org/'+quote(doi,safe='/'))
    elif re.fullmatch(r'(?:https://openalex.org/)?W\d+',raw,re.I):
        work=api('works/'+ident(raw,'W'))
    else:
        items=api('works',search=raw,per_page=25)['results']
        save(out/'paper_candidates.json',[{k:x.get(k) for k in ('id','title','doi','publication_year')} for x in items])
        matches=[x for x in items if norm(x.get('title') or '')==norm(raw)]
        if len(matches)!=1:
            return None,[]
        work=matches[0]
    cand=authors(work)
    save(out/'candidates.json',cand)
    if args.single:
        return None,[work]
    if args.by:
        cand=[x for x in cand if norm(x['name'])==norm(args.by) or (x['id'] and ident(x['id'],'A')==args.by.upper())]
    if len(cand)!=1 or not cand[0]['id']:
        return None,[]
    return ident(cand[0]['id'],'A'),[work]

def works(author,limit=0):
    cursor='*'
    seen=set()
    while cursor and cursor not in seen:
        seen.add(cursor)
        data=api('works',filter='author.id:'+author,cursor=cursor,per_page=min(100,limit or 100),
                 select='id,title,doi,publication_year,type,is_retracted,authorships,locations,open_access')
        for item in data['results']:
            yield item
        if limit:
            limit-=len(data['results'])
            if limit<=0:
                return
        if not data['results']:
            return
        cursor=data['meta'].get('next_cursor')
    if cursor:
        raise RuntimeError('分页游标重复，清单不完整')

def urls(work):
    links=[x['pdf_url'] for x in work.get('locations') or []
           if x.get('is_oa') is True and x.get('pdf_url')]
    doi=(work.get('doi') or '').lower().split('doi.org/')[-1]
    if (work.get('open_access') or {}).get('is_oa') and re.fullmatch(r'10\.1371/journal\.pone\.\d+',doi):
        links.insert(0,'https://journals.plos.org/plosone/article/file?id='+doi+'&type=printable')
    return list(dict.fromkeys(links))

def public(url):
    p=urlsplit(url)
    if p.scheme!='https' or not p.hostname or p.username or p.password or p.port not in (443,None):
        raise ValueError('仅允许公开 HTTPS')
    ips=socket.getaddrinfo(p.hostname,443,type=socket.SOCK_STREAM)
    if not ips or any(not ipaddress.ip_address(x[4][0]).is_global for x in ips):
        raise ValueError('地址不可公开访问')

def download(url,path):
    for _ in range(5):
        public(url)
        with requests.get(url,timeout=(10,25),allow_redirects=False,stream=True) as r:
            if r.is_redirect:
                url=urljoin(url,r.headers['Location'])
                continue
            if r.status_code!=200:
                raise ValueError('HTTP '+str(r.status_code))
            data=bytearray()
            for block in r.iter_content(65536):
                data.extend(block)
                if len(data)>LIMIT:
                    raise ValueError('文件超过80 MiB')
                if len(data)>=1024 and b'%PDF-' not in data[:1024]:
                    raise ValueError('非 PDF 响应')
            if b'%PDF-' not in data[:1024]:
                raise ValueError('非 PDF 响应')
            with pymupdf.open(stream=bytes(data),filetype='pdf') as doc:
                if doc.needs_pass or not len(doc):
                    raise ValueError('加密或空白 PDF')
            path.write_bytes(data)
            return url
    raise ValueError('重定向过多')

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('out',type=Path)
    group=ap.add_mutually_exclusive_group(required=True)
    for k in ['paper','name','author']:
        group.add_argument('--'+k)
    group.add_argument('--pdf',type=Path,nargs='+')
    for k in ['by','institution']:
        ap.add_argument('--'+k)
    ap.add_argument('--single',action='store_true')
    ap.add_argument('--metadata-only',action='store_true')
    ap.add_argument('--limit',type=int,default=0)
    args=ap.parse_args()
    if args.limit<0 or (args.single and not args.paper):
        ap.error('limit 必须非负，single 只适用于 paper')
    out=args.out
    out.mkdir(parents=True,exist_ok=True)
    if any(out.iterdir()):
        ap.error('请使用新的空输出目录，防止不同作者或批次混合')
    author,seed=resolve(args,out)
    if not (author or seed or args.pdf):
        print('未能唯一定位。请查阅候选文件，以 --author A编号 或 --paper W编号 --by A编号 指定。未下载。')
        return
    records={}
    def insert(x):
        key=(x.get('doi') or x['id']).lower()
        records.setdefault(key,x)
    for x in seed:
        insert(x)
    error=''
    if author:
        try:
            for x in works(author,args.limit):
                insert(x)
        except RuntimeError as e:
            error=str(e)
    for f in args.pdf or []:
        files=sorted(p for p in f.rglob('*') if p.suffix.lower()=='.pdf') if f.is_dir() else [f]
        for file in files:
            insert(dict(id='local-'+hashlib.sha256(str(file.resolve()).encode()).hexdigest()[:20],
                        title=file.name,local=str(file.resolve())))
    summary=dict(author=author,limit=args.limit,listing_error=error,
                 count=len(records),mode='local' if args.pdf else 'OpenAlex',finished=False)
    save(out/'summary.json',summary)
    save(out/'metadata.json',list(records.values()))
    queue=[]
    cache={}
    for x in records.values():
        row={k:x.get(k) for k in ['id','title','doi','type','publication_year','is_retracted']}
        locs=x.get('locations') or []
        row.update(link=x.get('doi') or next((l['landing_page_url'] for l in locs if l.get('landing_page_url')),x['id']),
                   status='待处理',author_id=author,oa=bool((x.get('open_access') or {}).get('is_oa')))
        queue.append(row)
        if args.metadata_only:
            row['status']='仅元数据'
            continue
        key=x['id'] if x.get('local') else ident(x['id'],'W')
        d=out/key
        d.mkdir(exist_ok=True)
        f=Path(x['local']) if x.get('local') else d/'source.pdf'
        if not x.get('local'):
            errors=[]
            for url in urls(x):
                try:
                    row['origin']=download(url,f)
                    break
                except Exception as exc:
                    errors.append(str(exc)[:120] if isinstance(exc,ValueError) else type(exc).__name__)
            if not f.exists():
                row['status']='开放链接获取失败' if errors else '开放但缺PDF直链' if row['oa'] else '未找到开放版，核对权限'
                row['error']=' / '.join(errors)
                continue
        try:
            digest=hashlib.sha256(f.read_bytes()).hexdigest()
            row.update(sha256=digest,file=str(f.resolve()))
            if digest in cache:
                row.update(status='重复文件待核',folder=cache[digest])
                continue
            with pymupdf.open(f) as doc:
                if doc.needs_pass or not len(doc):
                    raise ValueError('加密或空文件')
                text=norm(doc[0].get_text()+(' '+doc[1].get_text() if len(doc)>1 else ''))
                title=norm(x.get('title') or '')
                match=bool(title and title in text) or bool(x.get('doi') and norm(x['doi'].split('doi.org/')[-1]) in text)
            if not x.get('local') and not match:
                row['status']='全文身份待核'
                continue
            idx=inspect(f,d)
            save(d/'index.json',idx)
            cache[digest]=key
            row.update(status='已索引待核查',folder=key,topics=idx.get('topics'))
        except Exception as exc:
            row.update(status='PDF需人工处理',error=type(exc).__name__)
        save(out/'queue.json',queue)
    fields=['id','title','publication_year','doi','link','status','error','is_retracted','file','origin','folder']
    save(out/'queue.json',queue)
    table(out/'library.csv',queue,fields)
    missing=[q for q in queue if q['status'] not in ('已索引待核查','仅元数据')]
    table(out/'manual.csv',missing,fields)
    ready=[q for q in queue if q['status']=='已索引待核查']
    summary.update(finished=True,indexed=len(ready),manual=len(missing))
    save(out/'summary.json',summary)
    print(json.dumps(summary,ensure_ascii=False))
    if ready:
        from screen import screen
        screen(out,ready)

if __name__=='__main__':
    main()
