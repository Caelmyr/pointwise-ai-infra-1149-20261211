FROM python:3.11-slim
WORKDIR /opt/filterfolio
COPY src/ src/
ENV PYTHONPATH=/opt/filterfolio/src PYTHONDONTWRITEBYTECODE=1
EXPOSE 23400
CMD ["python", "-B", "-m", "filterfolio", "--room", "/var/lib/folio", "serve", "--listen", "0.0.0.0"]
