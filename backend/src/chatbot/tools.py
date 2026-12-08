from dataclasses import dataclass

from langchain.tools import ToolRuntime, tool

from src.admin.casdoor import org_sdk
from src.db import get_pool


@dataclass
class ChatContext:
    """Set by the server from the verified login token, never by the model."""

    owner: str
    name: str


@tool
def get_database_schema() -> str:
    """Return the tables and columns (name, type, nullability) of the application database."""
    with get_pool().connection() as conn:
        rows = conn.execute(
            "SELECT table_name, column_name, data_type, is_nullable "
            "FROM information_schema.columns WHERE table_schema = 'public' "
            "ORDER BY table_name, ordinal_position"
        ).fetchall()
    tables: dict[str, list[str]] = {}
    for r in rows:
        tables.setdefault(r["table_name"], []).append(
            f"  {r['column_name']} {r['data_type']}"
            f"{'' if r['is_nullable'] == 'YES' else ' NOT NULL'}"
        )
    return "\n".join(f"{t}\n" + "\n".join(cols) for t, cols in tables.items())


@tool
def get_my_profile(runtime: ToolRuntime[ChatContext]) -> dict:
    """Return the profile (name, display name, email, roles) of the user currently chatting."""
    # No arguments on purpose: the model can't ask for anyone else's profile.
    ctx = runtime.context
    s = org_sdk(ctx.owner)
    u = s.get_user(ctx.name)
    # Whitelist: the Casdoor user object also holds password hash, tokens, MFA secrets.
    return {
        "name": u.name,
        "displayName": u.displayName,
        "email": u.email,
        "roles": [r.name for r in s.get_user_roles(ctx.name)],
    }


def _hit(q: str, *fields) -> bool:
    return any(f and q in str(f).lower() for f in fields)


def _tree(q: str, locs: list[dict], devs: list[dict], sens: list[dict]) -> list[dict]:
    out = []
    for loc in locs:
        loc_hit = _hit(q, loc["location_name"], loc["address"])
        devices = []
        for dev in devs:
            if dev["location_id"] != loc["location_id"]:
                continue
            dev_hit = loc_hit or _hit(q, dev["device_name"], dev["serial_no"], dev["device_type"])
            sensors = [
                {
                    "sensor_name": s["sensor_name"],
                    "sensor_type": s["sensor_type"],
                    "unit": s["unit"],
                }
                for s in sens
                if s["device_id"] == dev["device_id"]
                and (dev_hit or _hit(q, s["sensor_name"], s["sensor_type"], s["unit"]))
            ]
            if dev_hit or sensors:
                devices.append(
                    {
                        "device_name": dev["device_name"],
                        "serial_no": dev["serial_no"],
                        "device_type": dev["device_type"],
                        "sensors": sensors,
                    }
                )
        if loc_hit or devices:
            out.append(
                {
                    "location_name": loc["location_name"],
                    "address": loc["address"],
                    "devices": devices,
                }
            )
    return out


@tool
def search_inventory(query: str, runtime: ToolRuntime[ChatContext]) -> list[dict] | str:
    """Search this company's active locations, devices and sensors.

    Matches the query, case-insensitively, against names, addresses, serial numbers,
    types and units.
    Leave the query empty to list everything (for "list all" and "how many" questions).
    Returns a tree of locations, each with its devices and their sensors.
    Inactive items are left out.
    An empty list means nothing matches: say so, do not retry with broader or guessed terms.
    """
    q = query.strip().lower()  # "" matches every row in _hit, so a blank query lists everything
    with get_pool().connection() as conn:
        company = conn.execute(
            "SELECT company_id FROM company WHERE casdoor_org = %(org)s",
            {"org": runtime.context.owner},
        ).fetchone()
        if not company:
            return "No company for this org"
        params = {"cid": company["company_id"]}
        # Only the fields _tree copies out reach the model: no ids, timestamps or status.
        locs = conn.execute(
            "SELECT * FROM location WHERE company_id = %(cid)s AND status = 'active' "
            "ORDER BY location_id",
            params,
        ).fetchall()
        devs = conn.execute(
            "SELECT d.* FROM device d JOIN location l ON l.location_id = d.location_id "
            "WHERE l.company_id = %(cid)s AND d.status = 'active' ORDER BY d.device_id",
            params,
        ).fetchall()
        sens = conn.execute(
            "SELECT s.* FROM sensor s JOIN device d ON d.device_id = s.device_id "
            "JOIN location l ON l.location_id = d.location_id "
            "WHERE l.company_id = %(cid)s AND s.status = 'active' ORDER BY s.sensor_id",
            params,
        ).fetchall()
    return _tree(q, locs, devs, sens)
