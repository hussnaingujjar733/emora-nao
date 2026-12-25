from pathlib import Path

import pytest

from simulation.launch import local_model_command, positive_env_int


@pytest.mark.parametrize(
    ("name", "default", "configured", "expected"),
    [
        ("EMORA_LLM_CTX_SIZE", 1024, None, 1024),
        ("EMORA_LLM_CTX_SIZE", 1024, "2048", 2048),
        ("EMORA_LLM_THREADS", 2, "1", 1),
    ],
)
def test_positive_env_int_uses_default_or_configured_value(monkeypatch, name, default, configured, expected):
    if configured is None:
        monkeypatch.delenv(name, raising=False)
    else:
        monkeypatch.setenv(name, configured)

    assert positive_env_int(name, default) == expected


@pytest.mark.parametrize("value", ["", "0", "-1", "abc", "1.5"])
def test_positive_env_int_rejects_invalid_values(monkeypatch, value):
    monkeypatch.setenv("EMORA_LLM_CTX_SIZE", value)

    with pytest.raises(RuntimeError, match="positive integer"):
        positive_env_int("EMORA_LLM_CTX_SIZE", 1024)


def test_local_model_command_uses_cpu_memory_safe_settings(tmp_path):
    model = tmp_path / "qwen.gguf"
    model.touch()

    command = local_model_command("llama-server", model, "qwen", 9091, 1024, 2)

    assert command[command.index("--ctx-size") + 1] == "1024"
    assert command[command.index("--threads") + 1] == "2"
    assert command[command.index("--threads-batch") + 1] == "2"
    assert command[command.index("--batch-size") + 1] == "128"
    assert command[command.index("--ubatch-size") + 1] == "64"
    assert not any(argument in {"-ngl", "--n-gpu-layers"} for argument in command)
    assert str(model.resolve()) in command
