#!/usr/bin/env python3
"""
DS フィールドテスト用 UDP クライアント
DS フィールド (IP ToS バイト) を 0〜255 まで変えながら UDP パケットを送信し、
エコー応答の有無でパケットドロップを検出する
"""

import socket
import argparse
import sys
import time


def send_test(sock, server_addr, ds_value, timeout, retries):
    """
    指定された DS 値でパケットを送信し、応答を待つ。
    retries 回試みて応答があれば True、なければ False を返す。
    """
    payload = bytes([ds_value]) + b"DS_TEST"
    for attempt in range(retries):
        try:
            sock.setsockopt(socket.IPPROTO_IP, socket.IP_TOS, ds_value)
            sock.settimeout(timeout)
            sock.sendto(payload, server_addr)
            data, _ = sock.recvfrom(1024)
            if data and data[0] == ds_value:
                return True
        except socket.timeout:
            pass
        except OSError as e:
            print(f"[WARN] DS={ds_value} attempt={attempt+1} エラー: {e}", file=sys.stderr)
    return False


def main():
    parser = argparse.ArgumentParser(description="DS フィールドテスト用 UDP クライアント")
    parser.add_argument("server", help="サーバーの IP アドレスまたはホスト名")
    parser.add_argument("--port", type=int, default=9999, help="サーバーのポート番号 (デフォルト: 9999)")
    parser.add_argument("--timeout", type=float, default=1.0, help="応答タイムアウト秒数 (デフォルト: 1.0)")
    parser.add_argument("--retries", type=int, default=3, help="1 DS 値あたりの試行回数 (デフォルト: 3)")
    parser.add_argument("--interval", type=float, default=0.05, help="DS 値間の送信間隔秒数 (デフォルト: 0.05)")
    parser.add_argument("--start", type=int, default=0, help="テスト開始 DS 値 (デフォルト: 0)")
    parser.add_argument("--end", type=int, default=255, help="テスト終了 DS 値 (デフォルト: 255)")
    parser.add_argument("--output", help="結果を CSV ファイルに保存するパス (省略可)")
    args = parser.parse_args()

    if not (0 <= args.start <= args.end <= 255):
        print("[ERROR] --start / --end は 0〜255 の範囲で、start <= end にしてください", file=sys.stderr)
        sys.exit(1)

    server_addr = (args.server, args.port)
    print(f"[INFO] サーバー: {args.server}:{args.port}")
    print(f"[INFO] テスト範囲: DS={args.start}〜{args.end}  タイムアウト: {args.timeout}s  試行回数: {args.retries}")
    print()

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    results = {}  # ds_value -> True (到達) / False (ドロップ)
    total = args.end - args.start + 1

    for ds_value in range(args.start, args.end + 1):
        ok = send_test(sock, server_addr, ds_value, args.timeout, args.retries)
        results[ds_value] = ok
        status = "OK  " if ok else "DROP"
        bar_pos = ds_value - args.start + 1
        print(f"\r[{bar_pos:3d}/{total}] DS={ds_value:3d} (0x{ds_value:02X}) ... {status}", end="", flush=True)
        if not ok:
            print()  # ドロップの場合は改行して目立たせる
        if ds_value < args.end:
            time.sleep(args.interval)

    sock.close()

    # ---- サマリー表示 ----
    print("\n")
    print("=" * 50)
    print("テスト完了 - 結果サマリー")
    print("=" * 50)

    dropped = [v for v, ok in results.items() if not ok]
    passed  = [v for v, ok in results.items() if ok]

    print(f"  到達:    {len(passed):3d} / {total}")
    print(f"  ドロップ: {len(dropped):3d} / {total}")

    if dropped:
        print()
        print("ドロップされた DS 値 (10進 / 16進 / DSCP / ECN):")
        print(f"  {'DS':>4}  {'0x':>4}  {'DSCP':>4}  {'ECN':>3}")
        print(f"  {'-'*4}  {'-'*4}  {'-'*4}  {'-'*3}")
        for v in dropped:
            dscp = (v >> 2) & 0x3F
            ecn  = v & 0x03
            print(f"  {v:4d}  0x{v:02X}  {dscp:4d}  {ecn:3d}")
    else:
        print("\nすべての DS 値でパケットが到達しました。")

    # ---- CSV 出力 ----
    if args.output:
        try:
            with open(args.output, "w") as f:
                f.write("ds_value,ds_hex,dscp,ecn,result\n")
                for v, ok in results.items():
                    dscp = (v >> 2) & 0x3F
                    ecn  = v & 0x03
                    f.write(f"{v},0x{v:02X},{dscp},{ecn},{'OK' if ok else 'DROP'}\n")
            print(f"\n[INFO] 結果を保存しました: {args.output}")
        except OSError as e:
            print(f"\n[ERROR] CSV 保存失敗: {e}", file=sys.stderr)

    # ドロップがあれば終了コード 1
    sys.exit(0 if not dropped else 1)


if __name__ == "__main__":
    main()
