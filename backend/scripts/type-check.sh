#!/bin/bash

# Backend Type Checking Script
set -e

echo "🔍 Running mypy type checking..."

# Check the whole package so new or removed modules need no edit here
python3 -m mypy \
    app \
    --ignore-missing-imports \
    --show-error-codes \
    --show-column-numbers

echo "✅ Type checking completed!"
