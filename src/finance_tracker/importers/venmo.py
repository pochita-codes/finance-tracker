"""
importers/venmo.py — parse a Venmo statement CSV. No prompting, no Excel here.

Venmo exports times in UTC; they are converted to US Central time so late-night
purchases land on the right day and month.
"""

import csv
from dataclasses import dataclass
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

LOCAL_TZ = ZoneInfo("America/Chicago")

PURCHASE_TYPES = {"venmo card transaction", "merchant transaction"}


@dataclass
class VenmoRow:
    id: str
    when: datetime        # naive, US Central
    type: str
    note: str
    from_: str
    to: str
    amount: float         # signed: negative = money out


def parse_amount(raw):
    s = str(raw).strip()
    if not s:
        raise ValueError("empty amount")
    negative = s.startswith("-")
    cleaned = s.replace("$", "").replace(",", "").replace("+", "") \
               .replace("-", "").replace(" ", "")
    value = float(cleaned)
    return -value if negative else value


def parse_when(raw):
    utc = datetime.fromisoformat(raw.strip()).replace(tzinfo=timezone.utc)
    return utc.astimezone(LOCAL_TZ).replace(tzinfo=None, microsecond=0)


def parse_venmo_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))

    header_idx = next(
        (i for i, r in enumerate(rows) if "ID" in r and "Datetime" in r), None
    )
    if header_idx is None:
        raise ValueError("This doesn't look like a Venmo statement "
                         "(no ID/Datetime header row found).")
    header = rows[header_idx]
    col = {name.strip(): i for i, name in enumerate(header)}

    out = []
    for r in rows[header_idx + 1:]:
        r = r + [""] * (len(header) - len(r))
        rid = r[col["ID"]].strip()
        stamp = r[col["Datetime"]].strip()
        if not rid or not stamp:          # balance row / disclaimer
            continue
        try:
            out.append(VenmoRow(
                id=rid,
                when=parse_when(stamp),
                type=r[col["Type"]].strip(),
                note=r[col["Note"]].strip(),
                from_=r[col["From"]].strip(),
                to=r[col["To"]].strip(),
                amount=parse_amount(r[col["Amount (total)"]]),
            ))
        except (ValueError, KeyError) as e:
            raise ValueError(f"Couldn't read Venmo row {rid}: {e}") from e
    return out


def classify(row):
    """'purchase' (card/merchant), 'transfer' (moving your own money),
    or 'person' (anything else, e.g. payments to/from friends — asked about)."""
    t = row.type.lower()
    if t in PURCHASE_TYPES:
        return "purchase"
    if "transfer" in t or "add funds" in t or "cash out" in t:
        return "transfer"
    return "person"
