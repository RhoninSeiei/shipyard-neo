from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.config import ContainerSpec, ProfileConfig, ResourceSpec, Settings
from app.drivers.docker.docker import DockerDriver
from app.models.cargo import Cargo
from app.models.session import Session


def _profile(cpus: float) -> ProfileConfig:
    return ProfileConfig(
        id="browser-python",
        containers=[
            ContainerSpec(
                name="ship",
                image="ship:latest",
                runtime_type="ship",
                runtime_port=8123,
                capabilities=["python", "shell", "filesystem"],
                resources=ResourceSpec(cpus=cpus, memory="1g"),
            ),
            ContainerSpec(
                name="browser",
                image="gull:latest",
                runtime_type="gull",
                runtime_port=8115,
                capabilities=["browser"],
                resources=ResourceSpec(cpus=cpus, memory="1g"),
            ),
        ],
    )


@pytest.fixture
def driver() -> DockerDriver:
    instance = DockerDriver.__new__(DockerDriver)
    instance._network = None
    instance._connect_mode = "container_network"
    instance._host_address = "127.0.0.1"
    instance._publish_ports = False
    instance._host_port = None
    instance._image_pull_policy = "if_not_present"
    instance._log = MagicMock()
    return instance


@pytest.fixture
def session() -> Session:
    return Session(
        id="sess-synology",
        sandbox_id="sandbox-synology",
        profile_id="browser-python",
        runtime_type="ship",
    )


@pytest.fixture
def cargo() -> Cargo:
    return Cargo(
        id="cargo-synology",
        owner="default",
        managed=True,
        driver_ref="vol-synology",
    )


@pytest.mark.asyncio
async def test_single_container_omits_zero_nano_cpus(driver, session, cargo):
    profile = _profile(0.0)
    client = SimpleNamespace(
        containers=SimpleNamespace(
            create=AsyncMock(return_value=SimpleNamespace(id="created-container"))
        )
    )
    driver._get_client = AsyncMock(return_value=client)
    driver._ensure_image = AsyncMock()

    with patch(
        "app.drivers.docker.docker.get_settings",
        return_value=Settings(profiles=[profile]),
    ):
        await driver.create(session, profile, cargo)

    config = client.containers.create.await_args.kwargs["config"]
    assert "NanoCpus" not in config["HostConfig"]


def test_multi_container_omits_zero_nano_cpus(driver, session, cargo):
    profile = _profile(0.0)

    with patch(
        "app.drivers.docker.docker.get_settings",
        return_value=Settings(profiles=[profile]),
    ):
        config, _name = driver._build_container_config(
            profile.containers[0],
            session=session,
            cargo=cargo,
            network_name="bay_net_sess-synology",
        )

    assert "NanoCpus" not in config["HostConfig"]


def test_multi_container_keeps_positive_nano_cpus(driver, session, cargo):
    profile = _profile(0.5)

    with patch(
        "app.drivers.docker.docker.get_settings",
        return_value=Settings(profiles=[profile]),
    ):
        config, _name = driver._build_container_config(
            profile.containers[0],
            session=session,
            cargo=cargo,
            network_name="bay_net_sess-synology",
        )

    assert config["HostConfig"]["NanoCpus"] == 500_000_000
