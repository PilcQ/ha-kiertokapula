"""Tests for the automation blueprint."""

from __future__ import annotations

from pathlib import Path

from freezegun.api import FrozenDateTimeFactory
from homeassistant.components.automation.config import AUTOMATION_BLUEPRINT_SCHEMA
from homeassistant.components.blueprint.models import Blueprint
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from homeassistant.util import yaml as yaml_util
import pytest
from pytest_homeassistant_custom_component.common import (
    async_fire_time_changed,
    async_mock_service,
)

NAME = "emptying_reminder.yaml"
PATH = Path(__file__).parent.parent / "blueprints/automation/kiertokapula" / NAME
SENSOR = "sensor.next_emptying"
BINS = {
    "bins": [
        {"name": "Sekajäte 240 l", "dates": ["2026-12-29", "2027-01-26"]},
        {"name": "Biojäte 140 l", "dates": ["2026-12-29", "2027-01-12"]},
        {"name": "Kartonki 660 l", "dates": []},
    ]
}


def test_blueprint_is_valid() -> None:
    """Test that the blueprint passes Home Assistant's schema."""
    Blueprint(
        yaml_util.load_yaml(PATH),
        expected_domain="automation",
        schema=AUTOMATION_BLUEPRINT_SCHEMA,
    )


async def _setup(hass: HomeAssistant, days_before: int) -> list:
    """Install the blueprint with a test action instead of the phone notification."""
    text = PATH.read_text(encoding="utf-8")
    head, actions = text.split("\nactions:\n")
    _, message = actions.split("    message: >\n")
    message = "\n".join(f"  {line}" for line in message.splitlines())
    actions = (
        "  - action: test.notify\n    data:\n"
        '      title: "{{ notify_title }}"\n      message: >\n' + message
    )
    target = Path(hass.config.path("blueprints/automation/kiertokapula"))
    await hass.async_add_executor_job(lambda: target.mkdir(parents=True, exist_ok=True))
    await hass.async_add_executor_job(
        (target / NAME).write_text, f"{head}\nactions:\n{actions}\n", "utf-8"
    )
    calls = async_mock_service(hass, "test", "notify")
    assert await async_setup_component(
        hass,
        "automation",
        {
            "automation": {
                "use_blueprint": {
                    "path": f"kiertokapula/{NAME}",
                    "input": {
                        "emptying_sensor": SENSOR,
                        "days_before": days_before,
                        "notify_device": "abc123",
                    },
                }
            }
        },
    )
    await hass.async_block_till_done()
    return calls


async def _fire(hass: HomeAssistant, freezer: FrozenDateTimeFactory, day: str) -> None:
    freezer.move_to(f"{day} 16:00:00+00:00")  # 18:00 in Helsinki
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


async def _stop(hass: HomeAssistant) -> None:
    """Turn the automation off, so no time trigger is left armed after the test."""
    await hass.services.async_call(
        "automation", "turn_off", {"entity_id": "all"}, blocking=True
    )
    await hass.async_block_till_done()


@pytest.mark.parametrize(
    ("days_before", "day", "start"),
    [(0, 29, "Tänään"), (1, 28, "Huomenna"), (3, 26, "3 päivän päästä")],
)
async def test_reminder(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, days_before, day, start
) -> None:
    """Test that the reminder comes once, on the right day."""
    hass.states.async_set(SENSOR, "2026-12-29", BINS)
    calls = await _setup(hass, days_before)
    sent = []
    for number in range(24, 32):
        before = len(calls)
        await _fire(hass, freezer, f"2026-12-{number}")
        if len(calls) > before:
            sent.append(number)
    assert sent == [day]
    assert calls[0].data["title"] == "Jäteastian tyhjennys"
    assert calls[0].data["message"].split() == (
        f"{start} tyhjennetään: Sekajäte 240 l, Biojäte 140 l".split()
    )
    await _stop(hass)


@pytest.mark.parametrize("state", ["unknown", "unavailable", None])
async def test_quiet_without_data(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, state: str | None
) -> None:
    """Test that nothing is sent without data."""
    if state:
        hass.states.async_set(SENSOR, state)
    calls = await _setup(hass, 1)
    await _fire(hass, freezer, "2026-12-28")
    assert calls == []
    await _stop(hass)
