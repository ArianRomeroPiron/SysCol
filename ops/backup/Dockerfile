# Misma versión de PostgreSQL que la base, más openssl para cifrar las copias.
FROM postgres:16-alpine
RUN apk add --no-cache openssl
COPY *.sh /ops/
# Por si Git convirtió los finales de línea en Windows.
RUN sed -i 's/\r$//' /ops/*.sh && chmod +x /ops/*.sh
ENTRYPOINT ["/ops/servicio.sh"]
