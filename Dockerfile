ARG PYTHON_VERSION=3.11

FROM python:${PYTHON_VERSION}-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    TMPDIR=/tmp/sc

WORKDIR /app

RUN mkdir -p /tmp/sc \
    && chmod 1777 /tmp/sc

COPY requirements.txt /tmp/requirements.txt

RUN python -m pip install --upgrade pip \
    && python -m pip install \
       --no-cache-dir \
       -r /tmp/requirements.txt

CMD ["python", "-m", "pytest", "-q", "--basetemp=/tmp/sc/pytest"]
