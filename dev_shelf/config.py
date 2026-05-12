"""Centralized configuration for dev-shelf, sourced from environment variables."""

from __future__ import annotations

import json
import os
from pathlib import Path


class DevShelfConfig:
    def __init__(self) -> None:
        # Root directory
        self.dev_shelf_root: Path = self._path(
            "DEV_SHELF_ROOT",
            default=Path(__file__).resolve().parents[1],
        )
        # Manifests directory
        self.manifests_dir: Path = self._path(
            "DEV_SHELF_MANIFESTS_DIR",
            default=self.dev_shelf_root / "schemas" / "manifests",
        )
        # Display labels path
        self.labels_path: Path = self._path(
            "DEV_SHELF_LABELS_PATH",
            default=self.dev_shelf_root / "schemas" / "display-labels.zh.json",
        )
        # Runs directory
        self.runs_dir: Path = self._path(
            "DEV_SHELF_RUNS_DIR",
            default=self.dev_shelf_root / "runs",
        )
        # PI account directory mappings
        self.pi_account_dirs: dict[str, str] = self._json(
            "DEV_SHELF_PI_ACCOUNT_DIRS",
            default={
                "default": ".pi/agent",
                "main": ".pi/agent",
            },
        )
        # Default gateway models
        self.default_gateway_models: dict[str, str] = self._json(
            "DEV_SHELF_DEFAULT_GATEWAY_MODELS",
            default={
                "openai-codex": "gpt-5.4",
                "deepseek": "deepseek-v4-pro",
            },
        )
        # Provider labels
        self.provider_labels: dict[str, str] = self._json(
            "DEV_SHELF_PROVIDER_LABELS",
            default={
                "openai-codex": "Codex",
                "deepseek": "DeepSeek",
            },
        )
        # Workbench config directory
        self.workbench_config_dir: str = self._str(
            "DEV_SHELF_WORKBENCH_CONFIG_DIR",
            default=".workbench",
        )
        # Gateway process timeout
        self.gateway_start_max_timeout_seconds: float = float(
            os.getenv("DEV_SHELF_GATEWAY_TIMEOUT", "3600.0")
        )
        # Pi RPC process default timeout
        self.pi_rpc_request_timeout_seconds: float = float(
            os.getenv("DEV_SHELF_PI_RPC_TIMEOUT", "10.0")
        )

    @staticmethod
    def _path(key: str, default: Path) -> Path:
        value = os.getenv(key)
        return Path(value).expanduser().resolve() if value else default

    @staticmethod
    def _str(key: str, default: str) -> str:
        return os.getenv(key, default)

    @staticmethod
    def _json(key: str, default: dict) -> dict:
        value = os.getenv(key)
        return json.loads(value) if value else default


config = DevShelfConfig()
