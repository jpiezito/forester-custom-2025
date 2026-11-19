#!/usr/bin/env python3
"""Run after unpacking a Forester prebuilt on a parked Comma 3X.

Copy only SHA256-verified SL2 and SL3 driving models into
/data/media/0/models. Does not change the currently selected model.
"""
from openpilot.sunnypilot.models.forester_preload import install_bundled_models


def main() -> None:
  models = install_bundled_models()
  if models:
    print("Installed verified driving models:", ", ".join(models))
  else:
    print("No new Space Lab models to copy (already installed or not bundled).")


if __name__ == "__main__":
  main()
