import argparse
import ctypes
import hashlib
import hmac
import json
import os
import sys
import tempfile
import winreg
from ctypes import wintypes
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any


DEMO_DURATION = timedelta(hours=72)
LICENSE_DURATION = timedelta(days=365)
APP_DATA_NAME = "Bet-Assist"
ACTIVATION_FILENAME = "activation.dat"
PASSWORD_ITERATIONS = 600_000
PASSWORD_SALT = bytes.fromhex("45b11ad3a5d00134571721b187faacd4")
PASSWORD_HASHES = {
    "admin": bytes.fromhex(
        "0782e363dd9010adc75ebaad64fe28b4bdd9958ef9550ea29a0c6995cdc75d43"
    ),
    "demo": bytes.fromhex(
        "707c1a660c84106e146f081bc98c0883ae3153082aad196683e504b6b2ee3a74"
    ),
    "license": bytes.fromhex(
        "f290a74c87bd779275ec5ce1ef5080d0562c36ea06b6067ac44225b67ad6c4ac"
    ),
}


class LicenseError(Exception):
    pass


class ActivationExpiredError(LicenseError):
    def __init__(self, plan: str) -> None:
        super().__init__("This activation has expired.")
        self.plan = plan


def normalize_machine_id(value: str) -> str:
    return value.strip().strip("{}").casefold()


def read_machine_id() -> str:
    try:
        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"SOFTWARE\Microsoft\Cryptography",
            0,
            winreg.KEY_READ | winreg.KEY_WOW64_64KEY,
        ) as key:
            value, _ = winreg.QueryValueEx(key, "MachineGuid")
    except OSError as error:
        raise LicenseError(f"Could not read this PC's Windows ID: {error}") from error
    machine_id = normalize_machine_id(str(value))
    if not machine_id:
        raise LicenseError("This PC does not have a usable Windows ID.")
    return machine_id


def _password_verifier(password: str) -> bytes:
    try:
        password_bytes = password.encode("utf-8")
    except UnicodeEncodeError as error:
        raise LicenseError("The activation password is invalid.") from error
    return hashlib.pbkdf2_hmac(
        "sha256",
        password_bytes,
        PASSWORD_SALT,
        PASSWORD_ITERATIONS,
        dklen=32,
    )


def validate_activation_passwords(admin_password: str, plan_password: str) -> str:
    admin_verifier = _password_verifier(admin_password)
    if not hmac.compare_digest(admin_verifier, PASSWORD_HASHES["admin"]):
        raise LicenseError("Enter the valid Admin password.")

    plan_verifier = _password_verifier(plan_password)
    if hmac.compare_digest(plan_verifier, PASSWORD_HASHES["demo"]):
        return "demo"
    if hmac.compare_digest(plan_verifier, PASSWORD_HASHES["license"]):
        return "license"
    raise LicenseError("Enter a valid Demo or License password.")


def validate_license_password(password: str) -> None:
    verifier = _password_verifier(password)
    if not hmac.compare_digest(verifier, PASSWORD_HASHES["license"]):
        raise LicenseError("Enter the valid License password.")


def parse_utc(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise ValueError("Activation timestamps must include a timezone.")
    return parsed.astimezone(timezone.utc)


def create_activation_record(
    admin_password: str,
    plan_password: str,
    machine_id: str,
    activated_at: datetime | None = None,
) -> dict[str, Any]:
    plan = validate_activation_passwords(admin_password, plan_password)
    normalized_id = normalize_machine_id(machine_id)
    if not normalized_id:
        raise LicenseError("This PC does not have a usable Windows ID.")
    start = activated_at or datetime.now(timezone.utc)
    if start.tzinfo is None:
        raise ValueError("Activation time must include a timezone.")
    start = start.astimezone(timezone.utc)
    duration = DEMO_DURATION if plan == "demo" else LICENSE_DURATION
    return {
        "version": 2,
        "machine_id": normalized_id,
        "plan": plan,
        "demo_used": plan == "demo",
        "activated_at": start.isoformat(),
        "expires_at": (start + duration).isoformat(),
    }


def validate_activation_record(
    record: dict[str, Any],
    machine_id: str,
    now: datetime | None = None,
    allow_expired: bool = False,
) -> dict[str, Any]:
    if record.get("version") != 2:
        raise LicenseError("The activation record has an unsupported version.")
    if record.get("machine_id") != normalize_machine_id(machine_id):
        raise LicenseError("This activation belongs to a different PC.")
    plan = record.get("plan")
    if plan not in {"demo", "license"}:
        raise LicenseError("The activation plan is invalid.")
    demo_used = record.get("demo_used")
    if not isinstance(demo_used, bool) or (plan == "demo" and not demo_used):
        raise LicenseError("The activation record is invalid.")
    try:
        activated_at = parse_utc(str(record["activated_at"]))
        expires_at = parse_utc(str(record["expires_at"]))
    except (KeyError, ValueError) as error:
        raise LicenseError("The activation dates are invalid.") from error
    duration = DEMO_DURATION if plan == "demo" else LICENSE_DURATION
    if expires_at != activated_at + duration:
        raise LicenseError("The activation period is invalid.")
    current_time = now or datetime.now(timezone.utc)
    if current_time.tzinfo is None:
        raise ValueError("Current time must include a timezone.")
    if not allow_expired and current_time.astimezone(timezone.utc) >= expires_at:
        raise ActivationExpiredError(plan)
    return record


def format_time_left(expires_at: str, now: datetime | None = None) -> str:
    end = parse_utc(expires_at)
    current_time = now or datetime.now(timezone.utc)
    seconds_left = (end - current_time.astimezone(timezone.utc)).total_seconds()
    days_left = max(0, int((seconds_left + 86_399) // 86_400))
    return f"Left: {days_left} day{'s' if days_left != 1 else ''}"


def activation_state_path() -> Path:
    program_data = os.environ.get("PROGRAMDATA")
    if not program_data:
        raise LicenseError("Windows ProgramData is not available.")
    return Path(program_data) / APP_DATA_NAME / ACTIVATION_FILENAME


class _DataBlob(ctypes.Structure):
    _fields_ = [
        ("cbData", wintypes.DWORD),
        ("pbData", ctypes.POINTER(ctypes.c_ubyte)),
    ]


def _dpapi_transform(data: bytes, protect: bool, machine_scope: bool) -> bytes:
    if os.name != "nt":
        raise LicenseError("Activation storage requires Windows DPAPI.")
    buffer = ctypes.create_string_buffer(data)
    source = _DataBlob(
        len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_ubyte))
    )
    destination = _DataBlob()
    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    function = crypt32.CryptProtectData if protect else crypt32.CryptUnprotectData
    function.argtypes = [
        ctypes.POINTER(_DataBlob),
        wintypes.LPCWSTR,
        ctypes.POINTER(_DataBlob),
        ctypes.c_void_p,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(_DataBlob),
    ]
    function.restype = wintypes.BOOL
    flags = 0x1 | (0x4 if protect and machine_scope else 0)
    if not function(
        ctypes.byref(source),
        None,
        None,
        None,
        None,
        flags,
        ctypes.byref(destination),
    ):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return ctypes.string_at(destination.pbData, destination.cbData)
    finally:
        ctypes.WinDLL("kernel32", use_last_error=True).LocalFree(
            ctypes.cast(destination.pbData, ctypes.c_void_p)
        )


def protect_data(data: bytes, machine_scope: bool = False) -> bytes:
    return _dpapi_transform(data, protect=True, machine_scope=machine_scope)


def unprotect_data(data: bytes) -> bytes:
    return _dpapi_transform(data, protect=False, machine_scope=False)


def read_activation_file(path: str | Path) -> dict[str, str]:
    try:
        values = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise LicenseError(f"Could not read the activation request: {error}") from error
    if not isinstance(values, dict):
        raise LicenseError("The activation request is invalid.")
    admin_password = values.get("admin_password")
    plan_password = values.get("plan_password")
    if not isinstance(admin_password, str) or not isinstance(plan_password, str):
        raise LicenseError("The activation request is invalid.")
    return {
        "admin_password": admin_password,
        "plan_password": plan_password,
    }


def _read_stored_record(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        record = json.loads(unprotect_data(path.read_bytes()))
    except (OSError, json.JSONDecodeError, ValueError) as error:
        raise LicenseError(f"The activation record cannot be read: {error}") from error
    if not isinstance(record, dict):
        raise LicenseError("The activation record is invalid.")
    return record


def validate_activation_file(
    path: str | Path,
    machine_id: str | None = None,
    state_path: str | Path | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    values = read_activation_file(path)
    machine = machine_id or read_machine_id()
    plan = validate_activation_passwords(
        values["admin_password"], values["plan_password"]
    )
    state = Path(state_path) if state_path is not None else activation_state_path()
    previous = _read_stored_record(state)
    if previous is not None:
        valid_record = validate_activation_record(previous, machine, now)
        if valid_record["plan"] != plan:
            raise LicenseError(
                "This PC is already activated with a different plan; activation cannot be changed."
            )
        return valid_record
    return create_activation_record(
        values["admin_password"],
        values["plan_password"],
        machine,
        activated_at=now,
    )


def activate_from_file(
    activation_file: str | Path,
    state_path: str | Path | None = None,
    machine_id: str | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    machine = machine_id or read_machine_id()
    path = Path(state_path) if state_path is not None else activation_state_path()
    record = validate_activation_file(
        activation_file,
        machine_id=machine,
        state_path=path,
        now=now,
    )
    if path.exists():
        return record
    _write_activation_record(path, record)
    return record


def _write_activation_record(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    encrypted = protect_data(
        json.dumps(record, sort_keys=True, separators=(",", ":")).encode("utf-8"),
        machine_scope=True,
    )
    handle, temporary_name = tempfile.mkstemp(
        prefix=f".{ACTIVATION_FILENAME}.", dir=path.parent
    )
    try:
        with os.fdopen(handle, "wb") as file:
            file.write(encrypted)
        os.replace(temporary_name, path)
    except OSError:
        try:
            os.unlink(temporary_name)
        except OSError:
            pass
        raise


def upgrade_expired_demo(
    license_password: str,
    state_path: str | Path | None = None,
    machine_id: str | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    path = Path(state_path) if state_path is not None else activation_state_path()
    machine = machine_id or read_machine_id()
    record = _read_stored_record(path)
    if record is None:
        raise LicenseError("No activation was found.")
    current_time = now or datetime.now(timezone.utc)
    if current_time.tzinfo is None:
        raise ValueError("Current time must include a timezone.")
    validate_activation_record(
        record, machine, now=current_time, allow_expired=True
    )
    if record["plan"] != "demo":
        raise LicenseError("Only an expired Demo activation can be upgraded.")
    if current_time.astimezone(timezone.utc) < parse_utc(record["expires_at"]):
        raise LicenseError("The Demo activation has not expired yet.")
    validate_license_password(license_password)

    activated_at = current_time.astimezone(timezone.utc)
    upgraded_record = {
        "version": 2,
        "machine_id": record["machine_id"],
        "plan": "license",
        "demo_used": True,
        "activated_at": activated_at.isoformat(),
        "expires_at": (activated_at + LICENSE_DURATION).isoformat(),
    }
    _write_activation_record(path, upgraded_record)
    return upgraded_record


def load_activation(
    state_path: str | Path | None = None,
    machine_id: str | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    path = Path(state_path) if state_path is not None else activation_state_path()
    record = _read_stored_record(path)
    if record is None:
        raise LicenseError("No activation was found. Install using the setup file.")
    return validate_activation_record(
        record,
        machine_id or read_machine_id(),
        now,
    )


def _main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "action",
        choices=("machine-id", "validate-activation-file", "activate-file"),
    )
    parser.add_argument("path", nargs="?")
    arguments = parser.parse_args()
    try:
        if arguments.action == "machine-id":
            print(read_machine_id())
            return 0
        if not arguments.path:
            raise LicenseError("An activation file is required.")
        if arguments.action == "validate-activation-file":
            validate_activation_file(arguments.path)
        else:
            activate_from_file(arguments.path)
    except (LicenseError, OSError) as error:
        print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
