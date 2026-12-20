import json

import pytest

from kol.colab_smoke import cleanup_runtime, decode_mcp, decode_transport, verify_execution


def test_remote_result_requires_expected_calculation_and_success():
    result = {"stdout": json.dumps({"marker": "kol-colab-cpu-smoke-v1", "sum_squares": 285})}
    assert verify_execution(result)["sum_squares"] == 285
    with pytest.raises(RuntimeError):
        verify_execution({**result, "executionError": {"name": "AssertionError"}})
    with pytest.raises(RuntimeError):
        verify_execution({"stdout": "no result"})


def test_mcp_errors_do_not_expose_content():
    with pytest.raises(RuntimeError) as error:
        decode_mcp({"result": {"isError": True, "content": [{"text": "SECRET"}]}})
    assert "SECRET" not in str(error.value)
    assert decode_mcp({"result": {"structuredContent": {"stdout": "ok"}}}) == {"stdout": "ok"}


def test_cleanup_refuses_existing_user_runtime_names():
    with pytest.raises(ValueError):
        cleanup_runtime(None, "runtimes/user-notebook")


def test_mcp_stream_skips_notifications_and_reads_terminal_result():
    text = (
        'event: message\ndata: {"jsonrpc":"2.0","method":"notifications/progress"}\n\n'
        'event: message\ndata: {"jsonrpc":"2.0","id":"test",\n'
        'data: "result":{"structuredContent":{"stdout":"ok"}}}\n\n'
    )
    assert decode_mcp(decode_transport(text)) == {"stdout": "ok"}
    with pytest.raises(RuntimeError):
        decode_transport('data: {"method":"notifications/progress"}\n\n')
