# Sirve la versión web (web/index.html) con nginx sin privilegios en el puerto 8080.
FROM nginxinc/nginx-unprivileged:1.29-alpine
COPY web/ /usr/share/nginx/html/
EXPOSE 8080
