"""Reference values of the worked example ex.META01, as literals of tests/fixtures/v180/teach/examples_expected_v180.json
(tools/teach180/meta_example_reference.py: Python without StatExplore and without R). A module, not a library data file, as in
v1.7.0; tests/test_v180_meta_teaching.py checks the equality with the fixture."""

EXPECTED = {
    'ex.META01': {
        'k': 12,
        'estimate': 0.7093297946174038,
        'ci_low': 0.5570142302708545,
        'ci_high': 0.9032960563454661,
        'p': 0.009628627852311781,
        'pi_low': 0.41354358388394824,
        'pi_high': 1.2166764934579801,
        'Q': 16.122346539601807,
        'I2': 31.771718384911484,
        'tau2': 0.04657744216249677,
    },
}
