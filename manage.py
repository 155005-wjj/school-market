#!/usr/bin/env python
"""Django 项目管理入口，可在 PyCharm 中直接运行 runserver。"""
import os
import sys


def main():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "无法导入 Django，请确认已安装依赖并使用项目内的 Python 3.11 解释器。"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
