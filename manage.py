#!/usr/bin/env python
"""Django 관리 명령 진입점. 이 폴더(manage.py가 있는 곳)에서 실행한다."""
import os
import sys


def main():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "bakery.settings")
    from django.core.management import execute_from_command_line

    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
