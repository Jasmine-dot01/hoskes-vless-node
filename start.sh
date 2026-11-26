#!/bin/sh
/usr/local/bin/xray -c /app/config.json &
exec python3 /app/proxy.py
