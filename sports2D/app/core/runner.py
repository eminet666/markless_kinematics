"""Lance Sports2D dans un processus séparé, avec le Python du venv."""
import os
import subprocess
import sys
import threading


class Runner:
    def __init__(self):
        self.process = None

    @property
    def busy(self):
        return self.process is not None and self.process.poll() is None

    def start(self, args, on_line, on_end, program=None):
        env = dict(os.environ, PYTHONUTF8="1", PYTHONUNBUFFERED="1")
        self.process = subprocess.Popen(
            [program or sys.executable, *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace", env=env)
        process = self.process

        def read():
            for line in process.stdout:
                on_line(line)
            on_end(process.wait())

        threading.Thread(target=read, daemon=True).start()

    def stop(self):
        if not self.busy:
            return
        if os.name == "nt":  # arrête aussi les sous-processus
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(self.process.pid)],
                           capture_output=True)
        else:
            self.process.terminate()
