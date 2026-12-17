"""Solve YouTube's JavaScript challenges for yt-dlp with Ende (https://ende.sh).

Uses only yt-dlp's public provider API and the solver scripts in yt-dlp-ejs.
"""

from __future__ import annotations

import collections
import functools
import json
import os
import shlex
import shutil
import subprocess
from collections.abc import Generator
from typing import Any, cast

from yt_dlp.extractor.youtube.jsc.provider import (
    JsChallengeProvider,
    JsChallengeProviderError,
    JsChallengeProviderResponse,
    JsChallengeRequest,
    JsChallengeResponse,
    JsChallengeType,
    NChallengeOutput,
    SigChallengeOutput,
    register_preference,
    register_provider,
)
from yt_dlp.utils import Popen, version_tuple

try:
    from yt_dlp_ejs import version as EJS_VERSION
except ImportError:
    EJS_VERSION = None

__version__ = '0.1.0'

# YouTube's code gets no permissions: without an --allow-* flag, Ende denies
# files, network, env vars and subprocesses, and --no-prompt makes that final.
# The other flags keep the current folder's config, lockfile and any remote
# module from affecting the run.
_ENDE_ARGS = (
    'run',
    '--ext=js',
    '--no-prompt',
    '--no-config',
    '--no-lock',
    '--no-remote',
    '--cached-only',
    '--no-code-cache',
)


@register_provider
class EndeJCP(JsChallengeProvider):
    # The ignores here are for yt-dlp's own annotations, which don't fit how it
    # uses these two: a plain string, and a tuple of any length.
    PROVIDER_NAME = 'ende'  # pyright: ignore[reportAssignmentType]
    PROVIDER_VERSION = __version__
    BUG_REPORT_LOCATION = 'https://github.com/theende/yt-dlp-ende/issues'

    _SUPPORTED_TYPES = (JsChallengeType.N, JsChallengeType.SIG)  # pyright: ignore[reportAssignmentType]

    @functools.cached_property
    def _ende_path(self) -> str | None:
        values = cast('list[str]', self._configuration_arg('path', casesense=True))
        configured = values[0] if values else None
        if not configured:
            return shutil.which('ende')
        path = shutil.which(os.path.expanduser(configured))
        if not path:
            self.logger.warning(f'No Ende executable at the configured path: {configured}')
        return path

    @functools.cached_property
    def _has_solver(self) -> bool:
        # 0.9 changed how the scripts fit together. Older ones also fail on
        # YouTube's newer players, whichever runtime they're run with.
        if EJS_VERSION and version_tuple(EJS_VERSION, lenient=True) >= (0, 9):
            return True
        self.logger.warning(
            f'Ende needs yt-dlp-ejs 0.9 or later (found: {EJS_VERSION}). Update yt-dlp to get it'
        )
        return False

    def is_available(self) -> bool:
        return bool(self._ende_path and self._has_solver)

    def _real_bulk_solve(
        self, requests: list[JsChallengeRequest]
    ) -> Generator[JsChallengeProviderResponse, None, None]:
        by_player: dict[str, list[JsChallengeRequest]] = collections.defaultdict(list)
        for request in requests:
            by_player[request.input.player_url].append(request)

        for player_url, group in by_player.items():
            try:
                results = self._solve(player_url, group)
            except JsChallengeProviderError as error:
                for request in group:
                    yield JsChallengeProviderResponse(request, error=error)
                continue
            for request, result in zip(group, results, strict=True):
                yield self._to_response(request, result)

    def _solve(self, player_url: str, requests: list[JsChallengeRequest]) -> list[dict[str, Any]]:
        video_id = next((r.video_id for r in requests if r.video_id), None)
        player = self._get_player(video_id, player_url)
        self.logger.info('Solving JS challenges using Ende')
        stdout = self._run_ende(_build_script(player, requests))
        try:
            output = json.loads(stdout)
        except json.JSONDecodeError as error:
            raise JsChallengeProviderError(
                f'Ende printed invalid JSON: {stdout[:200]!r}'
            ) from error
        return output['responses']

    def _run_ende(self, script: str) -> str:
        assert self._ende_path, 'is_available() is checked before solving'
        cmd = [self._ende_path, *_ENDE_ARGS]
        # yt-dlp's documented setting for all of its JavaScript runtimes
        if self.ie._configuration_arg('jitless', ['false'], ie_key='youtube-ejs')[0] != 'false':
            cmd.append('--v8-flags=--jitless')
        cmd.append('-')
        self.logger.debug(f'Running Ende: {shlex.join(cmd)}')

        try:
            with Popen(
                cmd,
                text=True,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env={**os.environ, 'ENDE_NO_UPDATE_CHECK': '1'},
            ) as proc:
                stdout, stderr = proc.communicate_or_kill(script)
        except OSError as error:
            raise JsChallengeProviderError(f'Could not run Ende: {error}') from error

        if proc.returncode:
            raise JsChallengeProviderError(
                f'Ende exited with code {proc.returncode}: {stderr.strip()}'
            )
        if stderr:
            self.logger.debug(f'Ende wrote to stderr: {stderr.strip()}')
        return stdout

    @staticmethod
    def _to_response(
        request: JsChallengeRequest, result: dict[str, Any]
    ) -> JsChallengeProviderResponse:
        if result['type'] == 'error':
            return JsChallengeProviderResponse(
                request, error=JsChallengeProviderError(result['error'])
            )
        output = NChallengeOutput if request.type is JsChallengeType.N else SigChallengeOutput
        return JsChallengeProviderResponse(
            request, JsChallengeResponse(request.type, output(result['data']))
        )


@register_preference(EndeJCP)
def _prefer_ende(provider: JsChallengeProvider, requests: list[JsChallengeRequest]) -> int:
    # Above yt-dlp's built-in runtimes, the highest of which (Deno) is 1000.
    # They stay as fallbacks for anything Ende fails to solve.
    return 1100


def _build_script(player: str, requests: list[JsChallengeRequest]) -> str:
    # Imported here because yt-dlp-ejs may be missing; _has_solver checks for it
    from yt_dlp_ejs.yt import solver

    solver_input = {
        'type': 'player',
        'player': player,
        'requests': [
            {'type': request.type.value, 'challenges': request.input.challenges}
            for request in requests
        ],
        'output_preprocessed': False,
    }
    # The lib script defines `lib`. The core script takes its libraries from a
    # `require` function and defines `jsc`.
    return f"""\
{solver.lib()}
function require(name) {{ return lib.lib[name]; }}
{solver.core()}
console.log(JSON.stringify(jsc.default({json.dumps(solver_input)})));
"""
