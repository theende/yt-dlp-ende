import pathlib

import pytest
from yt_dlp import YoutubeDL

PLAYERS = pathlib.Path(__file__).parent / 'players'


class Logger:
    def __init__(self):
        self.messages = []

    def _log(self, message, *, once=False):
        self.messages.append(message)

    trace = debug = info = warning = error = _log


@pytest.fixture
def ydl():
    with YoutubeDL({'extractor_args': {}}) as ydl:
        yield ydl


@pytest.fixture
def ende(ydl):
    """The plugin module, as loaded by yt-dlp itself."""
    import yt_dlp_plugins.extractor.ende as module

    return module


@pytest.fixture
def make_provider(ydl, ende):
    ie = ydl.get_info_extractor('Youtube')

    def load_player(video_id, player_url, fatal=True):
        file = PLAYERS / player_url.partition('/s/player/')[2].replace('/', '_')
        if not file.exists():
            code = ie._download_webpage(player_url, video_id, fatal=fatal)
            PLAYERS.mkdir(exist_ok=True)
            file.write_text(code, encoding='utf-8')
        return file.read_text(encoding='utf-8')

    ie._load_player = load_player
    return lambda **settings: ende.EndeJCP(ie, Logger(), {k: [v] for k, v in settings.items()})


@pytest.fixture
def provider(make_provider):
    return make_provider()
