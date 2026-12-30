"""Check that a simulated road reservation moves the dock and survives repeated requests."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ships.verify import clearances, group_berths


def verify(root, out, min_berths=1):
    report=json.loads((root/'roads.json').read_text(encoding='utf-8'))
    ports=json.loads((root/'ports.json').read_text(encoding='utf-8'))
    expected={'riga','liepaja','ventspils'}
    groups=group_berths(ports,expected,expected)
    if min_berths<1 or any(len(ids)<min_berths for ids in groups.values()):
        raise ValueError(f'Expected at least {min_berths} berth(s) at each major port')
    ids={p['id'] for p in ports}
    if set(report['rejected'])!=ids or report['ports']!=len(ports) or report['veto']<len(ports):
        raise ValueError('The callback did not reject a proposal per berth or no alternate was built')
    if report['result']!=report['duplicate'] or 'block pier' not in report['result']:
        raise ValueError('Duplicate request or lookup failed')
    if 'lookups' in report or len(ports)>len(expected):
        if set(report.get('lookups',{}))!=ids:
            raise ValueError('Missing berth lookups')
        for key, lookup in report['lookups'].items():
            result=lookup['Item1']
            if (result!=lookup['Item2'] or 'block pier' not in result or
                    (key not in expected and key+' ·' not in result)):
                raise ValueError(f'Duplicate request or lookup failed for {key}')
    areas=clearances(ports)
    for key,point in report['rejected'].items():
        for name,x0,z0,x1,z1 in areas:
            if x0<=point['Item1']<x1 and z0<=point['Item2']<z1:
                raise ValueError(f"Occupied road reserved for {key} in {name}")
    print(f"{report['veto']} vetoes, {len(ports)} alternate docks, no overlaps")
    if out:
        out.mkdir(exist_ok=True,parents=True)
        if out.resolve()==root.resolve():
            raise ValueError('Keep output separate from raw evidence')
        evidence={key:report[key] for key in ('veto','ports','rejected','result','duplicate')}
        if 'lookups' in report:
            evidence['lookups']=report['lookups']
        (out/'roads.json').write_text(json.dumps(evidence,indent=2)+'\n',encoding='utf-8')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('--out',type=Path)
    parser.add_argument('--min-berths',type=int,default=1,help='Minimum per commercial port')
    args=parser.parse_args()
    verify(args.folder,args.out,args.min_berths)
