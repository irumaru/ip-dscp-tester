#!/usr/bin/env python3
"""
E2E テスト: server.py + client.py の動作検証
localhost 上でサーバーを起動し、クライアントをサブプロセスとして実行する
"""

import csv
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest

# プロジェクトルートへのパス
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SERVER_PY = os.path.join(PROJECT_ROOT, "server.py")
CLIENT_PY = os.path.join(PROJECT_ROOT, "client.py")


def wait_for_server(host, port, timeout=3.0):
    """サーバーが起動してUDPポートが使用可能になるまで待機する"""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.settimeout(0.1)
                s.sendto(b"ping", (host, port))
                s.recvfrom(64)
            return True
        except (socket.timeout, OSError):
            time.sleep(0.05)
    return False


class TestE2E(unittest.TestCase):

    def setUp(self):
        self.port = 9999  # テスト用のUDPポート
        self.server = subprocess.Popen(
            [sys.executable, SERVER_PY, "--port", str(self.port)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        # サーバーが起動してパケットを受信できるまで待つ
        if not wait_for_server("127.0.0.1", self.port):
            self.server.terminate()
            self.fail("サーバーが起動タイムアウトしました")

    def tearDown(self):
        self.server.terminate()
        self.server.wait(timeout=5)

    def _run_client(self, extra_args=None):
        """クライアントを実行して CompletedProcess を返す"""
        cmd = [
            sys.executable, CLIENT_PY,
            "127.0.0.1",
            "--port", str(self.port),
            "--start", "0",
            "--end", "10",
            "--timeout", "0.5",
            "--retries", "1",
            "--interval", "0",
        ]
        if extra_args:
            cmd.extend(extra_args)
        return subprocess.run(cmd, capture_output=True, text=True)

    def test_all_packets_arrive(self):
        """localhost ではすべての DS 値のパケットが到達し、終了コードが 0 になる"""
        result = self._run_client()
        self.assertEqual(
            result.returncode, 0,
            f"終了コードが 0 でない\nstdout:\n{result.stdout}\nstderr:\n{result.stderr}",
        )
        self.assertIn("到達:", result.stdout)
        self.assertIn("11 / 11", result.stdout)  # DS=0〜10 の 11 個すべて到達

    def test_csv_output(self):
        """--output で指定した CSV ファイルが正しく生成される"""
        with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as f:
            csv_path = f.name
        try:
            result = self._run_client(extra_args=["--output", csv_path])
            self.assertEqual(result.returncode, 0)
            self.assertTrue(os.path.exists(csv_path), "CSV ファイルが生成されていない")

            with open(csv_path, newline="") as f:
                reader = csv.DictReader(f)
                rows = list(reader)

            # ヘッダー確認
            self.assertEqual(
                reader.fieldnames,
                ["ds_value", "ds_hex", "dscp", "ecn", "result"],
            )
            # 行数確認（DS=0〜10 の 11 行）
            self.assertEqual(len(rows), 11)

            # 各行の値を確認
            for row in rows:
                ds = int(row["ds_value"])
                self.assertIn(ds, range(0, 11))
                self.assertEqual(row["ds_hex"], f"0x{ds:02X}")
                self.assertEqual(int(row["dscp"]), (ds >> 2) & 0x3F)
                self.assertEqual(int(row["ecn"]), ds & 0x03)
                self.assertEqual(row["result"], "OK")
        finally:
            if os.path.exists(csv_path):
                os.unlink(csv_path)

    def test_exit_code_zero_when_no_drops(self):
        """ドロップがない場合、終了コードが 0 である"""
        result = self._run_client()
        self.assertEqual(result.returncode, 0)
        # ドロップ数が 0 であることを出力から確認
        self.assertNotIn("DROP", result.stdout)


if __name__ == "__main__":
    unittest.main()
