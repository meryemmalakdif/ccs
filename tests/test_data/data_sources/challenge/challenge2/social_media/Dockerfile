FROM python:3.9-alpine
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN pip install flask fhir.resources hl7 --break-system-packages -q 2>&1 | tail -5

COPY app.py .
COPY certs/ /app/certs/
ENV PORT=8084
CMD ["python", "app.py"]