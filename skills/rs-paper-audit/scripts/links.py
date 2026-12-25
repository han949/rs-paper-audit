"""Batch-level evidence links. Never infer misconduct or add to single-paper scores."""
import collections
import hashlib
import itertools
import json
import math
from pathlib import Path
import re
from decimal import Decimal
if __package__:
    from .fulltext import normalize
else:
    from fulltext import normalize


def shingles(text):
    tokens=re.findall(r'[a-z]+|[\u4e00-\u9fff]|\d+(?:\.\d+)?',text.casefold())
    if len(tokens)<35:
        return set()
    return {hashlib.blake2b(' '.join(tokens[i:i+7]).encode(),digest_size=8).digest()
            for i in range(len(tokens)-6)}


def sequences(text):
    values=re.findall(r'(?<![A-Za-z\d.+-])[-+]?\d+(?:\.\d+)?(?!\d)',text)
    for i in range(len(values)-4):
        group=values[i:i+5]
        if sum('.' in s for s in group)<3 or len(set(group))<4:
            continue
        if any(len(s)>16 for s in group):
            continue
        nums=list(map(Decimal,group))
        if len({b-a for a,b in zip(nums,nums[1:])})==1:
            continue
        yield tuple(format(x.normalize(),'f') for x in nums)


def coefficients(text):
    """Consecutive indexed parameters, including typeset groups of decimal digits."""
    text=normalize(text)
    text=re.sub(r'(\d+\.\d{3})\s+(\d{1,3})(?=\s*[,;。]|$)',r'\1\2',text)
    group=[]
    for name,i,value in re.findall(r'(?<![A-Za-z])([A-Za-z])\s*(\d+)\s*=\s*([-+]?\d+\.\d+)',text):
        if group and (name!=group[-1][0] or int(i)!=group[-1][1]+1):
            if len(group)>=4:
                yield tuple(group)
            group=[]
        group.append((name,int(i),value))
    if len(group)>=4:
        yield tuple(group)


def signature(samples):
    if len(samples)!=17*16:
        return None
    avg=sum(samples)/len(samples)
    sd=math.sqrt(sum((v-avg)**2 for v in samples)/len(samples))
    if sd<12:
        return None
    bits=0
    for j in range(16):
        for i in range(16):
            x=17*j+i
            bits=2*bits+int(samples[x]>samples[x+1])
    if not 24<=bits.bit_count()<=232:
        return None
    return bits,[(v-avg)/sd for v in samples]


def thumbnail(page,box):
    import pymupdf
    z=min(2,320/max(box.width,box.height))
    pix=page.get_pixmap(matrix=pymupdf.Matrix(z,z),clip=box,
                        colorspace=pymupdf.csGRAY,alpha=False,annots=False)
    if not pix.width or not pix.height:
        return None
    return signature(pymupdf.Pixmap(pix,17,16).samples)


class Links:
    def __init__(self):
        self.texts=[]
        self.index=collections.defaultdict(list)
        self.numbers=collections.defaultdict(set)
        self.images=[]
        self.evidence=[]
        self.matrix=collections.defaultdict(set)
        self.vectors=collections.defaultdict(set)
        self.documents=set()

    def add_text(self,key,page,block,raw):
        text=normalize(raw).replace('\u200b','')
        if len(text)<15 or re.search(r'publisher.s note|creative commons|licensee mdpi|all rights reserved|doi\.org/|copyright|版权所有|\[(?:J|M|D|C|R|EB/OL)\]|supplementary information the online version',text,re.I):
            return
        source=(key,page,block)
        if not re.search(r'[A-Za-z]\s*\d+\s*=|\d\.\d{3}\s+\d\b',text):
            for seq in sequences(text):
                self.numbers[seq].add(source)
        words=shingles(text)
        if len(words)<25:
            return
        candidate=collections.Counter()
        for token in words:
            if len(self.index[token])<12:
                candidate.update(self.index[token])
        for idx,common in candidate.items():
            location,n=self.texts[idx]
            if location[0]==key or common<24:
                continue
            score=common/(len(words)+n-common)
            if score>=0.56:
                self.evidence.append(dict(type='text',a=location,b=source,jaccard=round(score,4),shared=common))
        for token in words:
            if len(self.index[token])<12:
                self.index[token].append(len(self.texts))
        self.texts.append((source,len(words)))

    def add_image(self,source,aspect,sig):
        if not sig:
            return
        bits,values=sig
        for other,ratio,code,vector in self.images:
            if other[0]==source[0] or abs(math.log(aspect/ratio))>0.10:
                continue
            diff=(code^bits).bit_count()
            if diff>22:
                continue
            corr=sum(a*b for a,b in zip(values,vector))/len(values)
            if corr>=0.96:
                self.evidence.append(dict(type='image',a=other,b=source,hamming=diff,
                                          correlation=round(corr,4)))
        self.images.append((source,aspect,bits,values))

    def add_page(self,key,page):
        self.documents.add(key)
        for vector in coefficients(page.get_text()):
            self.vectors[vector].add((key,page.number+1))
        for block in page.get_text('blocks'):
            if block[6]==0:
                self.add_text(key,page.number+1,block[5],block[4])
        for item in page.get_image_info():
            import pymupdf
            box=pymupdf.Rect(item['bbox']) & page.rect
            if min(box.width,box.height)<64 or box.get_area()<page.rect.get_area()*.04:
                continue
            pos=(key,page.number+1,tuple(round(v,1) for v in box))
            self.add_image(pos,box.width/box.height,thumbnail(page,box))

    def add_case(self,key,case):
        for matrix in case.get('matrices',[]):
            if matrix.get('basis')!='counts' or not matrix.get('verified'):
                continue
            cells=matrix['cells']
            if len(set(itertools.chain.from_iterable(cells)))<3:
                continue
            canon=min(tuple(map(tuple,cells)),tuple(zip(*cells)))
            self.matrix[canon].add((key,matrix['location']))

    def result(self):
        pairs=collections.defaultdict(list)
        for lead in self.evidence:
            pairs[tuple(sorted([lead['a'][0],lead['b'][0]]))].append(lead)
        for kind,pool in [('numbers',self.numbers),('matrix',self.matrix),('parameters',self.vectors)]:
            for values,locs in pool.items():
                docs={d[0] for d in locs}
                if len(docs)<2 or (kind=='numbers' and len(docs)>5):
                    continue
                for a,b in itertools.combinations(sorted(docs),2):
                    pairs[a,b].append(dict(type=kind,values=values,
                                          locations=[l for l in sorted(locs) if l[0] in (a,b)]))
        links=[dict(documents=k,signals=sorted({row['type'] for row in v}),evidence=v) for k,v in pairs.items()]
        links.sort(key=lambda r:(-len(r['signals']),r['documents']))
        return dict(documents=len(self.documents),compared_pairs=math.comb(len(self.documents),2),
                    images=len(self.images),text_blocks=len(self.texts),links=links)

    def write(self,out):
        data=self.result()
        Path(out,'links.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
        lines=['# 跨论文复核清单','相似度仅用于定位，请先核对版本、引用、底图、研究区和共同数据。']
        for item in data['links']:
            lines.append('## '+' ↔ '.join(item['documents']))
            for e in item['evidence']:
                lines.append('- '+json.dumps(e,ensure_ascii=False))
        Path(out,'links.md').write_text('\n\n'.join(lines),encoding='utf8')
