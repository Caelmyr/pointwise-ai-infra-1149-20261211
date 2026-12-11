"""Stock sheet and physical plates used by normal operation drills."""
SHOW = 'lantern'


def model(name=SHOW,names=None,filters=None):
    strips = ['witness'] if names is None else names
    labels = ['amber','blue'] if filters is None else filters
    return {'id':name,'filters':labels,'strips':list(strips),'jobs':[
        {'id':'pure-a','panel':'glass-a','wanted':1},
        {'id':'pure-b','panel':'glass-b','wanted':2},
        {'id':'mixed','panel':'glass-ab','wanted':3}]}


def reading(strip,index,total,rev=1):
    return {'strip':strip,'mask':index,'rev':rev,'total':total,'visible':True}


def leaf(name,totals,strip='witness',rev=1):
    return {'page':name,'readings':[reading(strip,i,qty,rev) for i,qty in enumerate(totals) if qty is not None]}


def print_order(ref,panel,wanted,exhibit=SHOW):
    return {'exhibit':exhibit,'ref':ref,'panel':panel,'wanted':wanted}


def shade(ref,passes,exhibit=SHOW):
    return {'exhibit':exhibit,'ref':ref,'passes':passes}


def standard_panels():
    return {'glass-a':1,'glass-a-copy':1,'glass-b':2,'glass-ab':3}
