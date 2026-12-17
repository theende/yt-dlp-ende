"""Tests that need Ende on PATH but no network."""

import json

import pytest
from yt_dlp.extractor.youtube.jsc.provider import (
    JsChallengeProviderError,
    JsChallengeRequest,
    JsChallengeType,
    NChallengeInput,
    SigChallengeInput,
)


def n_request(player_url, *challenges):
    return JsChallengeRequest(JsChallengeType.N, NChallengeInput(player_url, list(challenges)))


def sig_request(player_url, *challenges):
    return JsChallengeRequest(JsChallengeType.SIG, SigChallengeInput(player_url, list(challenges)))


def test_ytdlp_loads_and_registers_the_plugin(ydl, ende):
    director = ydl.get_info_extractor('Youtube')
    director.initialize()
    assert isinstance(director._jsc_director.providers['Ende'], ende.EndeJCP)


def test_available_when_ende_is_on_path(provider):
    assert provider.is_available()


def test_unavailable_without_ende(provider, monkeypatch, tmp_path):
    monkeypatch.setenv('PATH', str(tmp_path))
    monkeypatch.chdir(tmp_path)
    assert not provider.is_available()


@pytest.mark.parametrize('version', [None, '0.8.0'])
def test_unavailable_without_recent_solver_scripts(provider, ende, monkeypatch, version):
    monkeypatch.setattr(ende, 'EJS_VERSION', version)
    assert not provider.is_available()
    assert not provider.is_available()
    (warning,) = provider.logger.messages
    assert str(version) in warning


def test_configured_path_is_used(make_provider, provider):
    assert make_provider(path=provider._ende_path)._ende_path == provider._ende_path


def test_bad_configured_path_warns_instead_of_using_path(make_provider):
    provider = make_provider(path='/nonexistent/ende')
    assert not provider.is_available()
    assert '/nonexistent/ende' in provider.logger.messages[0]


@pytest.mark.parametrize(
    'code',
    [
        'Ende.readTextFileSync("ende.json")',
        'Ende.writeTextFileSync("out.txt", "")',
        'Ende.env.get("PATH")',
        'new Ende.Command("ende").outputSync()',
        'await fetch("http://127.0.0.1:8787")',
    ],
)
def test_scripts_run_without_permissions(provider, code):
    script = f'try {{ {code}; console.log("allowed"); }} catch (e) {{ console.log(e.name); }}'
    assert provider._run_ende(script).strip() == 'NotCapable'


def test_config_in_the_current_folder_is_ignored(provider, monkeypatch, tmp_path):
    (tmp_path / 'ende.json').write_text('not json')
    monkeypatch.chdir(tmp_path)
    assert provider._run_ende('console.log(1)').strip() == '1'


def test_jitless_setting_is_passed_on(provider, ydl):
    script = 'console.log(typeof WebAssembly)'  # V8 removes it in jitless mode
    assert provider._run_ende(script).strip() == 'object'
    ydl.params['extractor_args']['youtube-ejs'] = {'jitless': ['true']}
    assert provider._run_ende(script).strip() == 'undefined'


def test_script_failure_reports_stderr(provider):
    with pytest.raises(JsChallengeProviderError, match='well darn'):
        provider._run_ende('throw new Error("well darn")')


def test_output_on_stderr_is_not_a_failure(provider):
    assert provider._run_ende('console.error("note"); console.log(1)').strip() == '1'


def test_requests_are_grouped_by_player(provider, monkeypatch):
    runs = []

    def solve(player_url, requests):
        runs.append((player_url, len(requests)))
        return [{'type': 'result', 'data': {'in': 'out'}} for _ in requests]

    monkeypatch.setattr(provider, '_solve', solve)
    requests = [n_request('a', 'in'), n_request('b', 'in'), sig_request('a', 'in')]
    responses = list(provider.bulk_solve(requests))

    assert runs == [('a', 2), ('b', 1)]
    assert {r.request.input.player_url for r in responses} == {'a', 'b'}
    assert all(r.response.output.results == {'in': 'out'} for r in responses)


def test_one_failing_player_does_not_stop_the_others(provider, monkeypatch):
    def solve(player_url, requests):
        if player_url == 'bad':
            raise JsChallengeProviderError('broken player')
        return [{'type': 'result', 'data': {'in': 'out'}}]

    monkeypatch.setattr(provider, '_solve', solve)
    bad, good = provider.bulk_solve([n_request('bad', 'in'), n_request('good', 'in')])

    assert isinstance(bad.error, JsChallengeProviderError)
    assert good.response


def test_solver_error_fails_only_its_request(provider, monkeypatch):
    results = [{'type': 'error', 'error': 'no n'}, {'type': 'result', 'data': {'in': 'out'}}]
    monkeypatch.setattr(provider.ie, '_load_player', lambda **kwargs: '')
    monkeypatch.setattr(provider, '_run_ende', lambda script: json.dumps({'responses': results}))
    n, sig = provider.bulk_solve([n_request('a', 'in'), sig_request('a', 'in')])

    assert isinstance(n.error, JsChallengeProviderError)
    assert sig.response


def test_invalid_output_is_a_provider_error(provider, monkeypatch):
    monkeypatch.setattr(provider.ie, '_load_player', lambda **kwargs: '')
    monkeypatch.setattr(provider, '_run_ende', lambda script: 'oops')
    (response,) = provider.bulk_solve([n_request('a', 'in')])

    assert 'oops' in str(response.error)
