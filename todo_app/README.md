# Todo App

Minimal FastAPI + PostgreSQL backend showing a clean layered architecture
(API → Service → Repository → Model) with JWT auth.

## Quick start

```bash
cp .env.example .env
docker compose up --build
# API docs: http://localhost:8000/docs
```

## Layout

```
app/
  main.py              # FastAPI app + router mounting
  core/                # config, database, security
  models/              # SQLAlchemy ORM
  schemas/             # Pydantic request/response DTOs
  repositories/        # DB access
  services/            # business logic / transaction boundary
  api/v1/              # HTTP routers (auth, todos)
```

## Endpoints

| Method | Path                  | Description            |
|--------|-----------------------|------------------------|
| POST   | `/api/v1/auth/register` | Create user          |
| POST   | `/api/v1/auth/login`    | Get JWT token        |
| GET    | `/api/v1/todos/`        | List current user's todos |
| POST   | `/api/v1/todos/`        | Create todo          |
| PATCH  | `/api/v1/todos/{id}`    | Update todo          |
| DELETE | `/api/v1/todos/{id}`    | Delete todo          |

## Production notes

- Replace `Base.metadata.create_all` in `main.lifespan` with **Alembic** migrations.
- Rotate `JWT_SECRET`; use a secret manager instead of `.env`.
- Add rate limiting (e.g. `slowapi`) and structured logging.
