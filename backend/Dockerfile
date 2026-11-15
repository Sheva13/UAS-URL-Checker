FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Salin app/ karena proses build wheel (hatchling) butuh paket 'app'.
# Catatan: perubahan apa pun di app/ akan meng-invalidate layer `pip install .`
# sehingga dependency ikut di-resolve ulang. Diterima demi kesederhanaan skeleton.
COPY pyproject.toml ./
COPY app ./app
RUN pip install --no-cache-dir .

# Salin sisa kode setelah dependency terpasang.
COPY . .

# Jalankan sebagai non-root (lihat hardening checklist 08_SECURITY_ETHICS.md).
RUN useradd -m appuser && chown -R appuser /app
USER appuser

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
