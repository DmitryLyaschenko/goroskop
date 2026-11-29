FROM nginx:alpine
# React-сборка (homepage=/goroskop)
COPY app/web/build/ /usr/share/nginx/html/goroskop/
# Конфиг с проксированием API
COPY app/web/nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
