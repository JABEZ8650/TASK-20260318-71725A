#!/bin/bash
set -e

echo "Building and starting containers in detached mode..."
docker compose up -d --build

echo "Waiting 5 seconds for PostgreSQL and API to stabilize..."
sleep 5

echo "Executing Test Suites inside the API Container..."
docker compose exec -T api pytest /app/unit_tests/ /app/API_tests/ -v

echo "All tests passed successfully! Section 3 Quality Met."
