"""
A sample application haunted by dead code and ghost dependencies.
Written for demonstration of Tombstone Code Exorcist.
"""

import math
import os
import sys
# Ghost import: never used anywhere in this file
import zlib


def calculate_active_order(amount: float, tax_rate: float = 0.1) -> float:
    """Active business logic used in production."""
    return amount * (1.0 + tax_rate)


def format_receipt(user_id: int, total: float) -> str:
    """Active receipt formatter used in production."""
    return f"Receipt for User #{user_id}: ${total:.2f}"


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


def dynamic_dispatch_worker(action_name: str) -> str:
    """
    Restless Spirit: A function accessed dynamically via reflection.
    Tombstone's Kiro Spec must detect this and refuse to purge automatically!
    """
    return f"Worker handled: {action_name}"


def run_dynamic_action(action_name: str) -> str:
    """Calls dynamic_dispatch_worker indirectly using globals()."""
    target = globals().get(f"{action_name}_worker")
    if target:
        return target(action_name)
    return "Unknown action"
