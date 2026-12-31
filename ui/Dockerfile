FROM node:22-alpine

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .
RUN npm run build

# The ch43 API runs in the same compose file as service "api" on port 8000 (container network).
ENV API_PROXY_TARGET=http://api:8000
EXPOSE 18043

CMD ["npx", "vite", "preview", "--host", "0.0.0.0", "--port", "18043"]
