"""Native-R reference values of the v1.7.0 SEM worked example (integ): the values of
tests/fixtures/v170/integ/examples_expected_v170.json (tools/integ170/sem_example_reference.R, plain lavaan), as Python
literals (repr round-trips every double exactly). A Python module, not a teaching-library data file, so the pinned
library manifest (acceptance contract TEACHING_LIBRARY_MANIFEST) is unchanged; tests/test_v170_integ_teach.py checks
the equality with the fixture."""

EXPECTED = {
    'ex.SEM01': {
        'npar': 39,
        'chisq': 38.91503379573216,
        'df': 51,
        'cfi': 1,
        'tli': 1.0116123297029638,
        'rmsea': 0,
        'srmr': 0.021463264512018212,
        'logl': -7341.734069758259,
    },
}
