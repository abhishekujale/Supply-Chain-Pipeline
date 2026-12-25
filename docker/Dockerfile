# Stage 1: install dependencies
FROM python:3.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f AS builder
RUN python -m venv /venv
COPY application/requirements.txt .
RUN /venv/bin/pip install --no-cache-dir -r requirements.txt

# Stage 2: runtime
FROM python:3.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f
WORKDIR /app
COPY --from=builder /venv /venv
COPY application/app.py .
USER 10001:10001
EXPOSE 8000
CMD ["/venv/bin/gunicorn", "--bind", "0.0.0.0:8000", "app:app"]
