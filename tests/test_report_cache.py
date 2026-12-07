from app.report import build_messages
from app.report_cache import cache_key, load_cached, runtime_dir, save_cached

FACTS = "Match: France vs Romania, final score 2-1"


def test_key_changes_with_model_facts_and_prompt():
    key = cache_key("m", build_messages(FACTS))
    assert key == cache_key("m", build_messages(FACTS))
    assert key != cache_key("other", build_messages(FACTS))
    assert key != cache_key("m", build_messages(FACTS + " "))
    assert key != cache_key("m", build_messages(FACTS, "Who scored?"))


def test_save_then_load(tmp_path):
    key = cache_key("m", build_messages(FACTS))
    assert load_cached(key, [tmp_path]) is None
    assert save_cached(key, "France won 2-1.", "m", tmp_path)
    entry = load_cached(key, [None, tmp_path])
    assert entry["text"] == "France won 2-1." and entry["model"] == "m"


def test_no_runtime_dir_means_no_write():
    assert runtime_dir({}) is None
    assert runtime_dir({"REPORT_CACHE_DIR": "/srv/app/cache"}).as_posix() == "/srv/app/cache"
