"""Portable quota cards signed over mask order, evidence, and charge."""
import json
import re
from filterfolio.specimen import get_plan,normalize_design
from filterfolio.storage import Hold,array,count,fingerprint,shape,token


def seal(config,units,evidence,charge):
    normalized = normalize_design(config)
    width = 1<<len(normalized['filters'])
    amounts = [count(q,0,10**21) for q in array(units,width)]
    if len(amounts)!=width:
        raise Hold('card requires one source stock number per color profile')
    if not isinstance(evidence,str) or re.fullmatch('[0-9a-f]{64}',evidence) is None:
        raise Hold('invalid calibration fingerprint')
    body = {'format':'filterfolio-1','exhibit':normalized,'source_stock':amounts,
            'evidence':evidence,'charge':count(charge,0,1000000)}
    return {**body,'permit':fingerprint(body)}


def verify(card):
    shape(card,'format','exhibit','source_stock','evidence','charge','permit')
    canonical = seal(card['exhibit'],card['source_stock'],card['evidence'],card['charge'])
    if canonical!=card:
        raise Hold('signed fields do not agree with card fingerprint')
    return canonical


def read_card(db,name):
    get_plan(db,name)
    record = db.execute('SELECT card FROM permits WHERE exhibit=?',(token(name),)).fetchone()
    if not record:
        raise Hold('no quota card installed for this exhibit')
    return json.loads(record[0])


def brief(card):
    return {'exhibit':card['exhibit']['id'],'permit':card['permit'],'evidence':card['evidence'],
            'source_stock':card['source_stock'],'charge':card['charge']}


def colors(card):
    return card['exhibit']['filters']
