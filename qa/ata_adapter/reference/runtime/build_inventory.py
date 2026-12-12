"""Write the candidate runtime inventory (adapter 0.6.0, EXT-A5-07) from a candidate's bundled runtime.

  python reference/runtime/build_inventory.py <folder holding R/ and rlib/> [--out <json>]

<folder> is the portable StatExplore folder of the candidate build (or of a build with the identical runtime).
Adapter 0.10.0: the default rule is the current one (runtime.RULE_CURRENT = CANDIDATE_INVENTORY_1.5.0, written to
Candidate_Runtime_Inventory_1.5.0.json; --out defaults to the rule's own inventory file); --rule names an older rule only to reproduce its file (never overwrite a pinned one). The
inventory records every R/ and rlib/ file (SHA-256), each package's version (read from its DESCRIPTION), folder and tree
fingerprint, the R version, Rscript and the candidate lock. It is only DATA: it becomes trusted when its SHA-256 is
written into controller/runtime.py (the rule's inventory pin) by a reviewed commit, and every run then proves it against the
Alpha.2 portable, the historical lock and the approved-additions list (runtime.verify_candidate). The builder refuses to
write an inventory whose package set is not historical lock + approved additions.
"""
import argparse, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from controller import runtime


def main(argv=None):
    a = argparse.ArgumentParser(); a.add_argument('base', type=Path); a.add_argument('--out', type=Path)
    a.add_argument('--rule', default=runtime.RULE_CURRENT, choices=runtime.CANDIDATE_RULES)
    a = a.parse_args(argv)
    a.out = a.out or runtime.rule_files(a.rule)[1]
    inv = runtime.build(a.base, a.rule)
    exp = runtime.expected_packages(a.rule)
    runtime.require(inv['R'] == exp['R'] and {k: v['version'] for k, v in inv['packages'].items()} == exp['packages'],
                    'the runtime at %s is not historical lock + approved additions' % a.base)
    data = (json.dumps(inv, indent=1, sort_keys=True) + '\n').encode('utf-8')
    a.out.write_bytes(data)
    print('rule', a.rule, 'files', len(inv['files']), 'packages', len(inv['packages']), 'inventory SHA-256', runtime.sha_bytes(data))


if __name__ == '__main__':
    main()
