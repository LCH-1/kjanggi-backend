import os
import django

from django.conf import settings
from django.db import connections
from django.core.cache import caches
from django.db.utils import OperationalError

from core.base.logger import logger


class Run:
    def _print_general_message(self):
        if settings.DEBUG:
            logger.debug("################################################")
            logger.debug("################################################")
            logger.debug("################################################")
            logger.debug("############# DEBUG MODE ENABLED!! #############")
            logger.debug("################################################")
            logger.debug("################################################")
            logger.debug("################################################")

        logger.warning(f"log file location : {settings.LOGFILE}")
        logger.warning(f"local mode : {settings.IS_LOCAL}")
        print()

    def _print_db_info(self):
        logger.info("@@ Database Connection Status @@")
        for db_name, db_config in settings.DATABASES.items():
            connection = connections[db_name]
            try:
                connection.ensure_connection()
                logger.warning(f"Connected to {db_name} DB")
            except OperationalError:
                logger.warning(f"Failed to connect to {db_name} DB")

            db_engine = settings.DATABASES[db_name]["ENGINE"].replace("django.db.backends.", "")
            logger.warning("###### DB INFO ######")
            logger.warning(f"ENGINE : {db_engine}")
            logger.warning(f"NAME   : {db_config["NAME"]}")
            logger.warning(f"HOST   : {db_config["HOST"]}")
            logger.warning("#####################")
        print()

    def _print_cache_info(self):
        logger.info("@@ Cache Connection Status @@")
        for cache_name, cache_config in settings.CACHES.items():
            cache = caches[cache_name]
            try:
                cache.set("test_key", "test_value", timeout=30)
                if cache.get("test_key") == "test_value":
                    logger.warning(f"Connected to {cache_name} cache")
                else:
                    logger.warning(f"Connection to {cache_name} cache failed")
            except:
                logger.warning(f"Connection to {cache_name} cache failed")
            cache_backend = cache_config["BACKEND"].replace("django.core.cache.backends.", "")
            logger.warning("##### CACHE INFO ####")
            logger.warning(f"BACKEND : {cache_backend}")
            logger.warning("#####################")

            cache.clear()
        print()

    def _setup_sentry(self):
        from datetime import datetime
        from core.lib.utils import bash_command

        today = datetime.now().strftime("%y%m%d")
        current_commit = bash_command("git rev-parse --short HEAD")
        version = f"{today}-{current_commit}"

        logger.info(bash_command(f"sentry-cli releases new {version}"))
        logger.info(bash_command(f"sentry-cli releases set-commits {version} --auto --ignore-missing"))
        logger.info(bash_command(f"sentry-cli releases finalize {version}"))

    def __call__(self):
        os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.conf.settings")
        django.setup(set_prefix=False)

        self._print_general_message()
        self._print_db_info()
        self._print_cache_info()


run = Run()
