import json

from blocklens.live.scorer import MANIFEST_PATH, with_reproduced

META = {"version": "v", "validation": {"out_of_time": {"tokens": 57, "pr_auc": 0.758}}}


def test_adds_reproduced_value_without_touching_the_artefact(tmp_path):
    m = tmp_path / "manifest.json"
    m.write_text(json.dumps({"figures": {"decay": {"oot_mar1_apr17": {"pr_auc": 0.7962}}}}))
    out = with_reproduced(META, m)
    assert out["validation"]["out_of_time"] == {"tokens": 57, "pr_auc": 0.758, "reproduced_pr_auc": 0.7962}
    assert "reproduced_pr_auc" not in META["validation"]["out_of_time"]


def test_missing_manifest_leaves_meta_as_is(tmp_path):
    assert with_reproduced(META, tmp_path / "absent.json") is META


def test_committed_manifest_has_the_value():
    assert MANIFEST_PATH.exists()
    oot = json.loads(MANIFEST_PATH.read_text(encoding="utf8"))["figures"]["decay"]["oot_mar1_apr17"]
    assert oot["pr_auc"] and oot["model_card_reported"] == 0.758
