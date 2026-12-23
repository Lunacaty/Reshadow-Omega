"""Reshadow V9 — Learn Backward From Where the Student Can Finish Alone."""

from .schema import (
    V9FeatureSpec,
    V9RuleGraphData,
    V9Batch,
    FORBIDDEN_HIDDEN_KEYS,
    assert_no_hidden_leakage,
)
from .model import V9ModelConfig, ReshadowV9Model
from .losses import (
    V9LossConfig,
    mean_by_parent,
    compute_v9_loss,
    compute_group_a_distill_loss,
    unbiased_truncated_diff,
)

__all__ = [
    "V9FeatureSpec",
    "V9RuleGraphData",
    "V9Batch",
    "FORBIDDEN_HIDDEN_KEYS",
    "assert_no_hidden_leakage",
    "V9ModelConfig",
    "ReshadowV9Model",
    "V9LossConfig",
    "mean_by_parent",
    "compute_v9_loss",
    "compute_group_a_distill_loss",
    "unbiased_truncated_diff",
]
