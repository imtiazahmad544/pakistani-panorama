"""API key pool auto-detection, rotation, and failover tests.

Scheme: base name for 1st key, _1 for 2nd, _2 for 3rd, ... (0..n).
"""

from __future__ import annotations

import pytest

from backend.app.schemas import APIError
from backend.app.services import gemini_recognize, groq_chat
from backend.app.services.key_pool import KeyPool, classify_key_error, load_key_pool


# --- Detection ------------------------------------------------------------

def test_detect_zero_keys():
    assert load_key_pool("GEMINI_API_KEY", {}) == []


def test_detect_one_key():
    env = {"GEMINI_API_KEY": "k0"}
    assert load_key_pool("GEMINI_API_KEY", env) == ["k0"]


def test_detect_many_keys_in_order():
    env = {
        "GEMINI_API_KEY": "k0",
        "GEMINI_API_KEY_1": "k1",
        "GEMINI_API_KEY_2": "k2",
        "GEMINI_API_KEY_3": "k3",
    }
    assert load_key_pool("GEMINI_API_KEY", env) == ["k0", "k1", "k2", "k3"]


def test_detect_gaps_tolerated():
    env = {"GROQ_API_KEY": "g0", "GROQ_API_KEY_2": "g2", "GROQ_API_KEY_5": "g5"}
    assert load_key_pool("GROQ_API_KEY", env) == ["g0", "g2", "g5"]


def test_detect_no_base_only_suffixes():
    env = {"GROQ_API_KEY_1": "g1", "GROQ_API_KEY_2": "g2"}
    assert load_key_pool("GROQ_API_KEY", env) == ["g1", "g2"]


def test_detect_dupes_and_blanks_removed():
    env = {
        "GEMINI_API_KEY": "k0",
        "GEMINI_API_KEY_1": "k0",
        "GEMINI_API_KEY_2": "  ",
        "GEMINI_API_KEY_3": " k3 ",
    }
    assert load_key_pool("GEMINI_API_KEY", env) == ["k0", "k3"]


def test_detect_fallback_base_value():
    assert load_key_pool("GEMINI_API_KEY", {}, fallback_value="base") == ["base"]
    env = {"GEMINI_API_KEY_1": "k1"}
    assert load_key_pool("GEMINI_API_KEY", env, fallback_value="base") == ["base", "k1"]


# --- Rotation / parking ----------------------------------------------------

def test_round_robin_order():
    pool = KeyPool("gemini", ["k0", "k1", "k2"])
    starts = [pool.candidates()[0][1] for _ in range(4)]
    assert starts == ["k0", "k1", "k2", "k0"]


def test_parked_key_skipped():
    pool = KeyPool("gemini", ["k0", "k1"])
    pool.park(0, "quota")
    assert [k for _, k in pool.candidates()] == ["k1"]


def test_all_parked_no_candidates():
    pool = KeyPool("gemini", ["k0"])
    pool.park(0, "auth")
    assert pool.candidates() == []
    assert pool.next_key() == "k0"  # maps fallback still returns a key


def test_classify_key_error():
    assert classify_key_error(RuntimeError("429 quota exceeded")) == "quota"
    assert classify_key_error(RuntimeError("401 invalid api key")) == "auth"
    assert classify_key_error(RuntimeError("403 forbidden")) == "auth"
    assert classify_key_error(RuntimeError("connection reset")) is None


def test_pool_run_failover_on_429():
    pool = KeyPool("groq", ["bad", "good"])
    seen = []

    def fn(key):
        seen.append(key)
        if key == "bad":
            raise RuntimeError("429 rate limit")
        return "ok"

    assert pool.run(fn) == "ok"
    assert seen == ["bad", "good"]
    # bad key parked afterwards
    assert [k for _, k in pool.candidates()] == ["good"]


def test_pool_run_all_exhausted_raises():
    pool = KeyPool("groq", ["a", "b"])

    def fn(key):
        raise RuntimeError("429 quota")

    with pytest.raises(RuntimeError, match="429"):
        pool.run(fn)


# --- Service-level failover (mocked providers) -----------------------------

class _FakeGeminiResp:
    text = '{"name": "Badshahi Mosque", "confidence": "high", "history": "Built 1673."}'


def test_gemini_failover_to_second_key(monkeypatch):
    used = []

    class FakeModels:
        def __init__(self, key):
            self.key = key

        def generate_content(self, **kwargs):
            used.append(self.key)
            if self.key == "bad":
                raise RuntimeError("429 RESOURCE_EXHAUSTED quota")
            return _FakeGeminiResp()

    class FakeClient:
        def __init__(self, api_key, http_options=None):
            self.models = FakeModels(api_key)

    monkeypatch.setattr(gemini_recognize.genai, "Client", FakeClient)
    pool = KeyPool("gemini", ["bad", "good"])
    result = gemini_recognize.call_gemini_recognize(b"img", "image/jpeg", pool=pool)
    assert result["name"] == "Badshahi Mosque"
    assert used == ["bad", "good"]


def test_gemini_all_keys_exhausted_honest_429(monkeypatch):
    class FakeModels:
        def generate_content(self, **kwargs):
            raise RuntimeError("429 quota")

    class FakeClient:
        def __init__(self, api_key, http_options=None):
            self.models = FakeModels()

    monkeypatch.setattr(gemini_recognize.genai, "Client", FakeClient)
    pool = KeyPool("gemini", ["a", "b"])
    with pytest.raises(APIError) as err:
        gemini_recognize.call_gemini_recognize(b"img", "image/jpeg", pool=pool)
    assert err.value.status_code == 429
    assert "all configured keys" in err.value.message


def test_gemini_zero_keys_503():
    with pytest.raises(APIError) as err:
        gemini_recognize.call_gemini_recognize(b"img", "image/jpeg", pool=KeyPool("gemini", []))
    assert err.value.status_code == 503


def _fake_groq_client_factory(used, bad_keys):
    class FakeCompletions:
        def __init__(self, key):
            self.key = key

        def create(self, **kwargs):
            used.append(self.key)
            if self.key in bad_keys:
                raise RuntimeError("429 rate limit reached")

            class Msg:
                content = "Badshahi Mosque was built in 1673."

            class Choice:
                message = Msg()

            class Resp:
                choices = [Choice()]

            return Resp()

    class FakeChat:
        def __init__(self, key):
            self.completions = FakeCompletions(key)

    class FakeGroq:
        def __init__(self, api_key, timeout=None, max_retries=None):
            self.chat = FakeChat(api_key)

    return FakeGroq


def test_groq_failover_to_second_key(monkeypatch):
    used = []
    monkeypatch.setattr(groq_chat, "Groq", _fake_groq_client_factory(used, {"bad"}))
    pool = KeyPool("groq", ["bad", "good"])
    answer = groq_chat.complete_groq_answer(
        [{"role": "user", "content": "hi"}], pool=pool
    )
    assert "1673" in answer
    assert used == ["bad", "good"]


def test_groq_all_keys_exhausted_honest_429(monkeypatch):
    used = []
    monkeypatch.setattr(groq_chat, "Groq", _fake_groq_client_factory(used, {"a", "b"}))
    pool = KeyPool("groq", ["a", "b"])
    with pytest.raises(APIError) as err:
        groq_chat.complete_groq_answer([{"role": "user", "content": "hi"}], pool=pool)
    assert err.value.status_code == 429
    assert used == ["a", "b"]


def test_groq_zero_keys_503():
    with pytest.raises(APIError) as err:
        groq_chat.complete_groq_answer(
            [{"role": "user", "content": "hi"}], pool=KeyPool("groq", [])
        )
    assert err.value.status_code == 503
