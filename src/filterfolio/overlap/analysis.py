"""Examine the production quantities inherited from registered mask counters."""
from filterfolio.meters import MeterDesk
from filterfolio.specimen import decode,mask
from filterfolio.storage import Hold,token
from .census import by_rank,include_count,less_specific,resolve


class Analysis:
    def __init__(self,room):
        self.desk = MeterDesk(room)

    def report(self,exhibit):
        return resolve(*self.desk.current(exhibit))

    def strip(self,exhibit,strip):
        review = self.report(exhibit)
        key = token(strip)
        for row in review['strips']:
            if row['strip']==key:
                return {'evidence':review['evidence'],**row}
        raise Hold('unknown strip review')

    def ranks(self,exhibit):
        data = self.report(exhibit)
        return {'exhibit':exhibit,'evidence':data['evidence'],'composition':by_rank([x['units'] for x in data['stock']])}

    def reasons(self,exhibit):
        report = self.report(exhibit)
        return {'exhibit':exhibit,'evidence':report['evidence'],'blocked':[{
            'strip':r['strip'],'reason':r['status']} for r in report['strips'] if r['status']!='ready']}

    def scope(self,exhibit,index):
        config,data = self.desk.current(exhibit)
        number = mask(index,len(config['filters']))
        report = resolve(config,data)
        return {'exhibit':exhibit,'mask':number,'filters':decode(config['filters'],number),
                'evidence':data['evidence'],'available_strips':report['available'],
                'exclusive_units':report['stock'][number]['units'],
                'compatible_sources':less_specific(report['stock'],number)}

    def compare(self,left,right):
        a,b = (self.report(name) for name in (left,right))
        cfg_a,_ = self.desk.current(left)
        cfg_b,_ = self.desk.current(right)
        if cfg_a['filters']!=cfg_b['filters']:
            raise Hold('filter order cannot be compared across exhibits')
        return {'exhibits':[left,right],'evidences':[a['evidence'],b['evidence']],
                'unit_delta':[{'mask':x['mask'],'units':y['units']-x['units']} for x,y in zip(a['stock'],b['stock'])]}

    def conservation(self,exhibit):
        data = self.report(exhibit)
        known = [piece for piece in data['strips'] if piece['status']=='ready']
        return {'exhibit':exhibit,'samples':sum(piece['samples'] for piece in known),
                'computed_units':sum(row['units'] for row in data['stock']),
                'missing_strips':len(data['strips'])-len(known),'evidence':data['evidence']}

    def fit_check(self,exhibit,strip):
        data = self.strip(exhibit,strip)
        if data['status']!='ready':
            return {'strip':strip,'checked':False,'status':data['status'],
                    'contradictions':data.get('contradictions',[])}
        gap = [{'mask':i,'delta':data['rebuilt'][i]-value}
               for i,value in enumerate(data['observed'])]
        return {'strip':strip,'checked':True,'observed':data['observed'],
                'reconstructed':data['stock'],'rebuilt':data['rebuilt'],
                'differences':gap,'all_equal':data['closed'] and all(row['delta']==0 for row in gap)}

    def reconciliation(self,exhibit):
        report = self.report(exhibit)
        return {'exhibit':exhibit,'evidence':report['evidence'],
                'order':'mask index 0 (empty), then registered filters in bit order',
                'strips':[{'strip':sheet['strip'],'status':sheet['status'],
                           'raw_counters':sheet.get('observed'),
                           'exact_groups':sheet.get('stock'),
                           'rebuilt_counters':sheet.get('rebuilt'),
                           'closed':sheet.get('closed'),
                           'contradictions':sheet.get('contradictions',[])}
                          for sheet in report['strips']],
                'stock':report['stock']}

    def raw_masks(self,exhibit,index):
        setup,data = self.desk.current(exhibit)
        number = mask(index,len(setup['filters']))
        sheets = [{'strip':s['strip'],'reading':next((r for r in s['readings'] if r['mask']==number),None)}
                  for s in data['strips']]
        return {'exhibit':exhibit,'mask':number,'sheets':sheets,
                'total_observed':sum(row['reading']['total'] for row in sheets if row['reading'] is not None)}

    def sensitivities(self,exhibit,index):
        view = self.scope(exhibit,index)
        values = set(view['filters'])
        return {'exhibit':exhibit,'exclusive':view['exclusive_units'],'filters':sorted(values),
                'extra_contributors':sum(s['units'] for s in view['compatible_sources'] if s['mask']!=index)}

    def pair_gaps(self,exhibit,first,second):
        config,current = self.desk.current(exhibit)
        a,b = (mask(n,len(config['filters'])) for n in (first,second))
        detail = []
        for sheet in current['strips']:
            available = {r['mask']:r['total'] for r in sheet['readings']}
            shared = available.get(a|b)
            left,right = available.get(a),available.get(b)
            mismatch = None if shared is None or left is None or right is None else shared>min(left,right)
            detail.append({'strip':sheet['strip'],'counts':[left,right,shared],'inconsistent':mismatch})
        return {'exhibit':exhibit,'masks':[a,b,a|b],'strips':detail,'evidence':current['evidence']}

    def projections(self,exhibit,passed):
        config,current = self.desk.current(exhibit)
        screen = mask(passed,len(config['filters']))
        data = resolve(config,current)
        grouped = {}
        for row in data['stock']:
            if row['units']:
                projected = row['mask']&screen
                grouped.setdefault(projected,[]).append({'source':row['mask'],'units':row['units']})
        return {'exhibit':exhibit,'screen':screen,'by_output':[{'output':label,'sources':sources,
                 'total':sum(r['units'] for r in sources)} for label,sources in sorted(grouped.items())]}

    def blind_cells(self,exhibit):
        config,proof = self.desk.current(exhibit)
        relevant = [[issue['mask'] for issue in strip['issues']] for strip in proof['strips']]
        tally = {i:sum(i in affected for affected in relevant) for i in range(1<<len(config['filters']))}
        return {'exhibit':exhibit,'masks':[{'mask':i,'blocked_strips':amount} for i,amount in tally.items() if amount],
                'evidence':proof['evidence']}

    def units_by_strip(self,exhibit,number):
        config,current = self.desk.current(exhibit)
        index = mask(number,len(config['filters']))
        data = resolve(config,current)
        return {'exhibit':exhibit,'mask':index,'strips':[{'strip':x['strip'],'status':x['status'],
                 'units':x['stock'][index] if x['status']=='ready' else None} for x in data['strips']]}

    def exact_total(self,exhibit):
        summary = self.conservation(exhibit)
        report = self.report(exhibit)
        contradictions = [{'strip':sheet['strip'],
                            'contradictions':sheet['contradictions']}
                           for sheet in report['strips']
                           if sheet['status']=='inconsistent']
        return {**summary,'complete':summary['missing_strips']==0 and not contradictions,
                'balanced':summary['computed_units']==summary['samples'],
                'contradictions':contradictions}
