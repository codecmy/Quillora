#!/bin/sh
set -eu

: "${BACKEND_UPSTREAM:=backend:8000}"
export BACKEND_UPSTREAM

envsubst '${BACKEND_UPSTREAM}' \
  < /etc/nginx/conf.d/default.conf.template \
  > /etc/nginx/conf.d/default.conf

exec nginx -g 'daemon off;'
