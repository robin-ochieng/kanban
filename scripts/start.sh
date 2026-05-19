#!/usr/bin/env bash
set -e

cd "$(dirname "$0")/.."

docker build -t pm-app .
docker run --rm --name pm-app -p 8000:8000 --env-file .env \
    -e DATABASE_URL=sqlite:////app/data/pm.db \
    -v pm-data:/app/data \
    pm-app
