"""Non-regression: the 201 real GitHub items (Phase 42) satisfy the Item contract.

Provenance and limits: tests/fixtures/README.md. Reads the fixture only.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

import pytest

from agents.collectors.adapters import github_adapter
from schemas.item import Engagement, Item

FIXTURE = Path(__file__).parent / "fixtures" / "github_real_items.json"
ISO = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
ISSUE_URL = re.compile(r"^https://github\.com/([^/]+)/([^/]+)/issues/(\d+)$")
ROLES = {"user", "team", "bot", "unknown"}
# Raw-API fields that must never be versioned (logins, user objects).
FORBIDDEN_KEYS = {"user", "login", "author_association", "reactions", "comments"}

ITEMS = json.loads(FIXTURE.read_text(encoding="utf-8"))


def _contract_violations(d: dict) -> list[str]:
    errs = []
    for key, typ in [("source", str), ("item_id", str), ("url", str), ("created_at", str),
                     ("author_hash", str), ("author_role", str), ("lang", str),
                     ("lang_confidence", float), ("text", str), ("collected_at", str)]:
        if not isinstance(d.get(key), typ):
            errs.append(f"type {key}")
    if errs:
        return errs
    if d["source"] != "github" or not re.fullmatch(r"github_[0-9a-f]{12}", d["item_id"]):
        errs.append("item_id")
    if not ISO.match(d["created_at"]) or not ISO.match(d["collected_at"]):
        errs.append("iso dates")
    if d["author_role"] not in ROLES:
        errs.append("author_role")
    if not re.fullmatch(r"[0-9a-f]{16}", d["author_hash"]):
        errs.append("author_hash")
    if not 0.0 <= d["lang_confidence"] <= 1.0 or (d["lang"] != "und" and d["lang_confidence"] < 0.7):
        errs.append("lang rule")
    m = ISSUE_URL.match(d["url"])
    if not m or d.get("native_id") != f"{m[1]}/{m[2]}#{m[3]}":
        errs.append("native_id")
    e = d.get("engagement") or {}
    if e.get("votes") is not None or e.get("views") is not None:
        errs.append("engagement: votes/views must be null for GitHub")
    if not all(isinstance(e.get(k), int) and e[k] >= 0 for k in ("reactions_plus1", "replies")):
        errs.append("engagement counts")
    if not d["text"].strip():
        errs.append("empty text")
    if FORBIDDEN_KEYS & set(d):
        errs.append("raw API field present")
    return errs


def test_fixture_has_the_201_items():
    assert len(ITEMS) == 201
    assert len({d["item_id"] for d in ITEMS}) == 201


@pytest.mark.parametrize("item", ITEMS, ids=lambda d: d.get("native_id") or d.get("url"))
def test_real_item_satisfies_the_contract(item):
    assert _contract_violations(item) == []


def test_real_items_round_trip_through_the_schema():
    for d in ITEMS:
        data = dict(d, engagement=Engagement(**d["engagement"]))
        assert Item(**data).to_dict() == d


def test_all_three_author_roles_observed():
    roles = Counter(d["author_role"] for d in ITEMS)
    assert roles == {"user": 180, "team": 20, "bot": 1}


def test_current_cleanup_leaves_real_texts_unchanged():
    """The template cleanup is idempotent on its own real output: no residue remains."""
    for d in ITEMS:
        assert "_No response_" not in d["text"] and "\r" not in d["text"]
        assert github_adapter._strip_github_template(d["text"]) == d["text"]


def test_contract_check_rejects_a_broken_item():
    """Control: the contract check above is not vacuous."""
    broken = dict(ITEMS[0], native_id=None, author_role="maintainer", text="  ")
    assert {"native_id", "author_role", "empty text"} <= set(_contract_violations(broken))
