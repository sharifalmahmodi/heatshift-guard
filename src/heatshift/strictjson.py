"""Strict JSON loading for safety inputs (0.8.0 duplicate-key contract).

Python's json module is last-wins on duplicate object keys and accepts
the non-standard constants NaN/Infinity/-Infinity. Measured on 0.7.0
(scripts/duplicate_key_benchmark.py): a gate scenario hour row carrying
wbgt_upper90_c 38.0 then 24.4 loaded as 24.4 and passed at 615 work
minutes; a model artifact with a zeroed first 'sha256' key validated
against the second, so the file on disk was not the artifact that was
checked; NaN in a non-selected bound field was accepted and passed.
loads_json_strict refuses both by name at parse time, at any depth.
"""
from __future__ import annotations

import json


def loads_json_strict(text, what="JSON"):
    """json.loads that refuses duplicate keys and NaN/Infinity tokens.

    Raises ValueError naming the duplicate key or the non-standard
    constant; json.JSONDecodeError (a ValueError) for malformed JSON.
    Identical-value duplicates are refused too: the file is ambiguous
    to any reader that resolves duplicates differently, even when both
    values agree today.
    """
    def no_duplicates(pairs):
        obj = {}
        for key, value in pairs:
            if key in obj:
                raise ValueError(
                    f"{what}: duplicate key {key!r}; duplicates are "
                    "refused, never silently overwritten (last-wins "
                    "would hide the first value from every check)")
            obj[key] = value
        return obj

    def no_constants(name):
        raise ValueError(
            f"{what}: non-standard JSON constant {name!r}; strict JSON "
            "has no NaN/Infinity and a non-finite safety value must "
            "never reach the planner")

    return json.loads(text, object_pairs_hook=no_duplicates,
                      parse_constant=no_constants)
