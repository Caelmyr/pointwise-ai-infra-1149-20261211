"""Immutable masks, specimen strips, and registered demonstration requests."""
import json
from filterfolio.storage import Hold,array,count,shape,token


def mask(n,colors):
    return count(n,0,(1<<colors)-1)


def request(raw,colors):
    shape(raw,'id','panel','wanted')
    return {'id':token(raw['id']),'panel':token(raw['panel']),'wanted':mask(raw['wanted'],colors)}


def design(raw):
    shape(raw,'id','filters','strips','jobs')
    labels = [token(text) for text in array(raw['filters'],7)]
    if not labels or len(labels)!=len(set(labels)):
        raise Hold('filters must be distinct and in physical bit order')
    strips = sorted(token(val) for val in array(raw['strips'],128))
    if not strips or len(strips)!=len(set(strips)):
        raise Hold('strips must have unique registered names')
    jobs = sorted((request(item,len(labels)) for item in array(raw['jobs'],100)),key=lambda row:row['id'])
    if len({item['id'] for item in jobs})!=len(jobs):
        raise Hold('job reference repeats in exhibition design')
    return {'id':token(raw['id']),'filters':labels,'strips':strips,'jobs':jobs}


def decode(labels,mask_value):
    return [label for i,label in enumerate(labels) if mask_value&(1<<i)]


def encode(labels,names):
    selected = {token(n) for n in array(names,len(labels))}
    if not selected<=set(labels):
        raise Hold('unknown filter in requested color')
    return sum(1<<i for i,label in enumerate(labels) if label in selected)


def patterns(labels):
    return [{'mask':bits,'filters':decode(labels,bits)} for bits in range(1<<len(labels))]


def related(labels,number):
    given = mask(number,len(labels))
    return {'mask':given,'selected':decode(labels,given),
            'compatible':[{**p,'extra':decode(labels,p['mask']^given)} for p in patterns(labels)
                          if p['mask']&given==given]}


def get_plan(db,exhibit):
    row = db.execute('SELECT plan FROM exhibitions WHERE id=?',(token(exhibit),)).fetchone()
    if row is None:
        raise Hold('unknown exhibit')
    return json.loads(row[0])
