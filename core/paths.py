"""Đường dẫn portable: mọi dữ liệu nằm cạnh file exe."""
import os
import sys


def app_dir() -> str:
    home = os.environ.get("QGI_HOME")               # launcher portable đặt = thư mục chứa exe
    if home and os.path.isdir(home):
        return home
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def data_path(name: str) -> str:
    return os.path.join(app_dir(), name)


CONFIG_FILE = data_path("config.json")
DB_FILE = data_path("data.db")
LOG_FILE = data_path("quetgia.log")
