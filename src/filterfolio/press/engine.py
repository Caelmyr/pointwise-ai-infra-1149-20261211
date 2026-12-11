"""Translate an ordered plate and shutter into a physical output.

The glass carries its independently scanned *source* color forever (a later
shutter change never rewrites that scan).  The color that actually lands on
the plate is ``source & shutter``.  A print is signed out only when that
landed mask is exactly the requested mask -- a superset such as an AB plate
under an open path is NOT a pure-A delivery.

Two ledgers move on a real impression:

* the source-color quota of the permit is keyed by the scanned source mask and
  the physical source plate is consumed once (``panels.used``);
* the station's transmission quota (``charge``) is debited one slot per
  actually transmitted color position, i.e. ``output.bit_count()``.

Business holds (wrong color, exhausted quota, insufficient station slots)
return a state and move nothing; the caller still records the receipt so the
request number stays idempotent and auditable.
"""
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
    shutter = rack['shutter']
    output = source & shutter
    evidence = {'panel':glass['panel'],'source':source,'shutter':shutter,
                'output':output,'wanted':wanted}
    if output != wanted:
        return {'state':'wrong-color',**evidence},rack
    # The permit's source_stock is indexed by exact scanned source combination.
    bucket = source
    proposed = rack['spent'][bucket]+1
    if proposed>card['source_stock'][bucket]:
        return {'state':'source-exhausted','bucket':bucket,
                'source_quota':card['source_stock'][bucket],
                'spent':rack['spent'][bucket],**evidence},rack
    cost = output.bit_count()
    if cost>rack['charge']:
        return {'state':'charge-short','bucket':bucket,'charged':cost,
                'charge_left':rack['charge'],**evidence},rack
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
