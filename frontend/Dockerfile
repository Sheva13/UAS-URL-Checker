FROM node:22-alpine

WORKDIR /app

# Layer dependency (cache) — pasang dari lockfile agar reproducible.
COPY package*.json ./
RUN npm ci

# Salin kode & build produksi.
COPY . .

# Variabel NEXT_PUBLIC_* dibaca saat BUILD (di-bake ke bundle), bukan runtime,
# jadi harus tersedia sebagai build-arg sebelum `npm run build`.
ARG NEXT_PUBLIC_API_BASE_URL=http://localhost:8000/api/v1
ENV NEXT_PUBLIC_API_BASE_URL=$NEXT_PUBLIC_API_BASE_URL
RUN npm run build

# Jalankan sebagai non-root dan pastikan node bisa menulis ke /app.
RUN chown -R node:node /app
USER node

EXPOSE 3000
# Bind ke semua interface agar port ter-expose dari container.
CMD ["npm", "run", "start", "--", "-H", "0.0.0.0", "-p", "3000"]
