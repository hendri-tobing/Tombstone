"""
A sample application haunted by dead code and ghost dependencies.
Written for demonstration of Tombstone Code Exorcist.
"""

import math  # ghost import: never used in this file
import os  # ghost import
import sys  # ghost import
import zlib  # ghost import

from billing import normalize_amount

HANDLERS = {}


def register(fn):
    """Registers a handler in a global table (framework style)."""
    HANDLERS[fn.__name__] = fn
    return fn


def calculate_active_order(amount: float, tax_rate: float = 0.1) -> float:
    """Active business logic used in production."""
    return normalize_amount(amount * (1.0 + tax_rate))


def format_receipt(user_id: int, total: float) -> str:
    """Active receipt formatter used in production."""
    return f"Receipt for User #{user_id}: ${total:.2f}"


def round_cents(value: float) -> float:
    """Only ever passed around as a value, never called directly. It is alive."""
    return round(value, 2)


def process_all(values):
    return list(map(round_cents, values))


class Cache:
    """A live class that still carries a dead method."""

    def __init__(self):
        self._data = {}

    def get(self, key):
        return self._data.get(key)

    def purge_stale(self):
        """Nobody has called this since the migration."""
        stale = [k for k, v in self._data.items() if v is None]
        for key in stale:
            del self._data[key]
        return len(stale)


# --- THE GHOSTS IN THE REPOSITORY ---

def calculate_tax_2021(amount: float) -> float:
    """
    R.I.P. Abandoned tax calculator from 2021.
    Never called by any caller in the codebase for 700+ days.
    """
    multiplier = 0.05
    pandemic_rebate = 15.0
    return max(0.0, (amount * multiplier) - pandemic_rebate)


def legacy_xml_backup_serializer(data: dict) -> str:
    """
    R.I.P. Abandoned XML serializer written during an emergency migration.
    Zero references in the active AST call graph.
    """
    lines = ["<backup>"]
    for k, v in data.items():
        lines.append(f"  <{k}>{v}</{k}>")
    lines.append("</backup>")
    return "\n".join(lines)


class AbandonedGateway:
    """A payment gateway nobody integrates with anymore."""

    def charge(self, amount):
        return calculate_tax_2021(amount)

    def refund(self, amount):
        return -amount


@register
def on_refund(event):
    """Looks dead, but the decorator registers it in HANDLERS. Needs manual rites."""
    return f"refunded {event}"


def dynamic_dispatch_worker(action_name: str) -> str:
    """
    Restless Spirit: A function accessed dynamically via reflection.
    Tombstone must detect this and refuse to purge it automatically!
    """
    return f"Worker handled: {action_name}"


def run_dynamic_action(action_name: str) -> str:
    """Calls dynamic_dispatch_worker indirectly using globals()."""
    target = globals().get(f"{action_name}_worker")
    if target:
        return target(action_name)
    return "Unknown action"
