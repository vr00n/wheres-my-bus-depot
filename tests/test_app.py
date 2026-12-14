import unittest
from pathlib import Path
from unittest.mock import patch

import mygeotab
import streamlit as st
from streamlit.testing.v1 import AppTest
from streamlit_js_eval import get_geolocation


APP = Path(__file__).resolve().parents[1] / "app.py"
INSIDE = {"latitude": 40.728, "longitude": -73.940}
OUTSIDE = {"latitude": 40.750, "longitude": -73.990}


class DepotAppTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(st.cache_data.clear)
        self.app = AppTest.from_file(str(APP), default_timeout=15)
        self.geo = self.enterContext(patch("streamlit_js_eval.get_geolocation"))
        self.geo.return_value = {"coords": INSIDE}
        self.api = self.enterContext(patch("mygeotab.API"))
        self.map = self.enterContext(patch("streamlit_folium.folium_static"))

    def lookup(self):
        self.app.run()
        self.app.text_input[0].set_value("1234")
        self.app.button[0].click().run()
        self.assertFalse(self.app.exception)

    def configure_lookup(self, devices, statuses):
        self.app.secrets["geotab_username"] = "test-user"
        self.app.secrets["geotab_password"] = "test-password"
        self.app.secrets["mapbox_token"] = "test-token"
        self.api.return_value.get.side_effect = lambda entity, **kwargs: {
            "Device": devices,
            "DeviceStatusInfo": statuses,
        }[entity]

    def test_real_component_starts_without_secrets_or_location(self):
        self.geo.side_effect = get_geolocation
        self.app.run()
        self.assertFalse(self.app.exception)
        self.assertIn("Waiting for your location", self.app.info[0].value)
        self.assertFalse(self.app.button)
        self.api.assert_not_called()

    def test_location_errors_and_incomplete_coordinates_keep_lookup_hidden(self):
        for result in ({"error": {"code": 1}}, {"coords": {"latitude": 40.728}}):
            with self.subTest(result=result):
                self.geo.return_value = result
                self.app.run()
                self.assertFalse(self.app.exception)
                self.assertIn("Enable location access", self.app.warning[0].value)
                self.assertFalse(self.app.button)
        self.api.assert_not_called()

    def test_leaving_a_depot_removes_lookup_on_rerun(self):
        self.app.run()
        self.assertEqual(self.app.header[0].value, "You are in the Greenpoint area")
        self.assertTrue(self.app.button)
        self.geo.return_value = {"coords": OUTSIDE}
        self.app.run()
        self.assertFalse(self.app.exception)
        self.assertFalse(self.app.button)
        self.assertIn("not within", self.app.warning[0].value)
        self.api.assert_not_called()

    def test_missing_configuration_is_reported_at_lookup(self):
        self.app.secrets["geotab_username"] = ""
        self.lookup()
        self.assertIn("not configured", self.app.error[0].value)
        self.api.assert_not_called()

    def test_empty_fleet_has_no_match(self):
        self.configure_lookup([], [])
        self.lookup()
        self.assertIn("No Geotab ID found", self.app.error[0].value)

    def test_authentication_failure_during_device_list_is_reported(self):
        self.configure_lookup([], [])
        self.api.return_value.get.side_effect = mygeotab.exceptions.AuthenticationException(
            "test-user", "test-database", "test-server"
        )
        self.lookup()
        self.assertIn("authentication failed", self.app.error[0].value)
        self.assertNotIn("test-user", self.app.error[0].value)

    def test_bus_inside_depot_is_mapped(self):
        self.configure_lookup([{"name": "NT1234", "id": "test-device"}], [INSIDE])
        self.lookup()
        self.assertFalse(self.app.error)
        self.api.return_value.get.assert_called_with(
            "DeviceStatusInfo", search={"deviceSearch": {"id": "test-device"}}
        )
        self.map.assert_called_once()

    def test_bus_outside_depot_is_not_mapped_or_disclosed(self):
        self.configure_lookup([{"name": "NT1234", "id": "test-device"}], [OUTSIDE])
        self.lookup()
        self.assertIn("not currently inside a depot", self.app.error[0].value)
        self.assertFalse(self.app.markdown)
        self.map.assert_not_called()
