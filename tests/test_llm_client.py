import httpx
import pytest

from app.llm_client import LLMConfig, LLMError, complete, load_config, stream_chat

CONFIG = LLMConfig("local", "http://llm:8081/v1", "test-model", "")
MESSAGES = [{"role": "user", "content": "hi"}]


def _sse(*pieces):
    chunks = [f'data: {{"choices":[{{"delta":{{"content":"{p}"}}}}]}}\n\n' for p in pieces]
    return ("".join(chunks) + "data: [DONE]\n\n").encode()


def test_stream_yields_pieces_in_order():
    transport = httpx.MockTransport(lambda request: httpx.Response(200, content=_sse("Fra", "nce", " won")))
    assert list(stream_chat(CONFIG, MESSAGES, transport=transport)) == ["Fra", "nce", " won"]
    assert complete(CONFIG, MESSAGES, transport=transport) == "France won"


def test_request_goes_to_chat_completions_with_stream_flag():
    seen = {}

    def handler(request):
        seen["url"] = str(request.url)
        seen["body"] = request.content.decode()
        return httpx.Response(200, content=_sse("ok"))

    complete(CONFIG, MESSAGES, transport=httpx.MockTransport(handler))
    assert seen["url"] == "http://llm:8081/v1/chat/completions"
    assert '"stream":true' in seen["body"].replace(" ", "")


def test_api_key_is_sent_as_bearer_only_when_present():
    seen = {}

    def handler(request):
        seen["auth"] = request.headers.get("authorization")
        return httpx.Response(200, content=_sse("ok"))

    groq = LLMConfig("groq", "https://example.test/v1", "m", "secret-key")
    complete(groq, MESSAGES, transport=httpx.MockTransport(handler))
    assert seen["auth"] == "Bearer secret-key"
    complete(CONFIG, MESSAGES, transport=httpx.MockTransport(handler))
    assert seen["auth"] is None


def test_server_down_gives_friendly_error():
    def handler(request):
        raise httpx.ConnectError("boom")

    with pytest.raises(LLMError, match="Cannot reach"):
        complete(CONFIG, MESSAGES, transport=httpx.MockTransport(handler))


def test_http_error_gives_friendly_error_without_body():
    transport = httpx.MockTransport(lambda request: httpx.Response(500, content=b"secret internals"))
    with pytest.raises(LLMError, match="HTTP 500") as info:
        complete(CONFIG, MESSAGES, transport=transport)
    assert "secret internals" not in str(info.value)


def test_config_defaults_to_local():
    cfg = load_config({})
    assert cfg.provider == "local" and cfg.base_url == "http://llm:8081/v1" and cfg.api_key == ""


def test_empty_env_values_fall_back_to_defaults_and_groq_ignores_the_local_url():
    assert load_config({"LLM_MODEL": "", "LLM_BASE_URL": ""}).model == "qwen3-4b-instruct-2507"
    env = {"LLM_PROVIDER": "groq", "GROQ_API_KEY": "k", "LLM_MODEL": "m", "LLM_BASE_URL": "http://llm:8081/v1"}
    assert load_config(env).base_url == "https://api.groq.com/openai/v1"


def test_config_groq_requires_key_and_model():
    with pytest.raises(LLMError, match="GROQ_API_KEY"):
        load_config({"LLM_PROVIDER": "groq"})
    cfg = load_config({"LLM_PROVIDER": "groq", "GROQ_API_KEY": "k", "LLM_MODEL": "m"})
    assert cfg.provider == "groq" and cfg.base_url.startswith("https://api.groq.com")


def test_config_unknown_provider():
    with pytest.raises(LLMError, match="Unknown LLM_PROVIDER"):
        load_config({"LLM_PROVIDER": "openai"})
