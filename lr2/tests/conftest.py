from contextlib import ExitStack, contextmanager
from datetime import date
from socket import socket
from threading import Thread
from time import monotonic, sleep

import httpx
import pytest
import uvicorn

import main
from routes import bookings, catalog, rentals
from services import PORTS


TODAY = date(2026, 11, 24)


class LabDate(date):
    @classmethod
    def today(cls):
        return TODAY


@contextmanager
def serve(service):
    app = getattr(main, f"{service}_app")
    server = uvicorn.Server(uvicorn.Config(app, log_level="warning", ws="none"))
    with socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        worker = Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        worker.start()
        try:
            deadline = monotonic() + 10
            while not server.started and worker.is_alive() and monotonic() < deadline:
                sleep(0.01)
            assert server.started, f"Сервис {service} не запустился"
            yield f"http://127.0.0.1:{port}"
        finally:
            server.should_exit = True
            worker.join(timeout=10)
            assert not worker.is_alive(), f"Сервис {service} не завершился"


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("LAB2_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(bookings, "date", LabDate)
    monkeypatch.setattr(catalog, "date", LabDate)
    monkeypatch.setattr(rentals, "date", LabDate)
    return tmp_path


@pytest.fixture
def live(data_dir, monkeypatch):
    with ExitStack() as stack:
        services = {}
        for name in PORTS:
            url = stack.enter_context(serve(name))
            monkeypatch.setenv(f"LAB2_{name.upper()}_URL", url)
            services[name] = stack.enter_context(httpx.Client(base_url=url, timeout=10))
        yield services
