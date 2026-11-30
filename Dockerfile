# Obraz frontendu React + Vite, serwowany przez nginx.
# Etap 1: budowanie aplikacji SPA.
FROM node:20-alpine AS build

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY index.html vite.config.js ./
COPY src ./src

# W kontenerze API i media są dostępne pod tym samym adresem (proxy nginx),
# dlatego bazowy adres API pozostaje względny ("/api").
RUN npm run build

# Etap 2: serwer statyczny z proxy do backendu Django.
FROM nginx:1.27-alpine

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
