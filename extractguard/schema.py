"""The two output schemas and a small validator for the JSON Schema subset they use.

Each error is a dict {"field", "code", "message"}; the repair loop reacts to the codes.
"""
import re

CURRENCIES = ["MYR", "USD", "EUR", "GBP", "SGD", "INR"]
CATEGORIES = ["delivery", "damaged", "billing", "account", "other"]
ACTIONS = ["refund", "replacement", "cancel", "information", "none"]
URGENCY = ["low", "normal", "high"]

DATE = {"type": "string", "format": "date"}
MONEY = {"type": "number", "minimum": 0}

INVOICE_SCHEMA = {
    "title": "invoice",
    "type": "object",
    "required": ["invoice_number", "invoice_date", "due_date", "vendor_name", "bill_to_email",
                 "currency", "subtotal", "tax", "total"],
    "properties": {
        "invoice_number": {"type": "string", "pattern": "^[A-Z0-9][A-Z0-9/-]{2,19}$"},
        "invoice_date": DATE,
        "due_date": DATE,
        "vendor_name": {"type": "string", "minLength": 2},
        "bill_to_email": {"type": "string", "format": "email"},
        "currency": {"type": "string", "enum": CURRENCIES},
        "subtotal": MONEY,
        "tax": MONEY,
        "total": MONEY,
    },
    "additionalProperties": False,
}

SUPPORT_SCHEMA = {
    "title": "support_email",
    "type": "object",
    "required": ["customer_name", "customer_email", "order_id", "category", "requested_action", "urgency"],
    "properties": {
        "customer_name": {"type": "string", "minLength": 2},
        "customer_email": {"type": "string", "format": "email"},
        "order_id": {"type": ["string", "null"], "pattern": "^ORD-[0-9]{6}$"},
        "category": {"type": "string", "enum": CATEGORIES},
        "requested_action": {"type": "string", "enum": ACTIONS},
        "urgency": {"type": "string", "enum": URGENCY},
    },
    "additionalProperties": False,
}

SCHEMAS = {"invoice": INVOICE_SCHEMA, "support_email": SUPPORT_SCHEMA}

FORMATS = {
    "date": re.compile(r"^\d{4}-\d{2}-\d{2}$"),
    "email": re.compile(r"^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$"),
}


def _type_ok(v, t):
    if t == "string":
        return isinstance(v, str)
    if t == "number":
        return isinstance(v, (int, float)) and not isinstance(v, bool)
    if t == "null":
        return v is None
    return False


def validate(obj, schema):
    """Check obj against schema. Returns a list of errors (empty list = valid)."""
    errors = []

    def err(field, code, message):
        errors.append({"field": field, "code": code, "message": message})

    for k in obj:
        if k not in schema["properties"] and schema.get("additionalProperties") is False:
            err(k, "extra", "unexpected field")
    for k in schema["required"]:
        spec = schema["properties"][k]
        types = spec["type"] if isinstance(spec["type"], list) else [spec["type"]]
        v = obj.get(k)
        if k not in obj or (v is None and "null" not in types):
            err(k, "missing", "required field is missing")
            continue
        if not any(_type_ok(v, t) for t in types):
            err(k, "type", "expected " + " or ".join(types))
            continue
        if v is None:
            continue
        if "enum" in spec and v not in spec["enum"]:
            err(k, "enum", "not one of " + ", ".join(spec["enum"]))
        if "pattern" in spec and not re.search(spec["pattern"], v):
            err(k, "pattern", "does not match " + spec["pattern"])
        if "format" in spec and not FORMATS[spec["format"]].search(v):
            err(k, "format", "not a valid " + spec["format"])
        if spec.get("format") == "date" and FORMATS["date"].search(v):
            from .parse import valid_ymd
            if not valid_ymd(int(v[0:4]), int(v[5:7]), int(v[8:10])):
                err(k, "format", "not a real calendar date")
        if "minLength" in spec and len(v.strip()) < spec["minLength"]:
            err(k, "minLength", "too short")
        if "minimum" in spec and v < spec["minimum"]:
            err(k, "minimum", "below " + str(spec["minimum"]))
    return errors


def business_rules(obj, kind):
    """Checks JSON Schema cannot express: totals must add up and the due date cannot precede the issue date."""
    errors = []
    if kind == "invoice":
        s, t, tot = obj.get("subtotal"), obj.get("tax"), obj.get("total")
        if all(_type_ok(x, "number") for x in (s, t, tot)) and abs(s + t - tot) > 0.011:
            errors.append({"field": "total", "code": "sum", "message": "subtotal + tax != total"})
        a, b = obj.get("invoice_date"), obj.get("due_date")
        if isinstance(a, str) and isinstance(b, str) and FORMATS["date"].search(a) and FORMATS["date"].search(b) and b < a:
            errors.append({"field": "due_date", "code": "order", "message": "due date is before invoice date"})
    return errors


def check(obj, kind):
    return validate(obj, SCHEMAS[kind]) + business_rules(obj, kind)
