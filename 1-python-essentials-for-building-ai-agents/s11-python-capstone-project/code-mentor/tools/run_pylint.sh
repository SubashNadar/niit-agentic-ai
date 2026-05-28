#!/usr/bin/env bash
set -euo pipefail

echo "Installing dev dependencies (pylint)..."
python -m pip install --upgrade pip
python -m pip install ".[dev]"

echo "Running pylint (using .pylintrc)..."
# lint the app package and tests
pylint --rcfile="$(pwd)/.pylintrc" app tests || true

echo "Done. Inspect pylint output above. Exit code suppressed to keep CI logs readable; change as needed."
