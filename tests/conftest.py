import pytest
from fastapi.testclient import TestClient

from tilvar.app import create_app
from tilvar.config import AppConfig, ConfigStore, EndpointConfig, ModelConfig, SecuritySettings, ServerSettings
from tilvar.db import Database


def make_config(tmp_path, **kw) -> AppConfig:
    return AppConfig(
        server=ServerSettings(data_dir=str(tmp_path)),
        default_model="tilvar-mock",
        endpoints=[EndpointConfig(id="mock", type="mock", base_url="", auto_discover=False)],
        models=[ModelConfig(id="tilvar-mock", endpoint="mock", model="tilvar-mock")],
        security=SecuritySettings(**kw.pop("security", {})),
        **kw,
    )


@pytest.fixture
def config(tmp_path):
    return make_config(tmp_path)


@pytest.fixture
def app(tmp_path, config):
    store = ConfigStore(path=tmp_path / "config.yaml", config=config)
    return create_app(store, db=Database(tmp_path / "t.db"), start_mcp=False, configure_logging=False)


@pytest.fixture
def client(app):
    with TestClient(app, client=("127.0.0.1", 5000)) as c:
        yield c


@pytest.fixture
def remote_client(app):
    with TestClient(app, client=("203.0.113.9", 5000)) as c:
        yield c


@pytest.fixture
def api_key(app):
    _, key = app.state.tilvar.keys.create("test", ["*"], 1000)
    return key
