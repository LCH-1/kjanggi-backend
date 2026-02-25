FROM python:3.12.4

ENV PYTHONDONTWRITEBYTECODE 1
ENV PYTHONUNBUFFERED 1
ENV PYTHONUTF8 1

RUN echo python manage.py compilemessages > /usr/bin/compilemessages && \
    echo python manage.py collectstatic --no-input > /usr/bin/collectstatic && \
    echo python manage.py migrate > /usr/bin/migrate && \
    echo python manage.py makemigrations > /usr/bin/makemigrations && \
    echo python manage.py shell > /usr/bin/shell && \
    echo python manage.py runserver > /usr/bin/runserver && \
    echo python -Xutf8 manage.py dumpdata \
                --exclude=contenttypes \
                --exclude=auth \
                --exclude=admin.logentry \
                --exclude=sessions.session \
                --indent 4 > /usr/bin/dumpdata && \
    chmod +x /usr/bin/compilemessages \
             /usr/bin/collectstatic \
             /usr/bin/migrate \
             /usr/bin/makemigrations \
             /usr/bin/shell \
             /usr/bin/runserver \
             /usr/bin/dumpdata

RUN mkdir /app
WORKDIR /app/

RUN apt update && \
    apt install -y sudo && \
    echo "ubuntu ALL=(ALL) NOPASSWD:ALL" >> /etc/sudoers

RUN groupadd -g 1000 ubuntu && \
    useradd -m -u 1000 -g ubuntu -s /bin/bash ubuntu

COPY requirements.txt requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
RUN pip install gunicorn psycopg2 uvloop httptools

USER ubuntu
