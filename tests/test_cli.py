import pytest

from basak_nutrition_mcp import __main__ as cli


def test_version_flag(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        cli.main(["--version"])
    assert exc.value.code == 0
    assert "0.1.0" in capsys.readouterr().out


def test_main_starts_stdio_transport_only(monkeypatch: pytest.MonkeyPatch) -> None:
    started: list[str] = []

    class FakeServer:
        def run(self, transport: str) -> None:
            started.append(transport)

    monkeypatch.setattr(cli, "create_server", lambda: FakeServer())
    cli.main([])
    assert started == ["stdio"]  # no network listener is ever opened


def test_unknown_flag_is_rejected() -> None:
    with pytest.raises(SystemExit) as exc:
        cli.main(["--host", "0.0.0.0"])
    assert exc.value.code == 2
