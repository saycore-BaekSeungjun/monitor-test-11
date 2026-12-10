#!/usr/bin/env python3
"""agent-app 모니터링 스크립트"""
import shutil
import socket
import subprocess
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path


@dataclass
class Config:
    process: str = "agent_app.py"
    host: str = "127.0.0.1"
    port: int = 15034
    log_file: Path = Path("/var/log/agent-app/monitor.log")
    limits: dict = field(default_factory=lambda: {"cpu": 20, "mem": 10, "disk": 80})


@dataclass
class Status:
    pid: int | None
    port_ok: bool
    cpu: float
    mem: float
    disk: float
    alerts: list = field(default_factory=list)


def find_pid(key: str) -> int | None:
    res = subprocess.run(["pgrep", "-f", key], capture_output=True, text=True)
    found = [int(p) for p in res.stdout.split() if p.isdigit()]
    return found[0] if found else None


def is_port_open(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(1.0)
        return s.connect_ex((host, port)) == 0


def cpu_percent(pid: int | None) -> float:
    if pid is None:
        return 0.0
    out = subprocess.run(["ps", "-p", str(pid), "-o", "%cpu="], capture_output=True, text=True)
    return float(out.stdout.strip() or 0)


def mem_percent(pid: int | None) -> float:
    if pid is None:
        return 0.0
    out = subprocess.run(["ps", "-p", str(pid), "-o", "%mem="], capture_output=True, text=True)
    return float(out.stdout.strip() or 0)


def disk_percent() -> float:
    du = shutil.disk_usage("/")
    return round(du.used / du.total * 100, 1)


def gather(conf: Config) -> Status:
    pid = find_pid(conf.process)
    st = Status(pid, is_port_open(conf.host, conf.port), cpu_percent(pid), mem_percent(pid), disk_percent())
    for key in ("cpu", "mem", "disk"):
        val = getattr(st, key)
        lim = conf.limits[key]
        if val > lim:
            st.alerts.append(f"[WARNING] {key.upper()} threshold exceeded ({val}% > {lim}%)")
    return st


def print_result(conf: Config, st: Status) -> None:
    print("====== SYSTEM MONITOR RESULT ======\n")
    print("[HEALTH CHECK]")
    state = f"[OK] (PID: {st.pid})" if st.pid else "[FAIL]"
    print(f"Checking process '{conf.process}'... {state}")
    print(f"Checking port {conf.port}... {'[OK]' if st.port_ok else '[FAIL]'}\n")
    print("[RESOURCE MONITORING]")
    print(f"CPU Usage : {st.cpu}%")
    print(f"MEM Usage : {st.mem}%")
    print(f"DISK Used : {st.disk}%\n")
    for msg in st.alerts:
        print(msg)


def write_log(conf: Config, st: Status) -> None:
    conf.log_file.parent.mkdir(parents=True, exist_ok=True)
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with conf.log_file.open("a") as f:
        f.write(f"[{now}] PID:{st.pid} CPU:{st.cpu}% MEM:{st.mem}% DISK_USED:{st.disk}%\n")
    print(f"\n[INFO] Log appended: {conf.log_file}")


if __name__ == "__main__":
    config = Config()
    status = gather(config)
    print_result(config, status)
    write_log(config, status)
