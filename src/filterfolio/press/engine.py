"""Translate an ordered plate and shutter into a physical output."""
from filterfolio.permit import colors
from filterfolio.rack import item
from filterfolio.specimen import mask
from filterfolio.storage import Hold,shape,token


def command(action,raw,card):
    if action=='print':
        shape(raw,'exhibit','ref','panel','wanted')
        return {**raw,'exhibit':token(raw['exhibit']),'ref':token(raw['ref']),
                'panel':token(raw['panel']),'wanted':mask(raw['wanted'],len(colors(card)))}
    if action=='shutter':
        shape(raw,'exhibit','ref','passes')
        return {**raw,'exhibit':token(raw['exhibit']),'ref':token(raw['ref']),
                'passes':mask(raw['passes'],len(colors(card)))}
    raise Hold('unknown machine action')


def prepare(db,name,card,rack,event):
    glass = item(db,name,event['panel'])
    if glass['used']:
        return {'state':'already-used','previous':glass['used']},rack
    wanted = event['wanted']
    source = glass['source']
    output = source
    evidence = {'panel':glass['panel'],'source':source,'output':output,'wanted':wanted}
    if output&wanted!=wanted:
        return {'state':'wrong-color',**evidence},rack
    bucket = wanted
    proposed = rack['spent'][bucket]+1
    if proposed>card['source_stock'][bucket]:
        return {'state':'source-exhausted',**evidence},rack
    cost = output.bit_count()
    if cost>rack['charge']:
        return {'state':'charge-short',**evidence},rack
    spent = list(rack['spent'])
    spent[bucket] = proposed
    updated = {**rack,'spent':spent,'charge':rack['charge']-cost}
    return {'state':'printed',**evidence,'charged':cost,'debited':bucket},updated


def flip(rack,event):
    open_bits = event['passes']
    if not any(rack['spent']):
        raise Hold('install the alternate shutter after the first completed plate')
    if rack['step'] or open_bits&~rack['shutter'] or open_bits==rack['shutter']:
        raise Hold('one alternate shutter can only narrow the existing light path')
    after = {**rack,'step':rack['step']+1,'shutter':open_bits}
    return {'state':'shutter-set','previous':rack['shutter'],'current':open_bits},after
