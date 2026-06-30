FROM python:3.11-slim
RUN pip install flask requests pyjwt
COPY app.py /app.py
COPY fixture.json /fixture.json
CMD ["python", "/app.py"]