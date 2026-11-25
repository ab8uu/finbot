# Frontend image: static build served by nginx, which also proxies /api to the backend.
FROM node:24-alpine AS build
WORKDIR /app
RUN corepack enable
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
RUN pnpm install --frozen-lockfile
COPY . .
# reCAPTCHA's public site key is built into the page; empty leaves the check off.
ARG VITE_RECAPTCHA_SITE_KEY=""
ENV VITE_RECAPTCHA_SITE_KEY=$VITE_RECAPTCHA_SITE_KEY
RUN pnpm build

FROM nginx:1.27-alpine AS runtime
# The base image lags Alpine's security fixes; take them at build time (M6 image scan).
RUN apk upgrade --no-cache
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
