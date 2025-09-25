#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Клиент для получения данных с Arducam ToF камеры
Для Ubuntu 24.04
"""

import socket
import struct
import pickle
import numpy as np
import cv2
import time
import argparse


class ToFCameraClient:
    def __init__(self, host, port=9999):
        self.host = host
        self.port = port
        self.socket = None
        self.connected = False
        self.frame_rate = 0
        self.last_time = time.time()
        self.window_name = 'Arducam ToF Depth'

    def connect(self):
        print(f"Connecting to {self.host}:{self.port}...")

        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.settimeout(5.0)
            self.socket.connect((self.host, self.port))
            self.connected = True
            print("done")
            return True

        except Exception as e:
            print(f"Con.error: {e}")
            return False

    def receive_frame(self):
        if not self.connected:
            return None

        try:
            # Получаем размер данных
            size_data = self.socket.recv(4)
            if not size_data:
                return None

            size = struct.unpack('!I', size_data)[0]

            data = b''
            while len(data) < size:
                packet = self.socket.recv(size - len(data))
                if not packet:
                    return None
                data += packet

            frame_data = pickle.loads(data)
            return frame_data

        except Exception as e:
            print(f"Error during getting data: {e}")
            self.connected = False
            return None

    def display_frame(self, frame_data):
        if frame_data is None or 'depth' not in frame_data:
            return False

        depth_data = frame_data['depth']

        if depth_data is None:
            return False

        try:
            depth_normalized = cv2.normalize(depth_data, None, 0, 255, cv2.NORM_MINMAX)
            depth_normalized = np.uint8(depth_normalized)

            depth_colored = cv2.applyColorMap(depth_normalized, cv2.COLORMAP_JET)

            current_time = time.time()
            fps = 1.0 / (current_time - self.last_time) if current_time - self.last_time > 0 else 0
            self.last_time = current_time
            self.frame_rate = 0.9 * self.frame_rate + 0.1 * fps

            scale_factor = 2
            height, width = depth_colored.shape[:2]
            resized = cv2.resize(depth_colored,
                                 (width * scale_factor, height * scale_factor),
                                 interpolation=cv2.INTER_NEAREST)

            cv2.putText(resized, f"FPS: {self.frame_rate:.1f}", (10, 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
            cv2.putText(resized, f"Size: {width}x{height}", (10, 60),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)

            cv2.imshow(self.window_name, resized)
            return True

        except Exception as e:
            print(f"Error during displaying frame: {e}")
            return False

    def run(self):
        if not self.connect():
            return

        try:
            cv2.namedWindow(self.window_name, cv2.WINDOW_NORMAL)

            while True:
                frame_data = self.receive_frame()

                if frame_data is None:
                    print("Connection lost")
                    break

                # Отображаем кадр
                if not self.display_frame(frame_data):
                    time.sleep(0.1)
                    continue

                # Проверяем нажатие клавиши для выхода
                key = cv2.waitKey(1) & 0xFF
                if key == ord('q') or key == 27:  # 27 = ESC
                    break

        except KeyboardInterrupt:
            print("\n keyboard interrupt")
        except Exception as e:
            print(f"Some error during work cycle: {e}")
        finally:
            if self.socket:
                self.socket.close()
            cv2.destroyAllWindows()
            print("Client finished it's work")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='ToF camera client-ubuntu')
    parser.add_argument('host', help='Raspberry Pi\'s IP')
    parser.add_argument('-p', '--port', type=int, default=9999, help='server port (9999 by default)')

    args = parser.parse_args()
    print("================================| q or ESC to stop |================================")

    client = ToFCameraClient(args.host, args.port)
    client.run()
