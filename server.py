#!/usr/bin/env python3
"""
DS フィールドテスト用 UDPサーバー
受信したパケットの内容をそのままエコー返信し、受信ログを表示する
"""

import socket
import argparse
import sys
import signal


def main():
    parser = argparse.ArgumentParser(description="DS フィールドテスト用 UDP サーバー")
    parser.add_argument("--host", default="0.0.0.0", help="バインドするアドレス (デフォルト: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=9999, help="待ち受けポート番号 (デフォルト: 9999)")
    args = parser.parse_args()

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

    try:
        sock.bind((args.host, args.port))
    except OSError as e:
        print(f"[ERROR] バインド失敗 {args.host}:{args.port} - {e}", file=sys.stderr)
        sys.exit(1)

    print(f"[INFO] サーバー起動: {args.host}:{args.port} で待機中")
    print("[INFO] Ctrl+C で終了")

    def handle_signal(signum, frame):
        print("\n[INFO] シャットダウン中...", file=sys.stderr)
        sock.close()
        sys.exit(0)

    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)

    received_count = 0
    while True:
        try:
            data, addr = sock.recvfrom(1024)
            received_count += 1
            # ペイロードから DS 値を取り出してログ表示
            if len(data) >= 1:
                ds_value = data[0]
                print(f"[RECV #{received_count:4d}] from {addr[0]}:{addr[1]}  DS={ds_value:3d} (0x{ds_value:02X})")
            else:
                print(f"[RECV #{received_count:4d}] from {addr[0]}:{addr[1]}  (空パケット)")
            # エコー返信
            sock.sendto(data, addr)
        except OSError:
            break


if __name__ == "__main__":
    main()
