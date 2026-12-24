"""Tests for the automation blueprints."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

from freezegun.api import FrozenDateTimeFactory
from homeassistant.components.automation.config import AUTOMATION_BLUEPRINT_SCHEMA
from homeassistant.components.blueprint.models import Blueprint
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util, yaml as yaml_util
import pytest
from pytest_homeassistant_custom_component.common import (
    async_fire_time_changed,
    async_mock_service,
)

FOLDER = Path(__file__).parent.parent / "blueprints/automation/kiertokapula"
REMINDER = "emptying_reminder.yaml"
MOVED = "emptying_moved.yaml"
EVENT = "event.moved_emptying_day"
SENSOR = "sensor.next_emptying"
BINS = {
    "bins": [
        {"name": "Sekajäte 240 l", "dates": ["2026-12-29", "2027-01-26"]},
        {"name": "Biojäte 140 l", "dates": ["2026-12-29", "2027-01-12"]},
        {"name": "Kartonki 660 l", "dates": []},
    ]
}


@pytest.mark.parametrize("name", [REMINDER, MOVED])
def test_blueprint_is_valid(name: str) -> None:
    """Test that the blueprint passes Home Assistant's schema."""
    Blueprint(
        yaml_util.load_yaml(FOLDER / name),
        expected_domain="automation",
        schema=AUTOMATION_BLUEPRINT_SCHEMA,
    )


async def _setup(hass: HomeAssistant, name: str, inputs: dict) -> list:
    """Install the blueprint with a test action instead of the phone notification."""
    text = (FOLDER / name).read_text(encoding="utf-8")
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
        (target / name).write_text, f"{head}\nactions:\n{actions}\n", "utf-8"
    )
    calls = async_mock_service(hass, "test", "notify")
    assert await async_setup_component(
        hass,
        "automation",
        {
            "automation": {
                "use_blueprint": {
                    "path": f"kiertokapula/{name}",
                    "input": {"notify_device": "abc123", **inputs},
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
    ("inputs", "day", "start", "end"),
    [
        ({"days_before": 0}, 29, "Tänään", ""),
        ({}, 28, "Huomenna", ". Ehdit vielä viedä roskat."),
        ({"days_before": 3}, 26, "3 päivän päästä", ". Ehdit vielä viedä roskat."),
        ({"extra_text": "Muista!"}, 28, "Huomenna", ". Muista!"),
        ({"extra_text": ""}, 28, "Huomenna", ""),
    ],
)
async def test_reminder(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, inputs, day, start, end
) -> None:
    """Test that the reminder comes once, on the right day."""
    hass.states.async_set(SENSOR, "2026-12-29", BINS)
    calls = await _setup(hass, REMINDER, {"emptying_sensor": SENSOR, **inputs})
    sent = []
    for number in range(24, 32):
        before = len(calls)
        await _fire(hass, freezer, f"2026-12-{number}")
        if len(calls) > before:
            sent.append(number)
    assert sent == [day]
    assert calls[0].data["title"] == "Jäteastian tyhjennys"
    assert calls[0].data["message"].split() == (
        f"{start} tyhjennetään: Sekajäte 240 l, Biojäte 140 l{end}".split()
    )
    await _stop(hass)


@pytest.mark.parametrize("state", ["unknown", "unavailable", None])
async def test_quiet_without_data(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory, state: str | None
) -> None:
    """Test that nothing is sent without data."""
    if state:
        hass.states.async_set(SENSOR, state)
    calls = await _setup(hass, REMINDER, {"emptying_sensor": SENSOR})
    await _fire(hass, freezer, "2026-12-28")
    assert calls == []
    await _stop(hass)


def _moves(count: int) -> dict:
    move = {"name": "Biojäte 140 l", "from": "2027-01-04", "to": "2027-01-05"}
    return {"event_type": "moved", "moves": [move] * count}


@pytest.mark.parametrize(
    ("inputs", "count", "message"),
    [
        ({}, 1, "Biojäte 140 l: ma 4.1.2027 → ti 5.1.2027"),
        (
            {"date_format": "{y}-{m:02}-{d:02}"},
            2,
            "\n".join(["Biojäte 140 l: ma 2027-01-04 → ti 2027-01-05"] * 2),
        ),
        (
            {},
            7,
            "\n".join(["Biojäte 140 l: ma 4.1.2027 → ti 5.1.2027"] * 5)
            + " ja 2 muuta päivää",
        ),
    ],
)
async def test_moved(hass: HomeAssistant, inputs, count, message) -> None:
    """Test the message of a moved day."""
    hass.states.async_set(EVENT, "unknown")
    calls = await _setup(hass, MOVED, {"moved_event": EVENT, **inputs})
    hass.states.async_set(EVENT, dt_util.utcnow().isoformat(), _moves(count))
    await hass.async_block_till_done()
    assert [call.data["message"] for call in calls] == [message]
    assert calls[0].data["title"] == "Tyhjennyspäivä siirtyi"


async def test_old_move_is_not_told_again(hass: HomeAssistant) -> None:
    """Test a restart and an outage, when the old event comes back."""
    calls = await _setup(hass, MOVED, {"moved_event": EVENT})
    old = (dt_util.utcnow() - timedelta(hours=3)).isoformat()
    for state in ("unavailable", old, "unknown", old):
        hass.states.async_set(EVENT, state, _moves(1))
        await hass.async_block_till_done()
    assert calls == []
