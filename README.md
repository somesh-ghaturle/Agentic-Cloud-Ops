# Agentic Cloud Ops

Autonomous self-healing AWS agent cluster with LangGraph, Django, and Bedrock.

## Requirements

- Python 3.10+
- PostgreSQL (local dev)

## Setup

1. Create a virtual environment and install dependencies.
2. Configure database environment variables:

```bash
export POSTGRES_DB=agentic_cloud_ops
export POSTGRES_USER=postgres
export POSTGRES_PASSWORD=postgres
export POSTGRES_HOST=localhost
export POSTGRES_PORT=5432
```

3. Run migrations:

```bash
/Users/somesh/Documents/Github/Agentic-Cloud-Ops/.venv/bin/python manage.py makemigrations
/Users/somesh/Documents/Github/Agentic-Cloud-Ops/.venv/bin/python manage.py migrate
```

4. Start the server:

```bash
/Users/somesh/Documents/Github/Agentic-Cloud-Ops/.venv/bin/python manage.py runserver
```

5. Open the dashboard:

- http://localhost:8000/

## Seed a Sample Action

```bash
/Users/somesh/Documents/Github/Agentic-Cloud-Ops/.venv/bin/python manage.py seed_actions
```

## Start a Workflow

```bash
curl -X POST http://localhost:8000/api/start/ \
  -H 'Content-Type: application/json' \
  -d '{"issue_description":"Glue job failed with DPU exceeded"}'
```
