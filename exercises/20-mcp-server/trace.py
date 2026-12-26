"""Đứng giữa client và server, chuyển nguyên từng dòng và ghi lại vào file.

Cách chạy: py -B trace.py <file log> <lệnh chạy server...>
Chỉ dùng với dữ liệu giả, vì file log chứa toàn bộ nội dung tin nhắn.
"""
import json
import subprocess
import sys
import threading

LOCK = threading.Lock()


def pump(source, target, log, direction):
    for line in iter(source.readline, b""):
        with LOCK:  # ghi log trước khi chuyển, để thứ tự trong log đúng với thực tế
            log.write(json.dumps({"direction": direction, "message": json.loads(line)}, ensure_ascii=False) + "\n")
            log.flush()
        target.write(line)
        target.flush()
    target.close()


def main():
    server = subprocess.Popen(sys.argv[2:], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    with open(sys.argv[1], "w", encoding="utf-8", newline="\n") as log:
        threading.Thread(target=pump, args=(sys.stdin.buffer, server.stdin, log, "client -> server"), daemon=True).start()
        pump(server.stdout, sys.stdout.buffer, log, "server -> client")
        server.wait()


if __name__ == "__main__":
    main()
