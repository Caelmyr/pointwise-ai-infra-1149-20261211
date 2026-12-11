"""Run calibration, shipment, and physical press tasks locally."""
from argparse import ArgumentParser
from pathlib import Path
import sys
from filterfolio.http import serve
from filterfolio.meters import MeterDesk
from filterfolio.overlap import Analysis
from filterfolio.permit import Permits
from filterfolio.press import Station
from filterfolio.rack import Rack
from filterfolio.shop import Shop
from filterfolio.specimen import Booking
from filterfolio.storage import dump,open_json


ROUTES = {
    'register':(Booking,'register','@design'),'plan':(Booking,'plan','exhibit'),
    'masks':(Booking,'masks','exhibit'),'meaning':(Booking,'meaning','exhibit #mask'),
    'from-filters':(Booking,'from_filters','exhibit @labels'),'jobs':(Booking,'jobs','exhibit'),
    'roster':(Booking,'roster',''),'compare-plans':(Booking,'compare','first second'),
    'job-cost':(Booking,'agenda_cost','exhibit job'),'cover':(Booking,'cover','exhibit #mask'),
    'job-positions':(Booking,'job_positions','exhibit'),
    'ingest':(MeterDesk,'post','exhibit @page'),'readings':(MeterDesk,'report','exhibit'),
    'arrivals':(MeterDesk,'arrivals','exhibit'),'lineage':(MeterDesk,'history','exhibit strip #mask'),
    'omit-page':(MeterDesk,'exclude','exhibit page'),'missing':(MeterDesk,'missing','exhibit'),
    'coverage':(MeterDesk,'coverage','exhibit'),'duplicated':(MeterDesk,'duplicate_rows','exhibit'),
    'analysis':(Analysis,'report','exhibit'),'strip':(Analysis,'strip','exhibit strip'),
    'population':(Analysis,'ranks','exhibit'),'needs-check':(Analysis,'reasons','exhibit'),
    'stock':(Analysis,'scope','exhibit #mask'),'compare-stock':(Analysis,'compare','first second'),
    'conservation':(Analysis,'conservation','exhibit'),'fit-check':(Analysis,'fit_check','exhibit strip'),
    'raw-counter':(Analysis,'raw_masks','exhibit #mask'),'extra-contributors':(Analysis,'sensitivities','exhibit #mask'),
    'issue':(Permits,'issue','exhibit #charge'),'install':(Permits,'install','@permit'),
    'permit':(Permits,'card','exhibit'),'export':(Permits,'send','exhibit path'),
    'compare-permit':(Permits,'compare','exhibit path'),'current-proof':(Permits,'stale','exhibit'),
    'issued':(Permits,'issued',''),'candidate':(Permits,'preview','exhibit #charge'),
    'unissued':(Permits,'pending',''),'job-stock':(Permits,'units_for_jobs','exhibit'),
    'mount':(Rack,'mount','exhibit'),'rack':(Rack,'state','exhibit'),
    'scan':(Rack,'scan','exhibit panel #source'),'panels':(Rack,'panels','exhibit'),
    'panel':(Rack,'panel','exhibit panel'),'available-panels':(Rack,'available','exhibit'),
    'reachable':(Rack,'reach','exhibit #mask'),'shade':(Rack,'shade','exhibit'),
    'receipt':(Station,'receipt','exhibit ref'),'receipts':(Station,'receipts','exhibit #after #size'),
    'tally':(Station,'tally','exhibit'),'receipt-delta':(Station,'delta','exhibit first second'),
    'panel-trace':(Station,'trace','exhibit panel'),
    'demo':(Shop,'demo',''),'fault-replay':(Shop,'fault',''),'shutter-demo':(Shop,'route',''),
    'proof-demo':(Shop,'proof_demo',''),'transfer-demo':(Shop,'move_card',''),'bench':(Shop,'bench','#count'),
    'charge-demo':(Shop,'charge_demo',''),'correction-demo':(Shop,'correction_demo',''),
    'shared-colors':(Booking,'shared_colors','exhibit #first #second'),'agenda':(Booking,'agenda_groups','exhibit'),
    'mask-widths':(Booking,'mask_widths','exhibit'),'relabel':(Booking,'relabel','first second #mask'),
    'neighbors':(Booking,'around','exhibit #mask'),'page-coverage':(MeterDesk,'page_coverage','exhibit page'),
    'compare-pages':(MeterDesk,'compare_pages','exhibit first second'),'versions':(MeterDesk,'conflict_levels','exhibit strip #mask'),
    'pair-gaps':(Analysis,'pair_gaps','exhibit #first #second'),'project-stock':(Analysis,'projections','exhibit #shade'),
    'blind-cells':(Analysis,'blind_cells','exhibit'),'strip-units':(Analysis,'units_by_strip','exhibit #mask'),
    'permit-draft-diff':(Permits,'candidate_diff','exhibit'),'permit-needs':(Permits,'required_exhibits',''),
    'permit-scope':(Permits,'mask_scope','exhibit #mask'),'charge-for-job':(Permits,'charges_for','exhibit ref'),
    'inspect-card':(Permits,'verify_import','path'),'capacity':(Rack,'capacity','exhibit'),
    'shade-preview':(Rack,'shade_candidates','exhibit #proposed'),'scanned-stock':(Rack,'origin_summary','exhibit'),
    'compare-glass':(Rack,'versus','exhibit first second'),'glass-charge':(Rack,'plate_charge','exhibit plate'),
    'receipt-projection':(Station,'projected_receipt','exhibit ref'),'holds':(Station,'held','exhibit'),
    'source-uses':(Station,'source_uses','exhibit #mask'),
    'strip-delta':(Booking,'strip_changes','first second'),'pending-glass':(Rack,'pending_panels','exhibit'),
    'exact-total':(Analysis,'exact_total','exhibit'),'usage-check':(Station,'usage_check','exhibit'),
    'tally-demo':(Shop,'throughput_by_source',''),
    'reconcile':(Analysis,'reconciliation','exhibit'),
    'witness-contrast':(Shop,'witness_contrast',''),
    'shift-compare':(Shop,'shift_compare',''),
    'shift-duty':(Shop,'duty_shift',''),
    'shift-run':(Shop,'run_shift','strategy'),
    'exact-guard':(Shop,'exact_guard_demo',''),
    'continuation':(Shop,'continuation_demo',''),
    'scenario-check':(Shop,'scenario_check',''),
}


def main(argv=None):
    parser = ArgumentParser(description='FilterFolio scene color press')
    parser.add_argument('--room',type=Path,default=Path('work'))
    sub = parser.add_subparsers(dest='cmd',required=True)
    for key,(_,_,params) in ROUTES.items():
        options = sub.add_parser(key)
        for p in params.split():
            options.add_argument(p.lstrip('@#'),type=int if p.startswith('#') else str)
    for key in ('print','shutter'):
        sub.add_parser(key).add_argument('path')
    http = sub.add_parser('serve')
    http.add_argument('--listen',default='127.0.0.1')
    http.add_argument('--port',type=int,default=23400)
    args = parser.parse_args(argv)
    try:
        if args.cmd=='serve':
            return serve(args.room,args.listen,args.port)
        if args.cmd in ('print','shutter'):
            output = Station(args.room).act(args.cmd,open_json(args.path))
        else:
            module,method,params = ROUTES[args.cmd]
            bound = []
            for p in params.split():
                value = getattr(args,p.lstrip('@#'))
                bound.append(open_json(value) if p.startswith('@') else value)
            output = getattr(module(args.room),method)(*bound)
        print(dump(output))
        return 0
    except (ValueError,OSError) as failure:
        print(dump({'error':str(failure)}),file=sys.stderr)
        return 2


if __name__=='__main__':
    raise SystemExit(main())
