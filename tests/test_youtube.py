"""Solves real challenges with real player files, which it downloads once.

The expected values are yt-dlp/ejs's own test vectors (Unlicense).
"""

import pytest
from yt_dlp.extractor.youtube.jsc.provider import (
    JsChallengeRequest,
    JsChallengeType,
    NChallengeInput,
    SigChallengeInput,
)

PLAYER = 'https://www.youtube.com/s/player/3661b2b3/'
TV = PLAYER + 'tv-player-ias.vflset/tv-player-ias.js'
TCL = PLAYER + 'player_ias_tcl.vflset/en_US/base.js'

N = 'rYKKd90cGmViBQaX'
SIG = ''.join(map(chr, range(0x6B)))


def sig(hex_string):
    return bytes.fromhex(hex_string).decode()


TV_SIG = sig(
    '696867666564636261605F5E5D5C5B5A595857565554535251504F4E4D4C4B4A494847464544434241403F3E3D023B'
    '3A393837363534333231302F2E2D2C2B2A292827262524232221201F1E1D1C1B1A191817161514131211100F0E0D0C'
    '0B0A0908070605'
)
TCL_SIG = sig(
    '2E0102030405060708090A0B0C0D0E0F101112131415161718191A1B1C1D1E1F202122232425262728292A2B2C2D00'
    '2F3031326A3435363738393A3B3C3D3E3F694142434445464748494A4B4C4D4E4F505152535455565758595A5B5C5D'
    '5E5F6061626364656667'
)


@pytest.mark.network
def test_solves_n_and_signature_challenges(provider):
    expected = [(TV, 'tgcTVQWa8TJ', TV_SIG), (TCL, '40yTxc5suauj', TCL_SIG)]
    requests = []
    for url, _, _ in expected:
        requests.append(JsChallengeRequest(JsChallengeType.N, NChallengeInput(url, [N])))
        requests.append(JsChallengeRequest(JsChallengeType.SIG, SigChallengeInput(url, [SIG])))

    results = [r.response.output.results for r in provider.bulk_solve(requests)]

    assert results == [s for _, n, signature in expected for s in ({N: n}, {SIG: signature})]
