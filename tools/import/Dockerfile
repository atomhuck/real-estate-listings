FROM python:3.12-slim
WORKDIR /job
RUN pip install --no-cache-dir 'psycopg[binary]==3.2.9' 'PyMySQL[rsa]==1.1.1'
COPY migrate.py expected_schema.json ./
USER 65534:65534
ENTRYPOINT ["python","-I","migrate.py"]
