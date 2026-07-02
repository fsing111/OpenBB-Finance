# Docker Unified Development Run Design

Date: 2026-07-01

## Goal

Change the project from separately running frontend and backend processes to a unified Docker Compose development workflow. A developer should be able to run one command from the repository root:

```bash
docker compose up --build
```

After startup, the Vue frontend, FastAPI backend, PostgreSQL, Redis, and Celery worker should be available as a single local development stack.

## Confirmed Decisions

- Frontend mode: development mode using the Vite dev server in a container.
- Database initialization: backend auto-creates tables on startup for the development stack.
- Default services: frontend, backend, PostgreSQL, Redis, and Celery worker.
- Celery beat: not started by default.
- Primary target: local development and demo use, not production deployment.

## Architecture

The root `docker-compose.yml` will become the single entrypoint for the development stack.

Services:

- `postgres`: PostgreSQL 16 with persistent Docker volume storage.
- `redis`: Redis 7 with password protection and persistent append-only storage.
- `backend`: FastAPI application, built from `backend/Dockerfile`, running with `uvicorn --reload`.
- `celery-worker`: Celery worker built from the same backend image and connected to Redis and PostgreSQL.
- `frontend`: Vue/Vite development server built from a new frontend container definition.

The backend and worker share the same environment values for database and Redis connectivity. Inside Docker, service names are used as hostnames: `postgres`, `redis`, and `backend`.

## Frontend Container

Add a frontend Docker build configuration under `frontend/`. The container will install Node dependencies and run the existing `npm run dev` script. It will expose Vite on `0.0.0.0:5173` so the host can access the app at `http://localhost:5173`.

The frontend source directory will be mounted into the container for development. A separate anonymous volume for `node_modules` will prevent the host mount from overwriting container-installed dependencies.

## API Routing

The Vite proxy should route API requests from the frontend container to the backend service over the Docker network:

- Browser visits frontend: `http://localhost:5173`
- Frontend code calls `/api/...`
- Vite dev server proxies `/api` to `http://backend:8000`

This keeps browser-facing URLs simple while allowing container-to-container networking inside Docker.

WebSocket routes should continue to use the backend service. If the frontend already uses relative WebSocket paths, they should be proxied through Vite. If it uses absolute localhost URLs, they should be changed to environment-driven or relative URLs during implementation.

## Backend Startup

The backend service will set `CREATE_TABLES_ON_STARTUP=true` in the Compose environment for development. This uses the existing startup path in `backend/app/main.py` and avoids requiring an extra migration command for the one-command workflow.

The backend will continue using `uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload` for development.

## Celery

The default Compose stack will start `celery-worker` so asynchronous cleaning and analysis tasks can run during local development.

`celery-beat` should not be part of the default startup path. It may remain in the Compose file behind a profile or be left out of the default services, depending on the existing Compose structure. The default command must not require starting beat.

## Volumes

Use named volumes for persistent infrastructure state:

- `postgres_data`
- `redis_data`

Use bind mounts for development source code:

- `./backend:/app`
- `./frontend:/app`

Use an anonymous or named dependency volume for frontend dependencies:

- `/app/node_modules`

## Error Handling and Health

PostgreSQL and Redis should keep health checks so backend and Celery startup wait for infrastructure readiness.

The backend health endpoint remains available at `http://localhost:8000/health` and should report database and Redis status.

The frontend may start as soon as its container dependencies are running. It does not need to block until the API is fully healthy because Vite can serve the app while the backend finishes startup. Backend and worker readiness should still be protected by PostgreSQL and Redis health checks, and startup logs should make API readiness clear.

## Testing and Verification

After implementation, verify the stack with:

```bash
docker compose up --build
```

Expected checks:

- `http://localhost:5173` loads the Vue application.
- `http://localhost:8000/health` returns a running backend status and healthy database/Redis when services are ready.
- Frontend `/api` requests reach the backend through the Vite proxy.
- Celery worker starts without broker or import errors.

Also run a static configuration check where practical:

```bash
docker compose config
```

## Out of Scope

- Production Nginx static frontend deployment.
- HTTPS termination.
- CI/CD deployment configuration.
- Cloud database or managed Redis configuration.
- Changing application features unrelated to Docker startup.
