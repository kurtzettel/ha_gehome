"""Entity identifiers must not follow a serial that comes and goes.

Run with: pytest tests (needs pytest-homeassistant-custom-component).
"""

from unittest.mock import MagicMock

import pytest
from gehomesdk import ErdApplianceType, ErdCode
from homeassistant.helpers import device_registry as dr, entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.ge_home.const import CONF_ENTITY_IDENTIFIERS, DOMAIN
from custom_components.ge_home.entities.fridge import GeFreezer
from custom_components.ge_home.update_coordinator import GeHomeUpdateCoordinator

MAC = "AABBCCDDEE01"
SERIAL = "AB123456"


@pytest.fixture
def entry(hass):
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={"username": "u@example.com", "password": "p", "region": "US"},
        version=3,
    )
    entry.add_to_hass(hass)
    return entry


def start(hass, entry, serial, reported=True):
    """Simulate one startup and return the appliance API."""
    values = {ErdCode.MODEL_NUMBER: "CAE28", ErdCode.SABBATH_MODE: False}
    if reported:
        values[ErdCode.SERIAL_NUMBER] = serial
    appliance = MagicMock(
        mac_addr=MAC,
        appliance_type=ErdApplianceType.UNKNOWN,
        known_properties=set(values),
        initialized=True,
    )
    appliance.get_erd_value.side_effect = values.__getitem__
    appliance.translate_erd_code.side_effect = lambda code: code
    coordinator = GeHomeUpdateCoordinator(hass, entry)
    coordinator._dump_appliance = lambda *_: None
    coordinator._maybe_add_appliance_api(appliance)
    api = coordinator.appliance_apis[MAC]
    assert api.device_info  # read for every entity, must never raise
    ids = [e.unique_id for e in api.entities]
    assert ids == [f"ge_home_{api.serial_or_mac}_sabbath_mode"]
    return api


def register(hass, entry, *unique_ids, serial=None, disabled=False):
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, MAC)},
        serial_number=serial,
    )
    for uid in unique_ids:
        er.async_get(hass).async_get_or_create(
            "sensor", DOMAIN, uid, config_entry=entry, device_id=device.id,
            disabled_by=er.RegistryEntryDisabler.USER if disabled else None,
        )


def uids(identifier, count):
    return [f"ge_home_{identifier}_e{i}" for i in range(count)]


@pytest.mark.parametrize("later", [(None, True), ("", True), (None, False), ("00000000", True)])
async def test_serial_kept_when_blank_later(hass, entry, later):
    assert start(hass, entry, SERIAL).serial_or_mac == SERIAL
    assert start(hass, entry, *later).serial_or_mac == SERIAL


async def test_mac_kept_when_serial_appears_later(hass, entry):
    assert start(hass, entry, "").serial_or_mac == MAC
    assert start(hass, entry, SERIAL).serial_or_mac == MAC


@pytest.mark.parametrize("serial", [SERIAL, ""])
async def test_duplicated_install_uses_original_serial(hass, entry, serial):
    register(hass, entry, *uids(SERIAL, 14), *uids(MAC, 12), "ge_home__freezer", "ge_home__fridge")
    assert start(hass, entry, serial).serial_or_mac == SERIAL


async def test_upgrade_with_blank_serial_keeps_disabled_serial_entities(hass, entry):
    register(hass, entry, *uids(SERIAL, 3), disabled=True)
    assert start(hass, entry, "").serial_or_mac == SERIAL


async def test_manual_cleanup_keeps_mac(hass, entry):
    register(hass, entry, *uids(SERIAL, 2), *uids(MAC, 12))
    assert start(hass, entry, SERIAL).serial_or_mac == MAC


async def test_unprefixed_unique_id(hass, entry):
    register(hass, entry, f"{SERIAL}_kcup_hot_water")
    assert start(hass, entry, "").serial_or_mac == SERIAL


async def test_other_entry_data_kept(hass, entry):
    start(hass, entry, SERIAL)
    assert entry.data["password"] == "p"
    assert entry.data[CONF_ENTITY_IDENTIFIERS][MAC]["identifier"] == SERIAL


async def test_freezer_unique_id_survives_blank_serial(hass, entry):
    start(hass, entry, SERIAL)
    api = start(hass, entry, "")
    assert GeFreezer(api).unique_id == f"ge_home_{SERIAL}_freezer"


async def test_reauth_keeps_identifiers(hass, entry, monkeypatch):
    from custom_components.ge_home.config_flow import GeHomeConfigFlow

    hass.config_entries.async_update_entry(entry, unique_id="u@example.com")
    start(hass, entry, SERIAL)
    flow = GeHomeConfigFlow()
    flow.hass = hass
    flow.handler = DOMAIN

    async def valid(_):
        return {"title": "u"}, {}

    async def reload(_):
        return True

    monkeypatch.setattr(flow, "_async_validate_input", valid)
    monkeypatch.setattr(hass.config_entries, "async_reload", reload)
    await flow.async_step_reauth(
        {"username": "u@example.com", "password": "new", "region": "US"}
    )
    assert entry.data["password"] == "new"
    assert entry.data[CONF_ENTITY_IDENTIFIERS][MAC]["identifier"] == SERIAL
