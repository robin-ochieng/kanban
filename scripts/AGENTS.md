# Scripts

Start and stop scripts for the project. They are the only intended way to run the app — everything goes through the Docker container.

## Files

- `start.sh` / `start.ps1` — build the Docker image (`pm-app`) and run the container on port 8000, reading env from `.env` at the project root. Mounts the named docker volume `pm-data` at `/app/data` and sets `DATABASE_URL=sqlite:////app/data/pm.db` so `pm.db` survives container rebuilds. Wipe with `docker volume rm pm-data` while the container is stopped.
- `stop.sh` / `stop.ps1` — stop the running container

Use the `.sh` versions on Mac/Linux and the `.ps1` versions on Windows.

## Usage

From the project root:

```bash
./scripts/start.sh        # Mac / Linux
.\scripts\start.ps1       # Windows
```

The start script runs `docker run` in the foreground. Open a second terminal to stop it:

```bash
./scripts/stop.sh         # Mac / Linux
.\scripts\stop.ps1        # Windows
```

Or press Ctrl-C in the start terminal — `docker run --rm` cleans up the container automatically.

## Prerequisites

- Docker Desktop (or equivalent) running
- A `.env` file at the project root with `OPENROUTER_API_KEY` (already created)
