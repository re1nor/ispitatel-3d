import sys
sys.path.insert(0, '/home/pi/ArduCam/lib/python3.11/site-packages')
try:
    import ArducamDepthCamera as ac
except Exception as e:
    print(f'Import error: {e}')
    import traceback
    traceback.print_exc()

import socket
import struct
import pickle
import numpy as np
import time
import threading

class ToFCameraServer:
    def __init__(self, host='0.0.0.0', port=9999):
        self.host = host
        self.port = port
        self.camera = None
        self.running = False
        self.clients = []
        self.lock = threading.Lock()


        self.init_camera()

    def init_camera(self):
        try:
            self.camera = ac.ArducamCamera()

            if self.camera.init(ac.TOFConnect.CSI, ac.TOFOutput.DEPTH, 0) != 0:
                print("Cam init error")
                sys.exit(-1)

            if self.camera.start() != 0:
                print("Cam start error")
                sys.exit(-1)

            print("Cam was successfully initialised")

        except Exception as e:
            print(f"Error during cam init: {e}")
            sys.exit(-1)

    def capture_frame(self):
        if not self.camera:
            return None

        try:
            frame = self.camera.requestFrame(200)

            if frame is not None:
                depth_data = frame.getDepthData()
                amplitude_data = frame.getAmplitudeData()

                depth_data = np.nan_to_num(depth_data)

                amplitude_data[amplitude_data <= 30] = 0
                amplitude_data[amplitude_data > 30] = 255

                depth_normalized = (1 - (depth_data / 2)) * 255
                depth_normalized = np.clip(depth_normalized, 0, 255)

                result_frame = depth_normalized.astype(np.uint8) & amplitude_data.astype(np.uint8)

                self.camera.releaseFrame(frame)

                frame_data = {
                    'depth': depth_data,
                    'amplitude': amplitude_data,
                    'processed': result_frame,
                    'timestamp': time.time()
                }

                return frame_data

        except Exception as e:
            print(f"{e}")
            return None

        return None

    def handle_client(self, client_socket, address):
        print(f"client connected: {address}")

        with self.lock:
            self.clients.append(client_socket)

        try:
            while self.running:
                frame_data = self.capture_frame()

                if frame_data is not None:
                    data = pickle.dumps(frame_data)

                    size = len(data)
                    client_socket.sendall(struct.pack('!I', size))

                    client_socket.sendall(data)
                else:
                    time.sleep(0.1)

        except Exception as e:
            print(f"Client connection error {address}: {e}")
        finally:
            with self.lock:
                if client_socket in self.clients:
                    self.clients.remove(client_socket)
            client_socket.close()
            print(f"Client {address} disconnected")

    def start_server(self):
        self.running = True

        server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

        try:
            server_socket.bind((self.host, self.port))
            server_socket.listen(5)

            print(f"Server started at {self.host}:{self.port}\nWaiting wor connection")

            while self.running:
                try:
                    client_socket, address = server_socket.accept()

                    client_thread = threading.Thread(
                        target=self.handle_client,
                        args=(client_socket, address)
                    )
                    client_thread.daemon = True
                    client_thread.start()

                except socket.error:
                    break

        except Exception as e:
            print(f"Server error: {e}")
        finally:
            self.stop_server()
            server_socket.close()

    def stop_server(self):
        print("Server was stopped")
        self.running = False

        with self.lock:
            for client in self.clients[:]:
                try:
                    client.close()
                except:
                    pass
            self.clients.clear()

        if self.camera:
            self.camera.stop()


if __name__ == "__main__":
    try:
        server = ToFCameraServer()
        server.start_server()

    except KeyboardInterrupt:
        if 'server' in locals():
            server.stop_server()
        sys.exit(0)
    except Exception as e:
        print(f"Critical error: {e}")
        sys.exit(1)
