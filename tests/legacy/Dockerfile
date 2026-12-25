FROM python:3.10-slim
WORKDIR /baseline
COPY requirements.txt requirements.txt
RUN sed -i '/^mysqlclient==/d' requirements.txt && pip install --no-cache-dir -r requirements.txt
COPY newbuildings newbuildings
COPY tests/legacy/settings_lab.py tests/legacy/urls_lab.py tests/legacy/test_baseline.py ./
RUN pip install --no-cache-dir 'PyMySQL[rsa]==1.1.1' 'gunicorn==23.0.0'
COPY tests/legacy/runtime_lab.py tests/legacy/reference_app.py tests/fixtures/fixture.png ./
ENV DJANGO_SETTINGS_MODULE=settings_lab PYTHONDONTWRITEBYTECODE=1
USER 65534:65534
ENTRYPOINT ["python","-m","unittest","-v","test_baseline"]
