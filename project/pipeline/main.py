from __future__ import annotations

import argparse
import json
from dataclasses import asdict

from .config import load_config
from .orchestrator import PipelineRunner


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run the local IoT streaming pipeline.")
    parser.add_argument("--config", required=True, help="Path to the YAML config file.")
    parser.add_argument("--resume", action="store_true", help="Resume from checkpoints.")
    parser.add_argument("--skip-generate", action="store_true", help="Skip queue generation and reuse existing queue files.")
    parser.add_argument("--no-reset", action="store_true", help="Keep existing runtime data.")
    parser.add_argument("--stop-after-batches", type=int, default=None, help="Gracefully stop after N committed batches.")
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    config = load_config(args.config)
    runner = PipelineRunner(config)
    try:
        summary = runner.run(
            reset=not args.no_reset,
            generate=not args.skip_generate,
            resume=args.resume,
            stop_after_batches=args.stop_after_batches,
        )
    finally:
        runner.close()
    print(json.dumps(asdict(summary), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
