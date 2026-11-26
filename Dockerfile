FROM alpine:3.21
RUN apk add --no-cache curl unzip python3
WORKDIR /app
RUN curl -sSL -o /tmp/xray.zip https://github.com/XTLS/Xray-core/releases/latest/download/Xray-linux-arm64-v8a.zip \
    && unzip -o /tmp/xray.zip -d /usr/local/bin/ xray \
    && chmod +x /usr/local/bin/xray \
    && rm /tmp/xray.zip
COPY config.json proxy.py start.sh /app/
RUN chmod +x /app/start.sh
# Hoskes requires EXPOSE in the Dockerfile (validation fails without it).
# proxy.py listens on $PORT when set, else 8080.
EXPOSE 8080
CMD ["/app/start.sh"]
