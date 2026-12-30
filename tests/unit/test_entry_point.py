from mcp_example import __main__


def test_main_loads_dotenv_and_starts_uvicorn_safely(tmp_path, monkeypatch):
    (tmp_path / ".env").write_text("MCP_PORT=9123\nMCP_HOST=10.0.0.1\n", encoding="utf-8-sig")
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("MCP_PORT", raising=False)
    monkeypatch.setenv("MCP_HOST", "127.0.0.1")  # the environment wins over .env
    started = {}
    monkeypatch.setattr(__main__, "configure_logging", lambda: None)
    monkeypatch.setattr(__main__, "create_http_app", lambda: "app")
    monkeypatch.setattr(__main__.uvicorn, "run", lambda app, **kwargs: started.update(kwargs))

    __main__.main()

    assert (started["host"], started["port"]) == ("127.0.0.1", 9123)
    assert started["lifespan"] == "on"
    assert started["access_log"] is False
    assert started["proxy_headers"] is False
