"""Regenerates every v1.7.1 reference (app venv): python tools/oracle171/run_all.py [other output folder]."""
import sys

import case_constraints
import case_constraints_fiml
import case_fiml
import case_ordinal

if __name__ == "__main__":
    case_fiml.main(*sys.argv[1:2])
    case_ordinal.main(*sys.argv[1:2])
    case_constraints.main(*sys.argv[1:2])
    case_constraints_fiml.main(*sys.argv[1:2])
