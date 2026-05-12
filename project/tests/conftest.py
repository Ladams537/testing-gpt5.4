from __future__ import annotations

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from pipeline.config import PipelineConfig, load_config  # noqa: E402


@pytest.fixture()
def base_config() -> PipelineConfig:
    return load_config(PROJECT_ROOT / "config" / "pipeline.yaml")


def make_config(base_config: PipelineConfig, base_dir: Path, **overrides) -> PipelineConfig:
    override_map = {"paths.base_dir": str(base_dir)}
    override_map.update(overrides)
    return base_config.with_overrides(**override_map)
