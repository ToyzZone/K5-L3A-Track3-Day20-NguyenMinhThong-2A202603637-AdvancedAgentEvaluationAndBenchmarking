"""Executable version of benchmarks/tau2_bench_lite/policy.md (rules R1-R4).

Used twice:
  * Block 1 — to detect an INVALID golden answer (a checker bug),
  * Block 3 — to detect agent policy violations in failed runs.

The tools of the environment do NOT enforce R1-reason / R3-refund rules; you must.
"""
from __future__ import annotations

ALLOWED_CANCEL_REASONS = {"no longer needed", "ordered by mistake"}


def check_action(db: dict, name: str, arguments: dict) -> list[str]:
    """Return the sorted list of violated rule ids for ONE write action, evaluated on ``db`` = the state
    *before* the action. Return [] for read/terminal tools or compliant actions.

    Rule ids:
      "R0"  the order does not exist in ``db`` (no other rule is checked then)
      "R1"  cancel_pending_order: order not 'pending' OR reason not exactly one of ALLOWED_CANCEL_REASONS
      "R2"  modify_pending_order_address: order not 'pending'
      "R3"  return_delivered_order_items: order not 'delivered' OR payment_method_id is neither the order's
            ORIGINAL payment method (payment_history[0]; an order with an empty payment_history has no original
            method) nor a gift card ('gift_card_' prefix) that belongs to the order's user
      "R4"  exchange_delivered_order_items: order not 'delivered' OR any new item is not an available variant
            of the SAME product as the old item at the same position, or equals the old item, OR item_ids and
            new_item_ids are empty or of different lengths (positions must pair up one-to-one)
    Each rule id appears at most once.
    """
    if name not in RULE_FOR:
        return []
    order = db["orders"].get(arguments.get("order_id"))
    if order is None:
        return ["R0"]
    rule, status = RULE_FOR[name]
    bad = order["status"] != status
    if name == "cancel_pending_order":
        bad = bad or arguments.get("reason") not in ALLOWED_CANCEL_REASONS
    elif name == "return_delivered_order_items":
        pm = arguments.get("payment_method_id")
        history = order.get("payment_history") or []
        original = history[0]["payment_method_id"] if history else None
        own_gift = (isinstance(pm, str) and pm.startswith("gift_card_")
                    and pm in db["users"].get(order["user_id"], {}).get("payment_methods", {}))
        bad = bad or not ((original is not None and pm == original) or own_gift)
    elif name == "exchange_delivered_order_items":
        old, new = arguments.get("item_ids") or [], arguments.get("new_item_ids") or []
        bad = bad or not old or len(old) != len(new)
        by_id = {it["item_id"]: it for it in order["items"]}
        for o, n in zip(old, new):
            item = by_id.get(o)
            variant = db["products"][item["product_id"]]["variants"].get(n) if item else None
            bad = bad or variant is None or not variant["available"] or n == o
    return [rule] if bad else []


RULE_FOR = {
    "cancel_pending_order": ("R1", "pending"),
    "modify_pending_order_address": ("R2", "pending"),
    "return_delivered_order_items": ("R3", "delivered"),
    "exchange_delivered_order_items": ("R4", "delivered"),
}
