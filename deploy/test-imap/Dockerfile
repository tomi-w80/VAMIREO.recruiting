# IMAP-Testserver (nur Test/Entwicklung, Simulation des Bewerbungspostfachs). Nur Standardbibliothek.
FROM python:3.12-slim
WORKDIR /srv
COPY imap_server.py ./
COPY seed/ ./seed/
USER nobody
EXPOSE 1993 1143
HEALTHCHECK --interval=5s --timeout=3s --retries=10 \
  CMD python -c "import socket; socket.create_connection(('127.0.0.1', 1143), 2).close()"
CMD ["python", "imap_server.py", "--port", "1993", "--starttls-port", "1143", \
     "--cert", "/certs/imap.crt", "--key", "/certs/imap.key", "--seed", "/srv/seed"]
