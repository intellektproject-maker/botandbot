# Database

PostgreSQL 18. The tables are defined in `backend/app/models`, and the changes over time are in `backend/alembic/versions`.

- **[schema.md](schema.md)** has the diagram and every table. It is made from the code: run `.venv/bin/python ../scripts/docs.py` from `backend/`.
- **Create or update a database:** `alembic upgrade head` from `backend/`. The containers do it by themselves when they start.
- **Change a table:** edit the model, run `alembic revision --autogenerate -m "what changed"`, read the new file, then run the tests. GitHub runs `alembic check`, which fails when a model and the migrations differ.
- **Sample data:** `python -m app.seed --demo --yes` adds five products. `--demo-full` adds 111, for tests only. `--remove-demo` takes them away.
- **Backups:** see [operations.md](../docs/operations.md).

The database itself guards the important rules: stock cannot go below zero, one webhook is stored once, an order number is used once, and rows of the audit log and the order history cannot be edited or deleted.
