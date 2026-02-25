import multiprocessing

from os import environ as env

env.setdefault("DJANGO_SETTINGS_MODULE", "core.conf.settings")

# autopep8: off
from core.base import startup
# autopep8: on


# gunicorn으로 실행 시 초기 실행
def when_ready(server):
    startup.run()


host = env.get("GUNICORN_HOST", "0.0.0.0")
port = int(env.get("GUNICORN_PORT", 8000))

bind = f"{host}:{port}"
# threads = multiprocessing.cpu_count() * 2
workers = int(env.get("GUNICORN_WORKERS", multiprocessing.cpu_count() * 2 + 1))

worker_class = "core.base.workers.UvicornWorker"
# preload_app = True
# reload = True
