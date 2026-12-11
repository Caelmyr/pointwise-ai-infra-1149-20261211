#!/usr/bin/env python3
"""Assert JSON reports captured by scripts/verify_scenarios.sh.

Standard library only.  The reports are produced by the FilterFolio CLI, so
this checks the same contract a duty officer would audit from receipts:
raw counters -> exact groups, strict color sign-out, dual ledger, restart
persistence, and request-id replay/anti-duplication.
"""
import json
import sys
from pathlib import Path


def main():
    rep = Path(sys.argv[1])

    def load(name):
        path = rep / (name + '.json')
        return json.loads(path.read_text(encoding='utf-8'))

    def check(condition, message):
        if not condition:
            raise SystemExit('VERIFY FAILED: ' + message)

    # The aggregate workflow command self-asserts the strategy comparison.
    check(load('route-check').get('ok') is True, 'scenario-check reported failure')
    contrast = load('route-contrast')
    check([c['exact_stock'] for c in contrast['cases']] == [[1, 1, 1, 1], [2, 0, 0, 2]],
          'contrast exact reduction mismatch')
    check([c['delivered'] for c in contrast['cases']] == [True, False],
          'only the [4,2,2,1] station may deliver pure A')
    shift = load('route-shift')['strategies']
    check(shift['composite-first']['signed_out'] == ['showcase-ab'], 'composite-first sign-out')
    check(shift['pure-first']['signed_out'] == ['frame-a', 'frame-b'], 'pure-first sign-out')

    # ---- Raw CLI continuation chain: [4,3,3,2], charge 3, process restart ----
    analysis = load('c-analysis')
    check([row['units'] for row in analysis['stock']] == [0, 1, 1, 2],
          'continuation witness must reduce to [0,1,1,2]')
    issue = load('c-issue')
    check(issue['source_stock'] == [0, 1, 1, 2] and issue['charge'] == 3,
          'continuation permit card')

    first = load('c-first')
    fo = first['outcome']
    check(fo['state'] == 'printed' and fo['output'] == 1 and fo['source'] == 1,
          'first A impression must print A from glass-a')
    check(fo['debited'] == 1 and fo['charged'] == 1, 'first A debit')
    check(first['after']['charge'] == 2 and first['after']['spent'] == [0, 1, 0, 0],
          'first A rack ledger')

    shutter = load('c-shutter')
    so = shutter['outcome']
    check(so['state'] == 'shutter-set' and so['previous'] == 3 and so['current'] == 1,
          'shutter must narrow 3 -> A-only 1')
    check(shutter['after']['step'] == 1 and shutter['after']['shutter'] == 1,
          'shutter persistence')

    second = load('c-second')
    sto = second['outcome']
    check(sto['state'] == 'printed', 'restarted AB-through-A must print: ' + sto.get('state', ''))
    check((sto['source'], sto['shutter'], sto['output'], sto['wanted']) == (3, 1, 1, 1),
          'AB origin preserved, A-only path lands exactly A')
    check((sto['debited'], sto['charged']) == (3, 1),
          'continuation must debit AB source quota and one transmitted slot')
    check(second['after']['charge'] == 1 and second['after']['spent'] == [0, 1, 0, 1],
          'continuation final dual ledger')

    check(load('c-first-replay') == first, 'a-first replay must return its receipt')
    check(load('c-shutter-replay') == shutter, 'narrow-a replay must return its receipt')
    check(load('c-second-replay') == second, 'ab-through-a replay must return its receipt')
    check(load('c-receipt-first') == first, 'receipt read route must match print receipt')

    rack = load('c-rack')
    check(rack['charge'] == 1 and rack['spent'] == [0, 1, 0, 1], 'final rack')
    check(rack['remaining'] == [0, 0, 1, 1], 'source quota remaining')
    check(load('c-panel-a')['used'] == 'a-first', 'glass-a physical use')
    check(load('c-panel-ab')['used'] == 'ab-through-a', 'glass-ab physical use')
    usage = load('c-usage')
    check(usage['charge_matches'] and usage['stock_matches'], 'continuation usage check')
    tally = load('c-tally')
    check(tally['outcomes'] == {'printed': 2, 'shutter-set': 1}, 'continuation tally outcomes')
    check(tally['charges'] == 2, 'continuation tally charges')
    check(tally['source_debits'] == [{'mask': 1, 'units': 1}, {'mask': 3, 'units': 1}],
          'continuation source debits')

    # ---- Raw CLI exact-color guard chain: [4,2,2,1], charge 4 ----
    ganalysis = load('g-analysis')
    check([row['units'] for row in ganalysis['stock']] == [1, 1, 1, 1],
          'first witness must reduce to [1,1,1,1]')
    gissue = load('g-issue')
    check(gissue['source_stock'] == [1, 1, 1, 1] and gissue['charge'] == 4, 'guard permit')

    bad = load('g-bad')
    bo = bad['outcome']
    check(bo['state'] == 'wrong-color' and bo['source'] == 3 and bo['shutter'] == 3
          and bo['output'] == 3 and bo['wanted'] == 1, 'AB-open -> A must be wrong-color')
    check(bad['before'] == bad['after'], 'guard hold must not move the rack')
    check(load('g-bad-replay') == bad, 'guarded request replay keeps original receipt')
    check(load('g-panel-ab')['used'] is None, 'guarded AB glass stays unused')

    good = load('g-good')
    go = good['outcome']
    check(go['state'] == 'printed' and go['output'] == 1 and go['debited'] == 1
          and go['charged'] == 1, 'real A glass signs out pure A')
    check(good['after']['charge'] == 3 and good['after']['spent'] == [0, 1, 0, 0],
          'real A ledger')
    check(load('g-good-replay') == good, 'real-A replay keeps receipt')
    check(load('g-panel-a')['used'] == 'real-a', 'real A panel consumed')

    reuse = load('g-reuse')
    check(reuse['outcome']['state'] == 'already-used'
          and reuse['outcome']['previous'] == 'real-a', 'used glass anti-duplicate')
    gusage = load('g-usage')
    check(gusage['charge_matches'] and gusage['stock_matches'], 'guard usage check')
    check(load('g-rack')['charge'] == 3, 'guard final charge')

    print('CHECK_REPORTS OK: contrast, shift, guard and restart-continuation chains verified')


if __name__ == '__main__':
    main()
