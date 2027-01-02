"""Starts every service as a child process on a free loopback port."""
import subprocess
import sys

from campusdesk.common.rpc import HttpClient
from campusdesk.services.registry import service_names


class ServiceCluster:
    def __init__(self):
        self.processes: list[subprocess.Popen] = []

    def __enter__(self) -> HttpClient:
        urls = {}
        try:
            for name in service_names():
                # stdout is piped: the gateway's own stdout belongs to MCP.
                process = subprocess.Popen(
                    [sys.executable, "-m", "campusdesk.services.run", name],
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
                self.processes.append(process)
                port = process.stdout.readline().strip()
                if not port.isdigit():
                    raise RuntimeError(f"The {name} service failed to start.")
                urls[name] = f"http://127.0.0.1:{port}"
        except BaseException:
            self.__exit__()
            raise
        return HttpClient(urls)

    def __exit__(self, *exc):
        for process in self.processes:
            process.stdin.close()
        for process in self.processes:
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
            process.stdout.close()
