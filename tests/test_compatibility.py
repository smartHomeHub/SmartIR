"""Compatibility checks using real Home Assistant services, without hardware.

Run with Python 3.14 and requirements-test.txt installed:
    python -m unittest discover -s tests -v
"""

import json
import logging
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from aiohttp import web
from aiohttp.test_utils import TestServer
from homeassistant import loader
from homeassistant.components import persistent_notification
from homeassistant.config_entries import ConfigEntries
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry, entity_registry
from homeassistant.helpers.entity_component import EntityComponent
from homeassistant.util.unit_system import METRIC_SYSTEM, US_CUSTOMARY_SYSTEM

from custom_components import smartir
from custom_components.smartir.climate import PLATFORM_SCHEMA, SmartIRClimate


class HomeAssistantTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.hass = HomeAssistant(self.directory.name)
        loader.async_setup(self.hass)
        self.addCleanup(self.directory.cleanup)
        self.addAsyncCleanup(self.hass.async_stop)


class ReleaseMetadataTests(unittest.TestCase):
    def test_release_versions_and_minimum_are_consistent(self):
        root = Path(__file__).resolve().parents[1]
        manifest = json.loads(
            (root / "custom_components/smartir/manifest.json").read_text(encoding="utf-8")
        )
        hacs = json.loads((root / "hacs.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["version"], smartir.VERSION)
        self.assertEqual(manifest["updater"]["version"], smartir.VERSION)
        self.assertEqual(manifest["homeassistant"], hacs["homeassistant"])


class SetupTests(HomeAssistantTest):
    async def test_unsupported_versions_refuse_setup_even_without_smartir_config(self):
        for version in ("2026.10.4", "2026.11.0b1", "2026.11.0.dev0"):
            for config in ({}, smartir.CONFIG_SCHEMA({"smartir": {"check_updates": False}})):
                with self.subTest(version=version, config=config):
                    with patch.object(smartir, "current_ha_version", version):
                        with self.assertLogs("custom_components.smartir", level="ERROR") as logs:
                            self.assertFalse(await smartir.async_setup(self.hass, config))
                    self.assertIn("requires Home Assistant 2026.11.0 or newer", logs.output[0])
                    self.assertIn(version, logs.output[0])
                    self.assertFalse(self.hass.services.has_service("smartir", "check_updates"))
                    self.assertFalse(self.hass.services.has_service("smartir", "update_component"))

    async def test_minimum_and_newer_versions_allow_setup(self):
        config = smartir.CONFIG_SCHEMA({"smartir": {"check_updates": False}})
        for version in ("2026.11.0", "2026.11.1", "2026.12.2", "2027.1.0.dev0"):
            with self.subTest(version=version):
                with patch.object(smartir, "current_ha_version", version):
                    self.assertTrue(await smartir.async_setup(self.hass, config))
                self.assertTrue(self.hass.services.has_service("smartir", "check_updates"))
                self.assertTrue(self.hass.services.has_service("smartir", "update_component"))


class UpdateTests(HomeAssistantTest):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        # Keep the synthetic update fixtures independent of the actual release.
        version_patch = patch.object(smartir, "VERSION", "1.18.2")
        version_patch.start()
        self.addCleanup(version_patch.stop)
        self.manifest = {
            "homeassistant": "2026.11.0",
            "updater": {
                "version": "1.18.3",
                "releaseNotes": "Compatibility fixes",
                "files": ["nested/example.py"],
            },
        }
        self.download_status = 200
        self.downloads = []
        self.notifications = []

        async def manifest(request):
            return web.Response(text=json.dumps(self.manifest))

        async def download(request):
            self.downloads.append(request.path)
            return web.Response(text="# updated file\n", status=self.download_status)

        app = web.Application()
        app.router.add_get("/{branch}/manifest.json", manifest)
        app.router.add_get("/{branch}/nested/example.py", download)
        server = TestServer(app)
        await server.start_server()
        self.addAsyncCleanup(server.close)
        for name, value in (
            ("MANIFEST_URL", str(server.make_url("/")) + "{}/manifest.json"),
            ("REMOTE_BASE_URL", str(server.make_url("/")) + "{}/"),
            ("COMPONENT_ABS_DIR", self.directory.name),
        ):
            patcher = patch.object(smartir, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

        @callback
        def notification_received(update_type, notifications):
            self.notifications.extend(notifications.values())

        self.addCleanup(persistent_notification.async_register_callback(
            self.hass, notification_received
        ))
        await self.setup_smartir()

    async def setup_smartir(self, startup_check=False):
        config = smartir.CONFIG_SCHEMA({"smartir": {"check_updates": startup_check}})
        self.assertTrue(await smartir.async_setup(self.hass, config))
        await self.hass.async_block_till_done()

    async def call_service(self, service):
        await self.hass.services.async_call("smartir", service, blocking=True)
        await self.hass.async_block_till_done()

    def assert_notification(self, message):
        self.assertEqual(len(self.notifications), 1)
        self.assertEqual(self.notifications[0]["title"], "SmartIR")
        self.assertIn(message, self.notifications[0]["message"])

    async def test_latest_version_notifies_only_on_manual_check(self):
        self.manifest["updater"]["version"] = "1.18.2"
        await self.setup_smartir(startup_check=True)
        self.assertEqual(self.notifications, [])
        await self.call_service("check_updates")
        self.assert_notification("already using the latest version")
        self.assertEqual(self.downloads, [])

    async def test_startup_announces_available_update(self):
        await self.setup_smartir(startup_check=True)
        self.assert_notification("available (1.18.3)")
        self.assertEqual(self.downloads, [])

    async def test_manual_check_announces_available_update(self):
        await self.call_service("check_updates")
        self.assert_notification("available (1.18.3)")
        self.assertEqual(self.downloads, [])

    async def test_update_rejects_incompatible_home_assistant(self):
        self.manifest["homeassistant"] = "2027.1.0"
        await self.call_service("update_component")
        self.assert_notification("**incompatible**")
        self.assertEqual(self.downloads, [])

    async def test_prerelease_and_development_versions(self):
        self.manifest["homeassistant"] = "2026.12.0"
        for version, message in (
            ("2026.12.0b1", "**incompatible**"),
            ("2026.12.0.dev0", "**incompatible**"),
            ("2026.12.0", "available (1.18.3)"),
            ("2027.1.0.dev0", "available (1.18.3)"),
        ):
            with self.subTest(version=version):
                self.notifications.clear()
                with patch.object(smartir, "current_ha_version", version):
                    await self.call_service("check_updates")
                self.assert_notification(message)

    async def test_update_downloads_file_and_notifies(self):
        await self.call_service("update_component")
        self.assert_notification("Successfully updated to 1.18.3")
        self.assertEqual(self.downloads, ["/master/nested/example.py"])
        self.assertEqual(
            (Path(self.directory.name) / "nested/example.py").read_text(),
            "# updated file\n",
        )

    async def test_failed_download_notifies_without_claiming_success(self):
        self.download_status = 404
        with self.assertLogs("custom_components.smartir", level="ERROR"):
            await self.call_service("update_component")
        self.assert_notification("error updating one or more files")
        self.assertFalse((Path(self.directory.name) / "nested/example.py").exists())


class ClimateTests(HomeAssistantTest):
    async def test_celsius_and_fahrenheit_states_and_commands(self):
        self.hass.config_entries = ConfigEntries(self.hass, {})
        await self.hass.config_entries.async_initialize()
        device_registry.async_setup(self.hass)
        await device_registry.async_load(self.hass)
        await entity_registry.async_load(self.hass)
        component = EntityComponent(logging.getLogger(__name__), "climate", self.hass)
        commands = []

        @callback
        def record_command(service):
            commands.append(service.data)

        self.hass.services.async_register("remote", "send_command", record_command)
        for profile, units, measured, displayed, updated, target, minimum, maximum in (
            (1134, METRIC_SYSTEM, 28.3, 28.3, 27.8, 26, 16, 31),
            (1397, US_CUSTOMARY_SYSTEM, 77.8, 78, 77, 73, 62, 86),
        ):
            with self.subTest(profile=profile):
                self.hass.config.units = units
                config = PLATFORM_SCHEMA({
                    "platform": "smartir",
                    "name": f"Test AC {profile}",
                    "device_code": profile,
                    "controller_data": "remote.test",
                    "temperature_sensor": f"sensor.temperature_{profile}",
                })
                profile_path = Path(__file__).resolve().parents[1] / f"codes/climate/{profile}.json"
                data = json.loads(profile_path.read_text())
                # Distinct fixture payloads catch selection of the wrong temperature or mode.
                data["commands"]["cool"][data["fanModes"][0]][str(target)] = "target-code"
                data["commands"]["cool"][data["fanModes"][0]][str(minimum)] = "minimum-code"
                data["commands"]["cool"][data["fanModes"][0]][str(maximum)] = "maximum-code"
                data["commands"]["off"] = "off-code"
                self.hass.states.async_set(config["temperature_sensor"], str(measured))
                entity = SmartIRClimate(self.hass, config, data)
                await component.async_add_entities([entity])
                self.assertIsNotNone(entity.entity_id)
                self.addAsyncCleanup(entity.async_remove)

                state = self.hass.states.get(entity.entity_id)
                self.assertEqual(state.state, "off")
                self.assertEqual(state.attributes["temperature_unit"], units.temperature_unit)
                self.assertEqual(state.attributes["current_temperature"], displayed)
                self.assertEqual(state.attributes["min_temp"], minimum)
                self.assertEqual(state.attributes["max_temp"], maximum)
                commands.clear()

                for temperature, expected in (
                    (target, "target-code"),
                    (minimum, "minimum-code"),
                    (maximum, "maximum-code"),
                ):
                    await entity.async_set_temperature(temperature=temperature, hvac_mode="cool")
                    await self.hass.async_block_till_done()
                    state = self.hass.states.get(entity.entity_id)
                    self.assertEqual(state.state, "cool")
                    self.assertEqual(state.attributes["temperature"], temperature)
                    self.assertEqual(commands[-1]["entity_id"], "remote.test")
                    self.assertEqual(commands[-1]["command"], [f"b64:{expected}"])

                before = len(commands)
                for outside in (minimum - 1, maximum + 1):
                    with self.assertLogs("custom_components.smartir.climate", level="WARNING"):
                        await entity.async_set_temperature(temperature=outside)
                await self.hass.async_block_till_done()
                self.assertEqual(len(commands), before)
                self.assertEqual(self.hass.states.get(entity.entity_id).attributes["temperature"], maximum)

                self.hass.states.async_set(config["temperature_sensor"], str(measured - 0.5))
                await self.hass.async_block_till_done()
                self.assertEqual(
                    self.hass.states.get(entity.entity_id).attributes["current_temperature"],
                    updated,
                )
                await entity.async_turn_off()
                await self.hass.async_block_till_done()
                self.assertEqual(commands[-1]["command"], ["b64:off-code"])
                self.assertEqual(self.hass.states.get(entity.entity_id).state, "off")

    async def test_send_off_before_on_only_when_turning_on(self):
        profile_path = Path(__file__).resolve().parents[1] / "codes/climate/1027.json"
        commands = []

        @callback
        def record_command(service):
            commands.extend(service.data["command"])

        self.hass.services.async_register("remote", "send_command", record_command)
        for options, turn_on in (
            ({}, ["b64:cool-code"]),
            ({"send_off_before_on": True}, ["b64:off-code", "b64:cool-code"]),
        ):
            with self.subTest(options=options):
                data = json.loads(profile_path.read_text())
                fan_mode = data["fanModes"][0]
                data["commands"]["off"] = "off-code"
                data["commands"]["cool"][fan_mode]["22"] = "cool-code"
                data["commands"]["cool"][fan_mode]["23"] = "warmer-code"
                data["commands"]["heat"][fan_mode]["23"] = "heat-code"
                config = PLATFORM_SCHEMA({
                    "platform": "smartir",
                    "device_code": 1027,
                    "controller_data": "remote.test",
                    "delay": 0.01,
                    **options,
                })
                entity = SmartIRClimate(self.hass, config, data)
                with patch.object(entity, "async_write_ha_state"):
                    for action, expected in (
                        (lambda: entity.async_set_temperature(temperature=22, hvac_mode="cool"), turn_on),
                        (lambda: entity.async_set_temperature(temperature=23), ["b64:warmer-code"]),
                        (lambda: entity.async_set_hvac_mode("heat"), ["b64:heat-code"]),
                        (entity.async_turn_off, ["b64:off-code"]),
                    ):
                        commands.clear()
                        await action()
                        await self.hass.async_block_till_done()
                        self.assertEqual(commands, expected)
