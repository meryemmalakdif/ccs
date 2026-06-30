FROM python:3.11-slim
RUN pip install flask requests
RUN pip install PyJWT
COPY app.py /app.py
CMD ["python", "/app.py"]