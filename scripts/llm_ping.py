import time

from app.llm_client import LLMError, load_config, stream_chat


def main():
    messages = [{"role": "user", "content": "Reply with one short sentence about football."}]
    start = time.perf_counter()
    first = None
    pieces = 0
    try:
        for piece in stream_chat(load_config(), messages, max_tokens=40):
            if first is None:
                first = time.perf_counter() - start
            pieces += 1
            print(piece, end="", flush=True)
    except LLMError as err:
        print(f"LLM error: {err}")
        return
    total = time.perf_counter() - start
    print(f"\n\ntime to first piece: {first:.1f} s | total: {total:.1f} s | pieces: {pieces}")


if __name__ == "__main__":
    main()
