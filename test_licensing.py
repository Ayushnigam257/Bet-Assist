import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

import licensing
from licensing import (
    DEMO_DURATION,
    LICENSE_DURATION,
    LicenseError,
    activate_from_file,
    create_activation_record,
    format_time_left,
    upgrade_expired_demo,
    validate_activation_passwords,
    validate_activation_record,
)


class LicensingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.iterations_patcher = mock.patch.object(
            licensing, "PASSWORD_ITERATIONS", 10
        )
        self.iterations_patcher.start()
        self.passwords = {
            "admin": "unit-test-admin-password",
            "demo": "unit-test-demo-password",
            "license": "unit-test-license-password",
        }
        hashes = {
            role: licensing._password_verifier(password)
            for role, password in self.passwords.items()
        }
        self.hashes_patcher = mock.patch.object(licensing, "PASSWORD_HASHES", hashes)
        self.hashes_patcher.start()
        self.machine_id = "01234567-89ab-cdef-0123-456789abcdef"
        self.start = datetime(2026, 1, 1, tzinfo=timezone.utc)

    def tearDown(self) -> None:
        self.hashes_patcher.stop()
        self.iterations_patcher.stop()

    def create_record(self, plan: str) -> dict[str, object]:
        return create_activation_record(
            self.passwords["admin"],
            self.passwords[plan],
            self.machine_id,
            activated_at=self.start,
        )

    def test_passwords_select_plan_and_reject_wrong_credentials(self) -> None:
        self.assertEqual(
            validate_activation_passwords(
                self.passwords["admin"], self.passwords["demo"]
            ),
            "demo",
        )
        self.assertEqual(
            validate_activation_passwords(
                self.passwords["admin"], self.passwords["license"]
            ),
            "license",
        )
        with self.assertRaisesRegex(LicenseError, "Admin password"):
            validate_activation_passwords("wrong", self.passwords["demo"])
        with self.assertRaisesRegex(LicenseError, "Demo or License password"):
            validate_activation_passwords(self.passwords["admin"], "wrong")

    def test_demo_and_license_durations_begin_at_activation(self) -> None:
        demo = self.create_record("demo")
        license_record = self.create_record("license")

        self.assertEqual(
            datetime.fromisoformat(str(demo["expires_at"])) - self.start,
            DEMO_DURATION,
        )
        self.assertEqual(
            datetime.fromisoformat(str(license_record["expires_at"])) - self.start,
            LICENSE_DURATION,
        )
        self.assertTrue(demo["demo_used"])
        self.assertFalse(license_record["demo_used"])
        self.assertNotIn("admin_password", demo)
        self.assertNotIn("plan_password", demo)

    def test_wrong_pc_tampered_period_and_expired_activation_are_rejected(self) -> None:
        record = self.create_record("demo")
        with self.assertRaisesRegex(LicenseError, "different PC"):
            validate_activation_record(record, "another-pc")

        tampered = dict(record)
        tampered["expires_at"] = (
            self.start + DEMO_DURATION + timedelta(days=1)
        ).isoformat()
        with self.assertRaisesRegex(LicenseError, "period is invalid"):
            validate_activation_record(tampered, self.machine_id)

        with self.assertRaisesRegex(LicenseError, "expired"):
            validate_activation_record(
                record, self.machine_id, now=self.start + DEMO_DURATION
            )

    def test_remaining_time_rounds_up_to_full_days(self) -> None:
        expires_at = (self.start + timedelta(hours=47)).isoformat()
        self.assertEqual(
            format_time_left(expires_at, now=self.start),
            "Left: 2 days",
        )
        self.assertEqual(
            format_time_left(expires_at, now=self.start + timedelta(hours=24)),
            "Left: 1 day",
        )

    def test_reinstall_preserves_activation_and_expired_license_cannot_renew(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            request = Path(temp_dir) / "activation.json"
            state = Path(temp_dir) / "activation.dat"

            request.write_text(
                json.dumps(
                    {
                        "admin_password": self.passwords["admin"],
                        "plan_password": self.passwords["demo"],
                    }
                ),
                encoding="utf-8",
            )
            with mock.patch(
                "licensing.protect_data", side_effect=lambda data, **_kwargs: data
            ), mock.patch("licensing.unprotect_data", side_effect=lambda data: data):
                first = activate_from_file(
                    request, state, self.machine_id, now=self.start
                )
                reinstalled = activate_from_file(
                    request,
                    state,
                    self.machine_id,
                    now=self.start + timedelta(hours=1),
                )
                self.assertEqual(
                    reinstalled["activated_at"], first["activated_at"]
                )

                with self.assertRaisesRegex(LicenseError, "expired"):
                    activate_from_file(
                        request,
                        state,
                        self.machine_id,
                        now=self.start + DEMO_DURATION,
                    )

                request.write_text(
                    json.dumps(
                        {
                            "admin_password": self.passwords["admin"],
                            "plan_password": self.passwords["license"],
                        }
                    ),
                    encoding="utf-8",
                )
                with self.assertRaisesRegex(LicenseError, "different plan"):
                    activate_from_file(
                        request,
                        state,
                        self.machine_id,
                        now=self.start + timedelta(hours=2),
                    )

    def test_expired_demo_can_be_upgraded_once_with_license_password(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            state = Path(temp_dir) / "activation.dat"
            expired_at = self.start + DEMO_DURATION
            demo = self.create_record("demo")
            state.write_text(json.dumps(demo), encoding="utf-8")
            protect = mock.patch(
                "licensing.protect_data", side_effect=lambda data, **_kwargs: data
            )
            unprotect = mock.patch(
                "licensing.unprotect_data", side_effect=lambda data: data
            )

            with protect, unprotect:
                with self.assertRaisesRegex(LicenseError, "not expired"):
                    upgrade_expired_demo(
                        self.passwords["license"],
                        state,
                        self.machine_id,
                        now=expired_at - timedelta(seconds=1),
                    )
                with self.assertRaisesRegex(LicenseError, "valid License password"):
                    upgrade_expired_demo(
                        "wrong",
                        state,
                        self.machine_id,
                        now=expired_at,
                    )

                upgraded = upgrade_expired_demo(
                    self.passwords["license"],
                    state,
                    self.machine_id,
                    now=expired_at,
                )
                self.assertEqual(upgraded["plan"], "license")
                self.assertTrue(upgraded["demo_used"])
                self.assertEqual(
                    datetime.fromisoformat(str(upgraded["expires_at"]))
                    - expired_at,
                    LICENSE_DURATION,
                )
                validate_activation_record(
                    upgraded, self.machine_id, now=expired_at
                )

                with self.assertRaisesRegex(LicenseError, "Only an expired Demo"):
                    upgrade_expired_demo(
                        self.passwords["license"],
                        state,
                        self.machine_id,
                        now=expired_at + timedelta(seconds=1),
                    )


if __name__ == "__main__":
    unittest.main()
