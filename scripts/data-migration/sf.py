"""Thin wrappers around the Salesforce CLI and REST API.

Only stdlib (subprocess + urllib) is used so the migration scripts can run
on any machine that already has the ``sf`` CLI installed.
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Iterable


_CRED_CACHE: dict[str, tuple[str, str]] = {}


def get_credentials(org: str) -> tuple[str, str]:
    """Return ``(access_token, instance_url)`` for the org alias/username."""
    if org in _CRED_CACHE:
        return _CRED_CACHE[org]
    res = subprocess.run(
        ["sf", "org", "display", "--target-org", org, "--json"],
        capture_output=True,
        text=True,
        timeout=30,
    )
    if res.returncode != 0:
        raise RuntimeError(f"sf org display failed for {org}: {res.stderr}")
    data = json.loads(res.stdout)["result"]
    pair = (data["accessToken"], data["instanceUrl"])
    _CRED_CACHE[org] = pair
    return pair


def soql(org: str, query: str, *, all_rows: bool = False) -> list[dict[str, Any]]:
    """Run a SOQL query, paginating through ``nextRecordsUrl`` automatically."""
    token, instance = get_credentials(org)
    url = (
        f"{instance}/services/data/v60.0/"
        f"{'queryAll' if all_rows else 'query'}?q={urllib.parse.quote(query)}"
    )
    records: list[dict[str, Any]] = []
    while url:
        body = _http("GET", url, token)
        records.extend(body.get("records", []))
        next_url = body.get("nextRecordsUrl")
        url = (instance + next_url) if next_url else None
    # Salesforce attaches `attributes` to each record; drop it for cleanliness.
    for r in records:
        r.pop("attributes", None)
    return records


def composite_create(
    org: str,
    sobject: str,
    rows: list[dict[str, Any]],
    *,
    all_or_none: bool = False,
) -> list[dict[str, Any]]:
    """Create records in batches of 200 using the Composite SObject Collections API.

    Returns a list of result dicts in the same order as ``rows``::

        [{"id": "001...", "success": true, "errors": []}, ...]
    """
    if not rows:
        return []
    token, instance = get_credentials(org)
    url = f"{instance}/services/data/v60.0/composite/sobjects"
    out: list[dict[str, Any]] = []
    for i in range(0, len(rows), 200):
        batch = rows[i : i + 200]
        payload = {
            "allOrNone": all_or_none,
            "records": [{**r, "attributes": {"type": sobject}} for r in batch],
        }
        out.extend(_http("POST", url, token, payload))
    return out


def http_patch(org: str, path: str, payload: dict[str, Any]) -> dict[str, Any]:
    """PATCH against ``{instance}/{path}``. ``path`` must start with /services/data..."""
    token, instance = get_credentials(org)
    return _http("PATCH", instance + path, token, payload)


def _http(method: str, url: str, token: str, payload: Any | None = None) -> Any:
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    last_err: Exception | None = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                txt = resp.read().decode()
                return json.loads(txt) if txt else {}
        except urllib.error.HTTPError as e:
            body = e.read().decode(errors="replace")
            last_err = RuntimeError(f"HTTP {e.code} {method} {url}: {body[:500]}")
            # Retry only on transient server errors
            if e.code in (502, 503, 504):
                time.sleep(1.5 * (attempt + 1))
                continue
            raise last_err
        except (urllib.error.URLError, TimeoutError) as e:
            last_err = e
            time.sleep(1.5 * (attempt + 1))
    raise last_err  # type: ignore[misc]


def chunks(seq: list, size: int) -> Iterable[list]:
    for i in range(0, len(seq), size):
        yield seq[i : i + size]
