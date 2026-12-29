import pytest

from lot3.load_passes import clean
from lot3.metrics import absence_effect, team_metrics
from lot3.seed_sample import build
from lot3.sync import to_params


def test_metrics():
    m = team_metrics([(1, 2, 10), (2, 1, 10)])
    assert m == {"passes": 20, "density": 1.0, "top3_share": 1.0, "reciprocity": 1.0}
    assert team_metrics([])["passes"] == 0


def test_absence():
    assert absence_effect([(1, 2, 6), (2, 3, 4)], 1)["lost_pass_share"] == pytest.approx(0.6)


def test_clean_rejects_missing():
    with pytest.raises(ValueError):
        clean({"from_sb_id": 1})


def test_sync_drops_nested():
    p = to_params({"sb_id": 1, "club_sb_id": 2, "season": "s", "minutes": 90, "vec": [1]})
    assert p["props"] == {"minutes": 90}


def test_sample():
    edges, players = build()
    assert len(players) == 66 and len(edges) == 660
