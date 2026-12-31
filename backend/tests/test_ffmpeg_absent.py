from video_doublons_api.miniatures import CacheMedias, _lancer


def test_lancer_sans_ffmpeg(monkeypatch):
    def absent(*_args, **_kwargs):
        raise FileNotFoundError("ffmpeg")

    monkeypatch.setattr("video_doublons_api.miniatures.subprocess.run", absent)
    resultat = _lancer(["ffmpeg", "-version"])
    assert resultat.returncode == 127


def test_cache_medias_demarre_sans_ffmpeg(tmp_path, monkeypatch):
    def absent(*_args, **_kwargs):
        raise FileNotFoundError("ffmpeg")

    monkeypatch.setattr("video_doublons_api.miniatures.subprocess.run", absent)
    cache = CacheMedias(tmp_path / "cache")
    assert cache._repli.is_file()
