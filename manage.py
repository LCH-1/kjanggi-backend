#!/usr/bin/env python
"""Django"s command-line utility for administrative tasks."""
import os
import sys
import subprocess


def main():
    """Run administrative tasks."""
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.conf.settings")
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?"
        ) from exc

    if len(sys.argv) > 1:
        if sys.argv[1] == "runserver":
            from core.base import startup

            startup.run()
            try:
                import uvicorn
                uvicorn.run(
                    "core.conf.asgi:application",
                    host="0.0.0.0",
                    reload=True,
                    lifespan="off",
                )
            except KeyboardInterrupt:
                from core.base.logger import logger
                logger.info("KeyboardInterrupt")
                return
            return

        if sys.argv[1] == "shell":
            sys.argv[1] = "shell_plus"

    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
