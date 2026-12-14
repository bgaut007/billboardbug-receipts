#!/usr/bin/env python3
# Copyright 2026 Vértice Criativo, Lda. Licensed under the Apache License, Version 2.0
# (https://www.apache.org/licenses/LICENSE-2.0). Format 1.0.0, frozen 26 Oct 2026.
"""Billboardbug sandbox: personal/device location commitment checker, format 1.0.0.

Needs only `pip install rfc8785==0.1.4`.

  python3 check_commitment.py --self-test
      Runs every vector in vectors.json against expectations written by hand from SPEC.md.
      Exit 0 only if the corpus is non-empty and every vector matches.

  python3 check_commitment.py verify --expected sha256:<64 hex> DISCLOSURE.json
      --expected is the commitment taken from AUTHENTICATED receipt evidence (a signed receipt you verified).
      If the disclosure file also carries a "commitment", it must equal --expected.
      Prints one JSON line. Exit: 0 CONTENT_BOUND · 1 CONTENT_COMMITMENT_MISMATCH · 2 refused · 3 usage or I/O error.

Check order (first failure wins; see SPEC.md):
  1 input admission (JSON text)    INPUT_REJECTED
  2 disclosure shape               DISCLOSURE_MALFORMED
  3 selection: domain, version     DISCLOSURE_WRONG_DOMAIN, DISCLOSURE_UNSUPPORTED_VERSION
  4 values shape                   DISCLOSURE_MALFORMED
  5 value types                    VALUE_TYPE_INVALID
  6 value ranges and null rules    VALUE_OUT_OF_RANGE
  7 blinding                       BLINDING_MALFORMED
  8 commitment reference           COMMITMENT_MALFORMED, COMMITMENT_DISAGREES
  9 canonicalisation (defensive)   CANONICALIZATION_REFUSED
 10 hash                           CONTENT_BOUND | CONTENT_COMMITMENT_MISMATCH
 any unexpected checker error      VERIFIER_INTERNAL_ERROR (exit 3; fail closed, never a pass)
"""
import hashlib, json, pathlib, re, secrets, sys
from decimal import Decimal, InvalidOperation
import rfc8785

DOMAIN = "billboardbug.observer-location"
ISSUE_VERSION = "1.0.0"                     # what new commitments are minted with (separate from what is accepted)
ACCEPTED_VERSIONS = ("1.0.0",)              # what this verifier interprets; historical versions are listed in SPEC.md
CONTENT_KEYS = {"domain", "schemaVersion", "blinding", "values"}
VALUE_KEYS = {"latE7", "lngE7", "altitudeCm", "altitudeReference", "horizontalAccuracyCm", "crs"}
ALTITUDE_REFERENCES = ("WGS84-ellipsoid", "EGM2008-geoid")
LAT_MAX, LNG_MAX = 900_000_000, 1_800_000_000
ALT_MIN, ALT_MAX = -50_000, 1_000_000       # cm: -500 m .. 10,000 m
ACC_MIN, ACC_MAX = 1, 10_000_000            # cm: 1 cm .. 100 km
SAFE_INT = 2**53 - 1
MAX_INPUT_BYTES = 65_536
HEX64 = re.compile(r"[0-9a-f]{64}")
COMMITMENT = re.compile(r"sha256:[0-9a-f]{64}")
# Observer input: optional '-', integer part "0" or 1-3 digits without a leading zero, optional '.' and 1-7 digits.
DECIMAL = re.compile(r"-?(0|[1-9][0-9]{0,2})(\.[0-9]{1,7})?")

REFUSALS = ("INPUT_REJECTED", "DISCLOSURE_MALFORMED", "DISCLOSURE_WRONG_DOMAIN", "DISCLOSURE_UNSUPPORTED_VERSION",
            "VALUE_TYPE_INVALID", "VALUE_OUT_OF_RANGE", "BLINDING_MALFORMED", "COMMITMENT_MALFORMED",
            "COMMITMENT_DISAGREES", "CANONICALIZATION_REFUSED")


class Refused(Exception):
    def __init__(self, code, detail=""):
        super().__init__(code); self.code, self.detail = code, detail


# ---------- input admission: strict JSON ----------
def _no_dupes(pairs):
    keys = [k for k, _ in pairs]
    if len(keys) != len(set(keys)): raise Refused("INPUT_REJECTED", "duplicate key")
    return dict(pairs)

def _no_float(tok): raise Refused("VALUE_TYPE_INVALID", f"non-integer number {tok!r}")
def _no_const(tok): raise Refused("INPUT_REJECTED", f"non-standard number {tok}")

def parse_strict(text):
    """JSON text -> object. Refuses duplicate keys, NaN/Infinity, any non-integer number token, oversized input."""
    if not isinstance(text, (str, bytes)): raise Refused("INPUT_REJECTED", "not text")
    raw = text.encode() if isinstance(text, str) else text
    if len(raw) > MAX_INPUT_BYTES: raise Refused("INPUT_REJECTED", f"larger than {MAX_INPUT_BYTES} bytes")
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=_no_dupes, parse_float=_no_float, parse_constant=_no_const)
    except Refused: raise
    except (ValueError, UnicodeDecodeError) as e: raise Refused("INPUT_REJECTED", f"not valid JSON: {type(e).__name__}")


# ---------- value rules (one schema for issuing and verifying) ----------
def _is_int(v): return type(v) is int          # excludes bool (bool is a subclass of int)

def check_values(values):
    """Raise Refused unless `values` is a well-formed observer location. Same rules for issuer and verifier."""
    if not isinstance(values, dict) or set(values) != VALUE_KEYS: raise Refused("DISCLOSURE_MALFORMED", "values keys")
    for k in ("latE7", "lngE7"):
        if not _is_int(values[k]): raise Refused("VALUE_TYPE_INVALID", k)
    for k in ("altitudeCm", "horizontalAccuracyCm"):
        if values[k] is not None and not _is_int(values[k]): raise Refused("VALUE_TYPE_INVALID", k)
    if values["altitudeReference"] is not None and not isinstance(values["altitudeReference"], str):
        raise Refused("VALUE_TYPE_INVALID", "altitudeReference")
    if not isinstance(values["crs"], str): raise Refused("VALUE_TYPE_INVALID", "crs")
    if values["crs"] != "EPSG:4326": raise Refused("VALUE_OUT_OF_RANGE", "crs must be exactly EPSG:4326")
    if not -LAT_MAX <= values["latE7"] <= LAT_MAX: raise Refused("VALUE_OUT_OF_RANGE", "latE7")
    if not -LNG_MAX <= values["lngE7"] <= LNG_MAX: raise Refused("VALUE_OUT_OF_RANGE", "lngE7")
    alt, ref = values["altitudeCm"], values["altitudeReference"]
    if (alt is None) != (ref is None): raise Refused("VALUE_OUT_OF_RANGE", "altitudeCm and altitudeReference: both null or both set")
    if alt is not None and not ALT_MIN <= alt <= ALT_MAX: raise Refused("VALUE_OUT_OF_RANGE", "altitudeCm")
    if ref is not None and ref not in ALTITUDE_REFERENCES: raise Refused("VALUE_OUT_OF_RANGE", "altitudeReference")
    acc = values["horizontalAccuracyCm"]
    if acc is not None and not ACC_MIN <= acc <= ACC_MAX: raise Refused("VALUE_OUT_OF_RANGE", "horizontalAccuracyCm")


def canonical(x) -> bytes:
    try: return rfc8785.dumps(x)
    except Exception as e: raise Refused("CANONICALIZATION_REFUSED", type(e).__name__)

def commit(content) -> str:
    return "sha256:" + hashlib.sha256(canonical(content)).hexdigest()


# ---------- conversion (observer input) ----------
def to_e7(s, limit):
    """Strict decimal STRING -> integer 1e-7 degrees. No float, no rounding, no leading zeros, no exponent, no '+'.
    '-0' and '-0.0' are accepted and map to 0 (documented); the original string is kept by the caller."""
    if not isinstance(s, str) or not DECIMAL.fullmatch(s): raise Refused("VALUE_TYPE_INVALID", f"coordinate spelling {s!r}")
    neg = s.startswith("-"); whole, _, frac = s.lstrip("-").partition(".")
    v = int(whole) * 10**7 + int((frac + "0000000")[:7]); v = -v if neg else v
    if abs(v) > limit * 10**7: raise Refused("VALUE_OUT_OF_RANGE", f"coordinate {s!r}")
    return v

def api_decimal_to_e7(token):
    """Placement readback (proposed, not built): an API JSON number TOKEN (exact text, never a float) -> E7 integer.
    Accepts exponent notation and trailing zeros if the value is exactly representable in 1e-7 units; otherwise refuses
    rather than rounding, because extra precision is a fact to record, not to discard."""
    try: d = Decimal(token)
    except (InvalidOperation, TypeError): raise Refused("VALUE_TYPE_INVALID", f"not a decimal token {token!r}")
    if not d.is_finite(): raise Refused("INPUT_REJECTED", "non-finite")
    q = d * 10**7
    if q != q.to_integral_value(): raise Refused("VALUE_OUT_OF_RANGE", f"more precision than 1e-7: {token}")
    return int(q)


def observer_values(lat, lng, altitude_cm=None, altitude_reference=None, accuracy_cm=None):
    """Issuer side: decimal strings in, validated values out. Also returns the original strings to keep alongside."""
    v = {"latE7": to_e7(lat, 90), "lngE7": to_e7(lng, 180), "altitudeCm": altitude_cm,
         "altitudeReference": altitude_reference, "horizontalAccuracyCm": accuracy_cm, "crs": "EPSG:4326"}
    check_values(v)
    return v, {"lat": lat, "lng": lng, "conversionRule": "exact decimal x 1e7; at most 7 decimals; never rounded"}

def new_commitment(values, blinding_hex=None):
    """Issuer side. Validates with the SAME schema as the verifier. Production: blinding_hex=None (fresh CSPRNG)."""
    check_values(values)
    b = blinding_hex if blinding_hex is not None else secrets.token_hex(32)
    if not isinstance(b, str) or not HEX64.fullmatch(b): raise Refused("BLINDING_MALFORMED")
    content = {"domain": DOMAIN, "schemaVersion": ISSUE_VERSION, "blinding": b, "values": values}
    return commit(content), content


# ---------- verifier ----------
def check(expected, content, disclosure_commitment=None) -> str:
    try:
        if not isinstance(content, dict) or set(content) != CONTENT_KEYS: raise Refused("DISCLOSURE_MALFORMED", "content keys")
        if content["domain"] != DOMAIN: raise Refused("DISCLOSURE_WRONG_DOMAIN")
        if content["schemaVersion"] not in ACCEPTED_VERSIONS: raise Refused("DISCLOSURE_UNSUPPORTED_VERSION")
        check_values(content["values"])
        if not isinstance(content["blinding"], str) or not HEX64.fullmatch(content["blinding"]): raise Refused("BLINDING_MALFORMED")
        if not isinstance(expected, str) or not COMMITMENT.fullmatch(expected): raise Refused("COMMITMENT_MALFORMED")
        if disclosure_commitment is not None and disclosure_commitment != expected: raise Refused("COMMITMENT_DISAGREES")
        return "CONTENT_BOUND" if commit(content) == expected else "CONTENT_COMMITMENT_MISMATCH"
    except Refused as r:
        return r.code
    except Exception:                      # fail closed: a checker defect is never a pass and never a traceback
        return "VERIFIER_INTERNAL_ERROR"


def verify_text(expected, disclosure_text) -> str:
    """Full path from disclosure JSON TEXT: strict parse first, then check()."""
    try: d = parse_strict(disclosure_text)
    except Refused as r: return r.code
    if not isinstance(d, dict) or "content" not in d or set(d) - {"content", "commitment"}: return "DISCLOSURE_MALFORMED"
    return check(expected, d["content"], d.get("commitment"))


EXIT = {"CONTENT_BOUND": 0, "CONTENT_COMMITMENT_MISMATCH": 1, "VERIFIER_INTERNAL_ERROR": 3}

def self_test(path):
    doc = json.loads(pathlib.Path(path).read_text())
    vectors = doc.get("vectors") if isinstance(doc, dict) else None
    if not isinstance(vectors, list) or not vectors:
        print("FAIL  empty or missing vector corpus"); return 3
    ok = True
    for v in vectors:
        kind = v["kind"]
        if kind == "disclosure_text":
            got = verify_text(v["expected_commitment"], v["disclosure_text"])
        elif kind == "conversion":
            try: got = to_e7(v["input"], v["limit"])
            except Refused as r: got = r.code
        elif kind == "api_decimal":
            try: got = api_decimal_to_e7(v["input"])
            except Refused as r: got = r.code
        elif kind == "issue":
            try: got = new_commitment(v["values"], v["blinding"])[0]
            except Refused as r: got = r.code
        else:
            got = f"UNKNOWN_KIND {kind}"
        hit = got == v["expect"]
        if hit and v.get("canonical_hex") and kind == "disclosure_text":
            hit = canonical(json.loads(v["disclosure_text"])["content"]).hex() == v["canonical_hex"]
        ok &= hit
        print(f"{'PASS' if hit else 'FAIL'}  {v['name']:58} {got}")
    print(f"\n{'all' if ok else 'NOT all'} {len(vectors)} vectors as expected")
    return 0 if ok else 1


def main(argv):
    if argv == ["--self-test"]:
        return self_test(pathlib.Path(__file__).with_name("vectors.json"))
    if len(argv) == 4 and argv[0] == "verify" and argv[1] == "--expected":
        try: text = pathlib.Path(argv[3]).read_bytes()
        except OSError as e: print(json.dumps({"error": str(e)})); return 3
        result = verify_text(argv[2], text)
        print(json.dumps({"result": result, "expected": argv[2]}))
        return EXIT.get(result, 2)
    print(__doc__); return 3

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
