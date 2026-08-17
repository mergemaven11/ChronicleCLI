from typer.testing import CliRunner

from cli.app import app

runner = CliRunner()


def test_cli_add_list_doctor(monkeypatch, tmp_path):
    monkeypatch.setenv("CHRONICLE_DATA_DIR", str(tmp_path / "data"))

    add_result = runner.invoke(
        app,
        [
            "add",
            "--title",
            "Deploy notes",
            "--content",
            "Validated a rollout",
            "--tag",
            "platform",
            "--json",
        ],
    )
    assert add_result.exit_code == 0, add_result.output
    assert "Deploy notes" in add_result.output

    list_result = runner.invoke(app, ["list", "--json"])
    assert list_result.exit_code == 0, list_result.output
    assert "platform" in list_result.output

    doctor_result = runner.invoke(app, ["doctor", "--json"])
    assert doctor_result.exit_code == 0, doctor_result.output
    assert '"ok": true' in doctor_result.output.lower()
