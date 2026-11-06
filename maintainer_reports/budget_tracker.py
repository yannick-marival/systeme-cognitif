"""Budget tracker with hard 1 USD limit.

Accumulates costs from demand boundary executions and prevents
exceeding the budget cap.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class BudgetExceededError(RuntimeError):
    """Budget limit exceeded during execution."""


class BudgetTracker:
    def __init__(self, limit_usd: float = 1.0):
        self.limit_usd = limit_usd
        self.executions: list[dict[str, Any]] = []
        self._total_cost = 0.0

    def add_execution(self, execution_result: Any) -> None:
        """Add one execution result and check budget.

        Args:
            execution_result: DemandBoundaryExecution from demand_boundary_openai_live

        Raises:
            BudgetExceededError: If adding this execution would exceed limit
        """
        usage = execution_result.usage
        cost = usage.estimated_cost if usage.estimated_cost is not None else 0.0

        if self._total_cost + cost > self.limit_usd:
            raise BudgetExceededError(
                f"Budget limit exceeded: {self._total_cost + cost:.4f} USD > {self.limit_usd:.2f} USD"
            )

        self._total_cost += cost
        self.executions.append({
            "request_id": execution_result.request_id,
            "status": execution_result.status,
            "input_tokens": usage.input_tokens,
            "output_tokens": usage.output_tokens,
            "estimated_cost": cost,
            "latency_ms": execution_result.latency_ms,
        })

    @property
    def total_cost(self) -> float:
        """Total cost accumulated so far."""
        return self._total_cost

    @property
    def call_count(self) -> int:
        """Number of API calls made."""
        return len(self.executions)

    def save_log(
        self,
        log_path: Path,
        repo: str,
        timestamp: str,
        canonicalization_count: int = 0,
    ) -> None:
        """Append budget log entry to JSONL file.

        Args:
            log_path: Path to budget_log.jsonl
            repo: Repository name (owner/repo)
            timestamp: ISO timestamp of report generation
            canonicalization_count: Number of span offset corrections applied
        """
        log_path.parent.mkdir(parents=True, exist_ok=True)

        entry = {
            "timestamp": timestamp,
            "repo": repo,
            "total_cost_usd": round(self._total_cost, 4),
            "limit_usd": self.limit_usd,
            "call_count": self.call_count,
            "canonicalizations": canonicalization_count,
            "executions": self.executions,
        }

        with open(log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")

    def summary(self) -> str:
        """Human-readable budget summary."""
        return (
            f"Budget: ${self._total_cost:.4f} / ${self.limit_usd:.2f} USD "
            f"({self.call_count} API calls)"
        )
