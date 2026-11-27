#!/usr/bin/env python3
"""Запуск локального сервиса: python run.py"""

from __future__ import annotations

import os

import uvicorn


if __name__ == "__main__":
    host = os.environ.get("PROVERYATOR_HOST", "127.0.0.1")
    port = int(os.environ.get("PROVERYATOR_PORT", "8000"))
    reload = os.environ.get("PROVERYATOR_RELOAD", "1") not in {"0", "false", "False"}
    uvicorn.run("app.main:app", host=host, port=port, reload=reload)
