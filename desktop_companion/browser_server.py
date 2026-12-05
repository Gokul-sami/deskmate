"""Token-authenticated, loopback-only native browser bridge."""
from __future__ import annotations

import json

from PySide6.QtCore import QObject
from PySide6.QtNetwork import QHostAddress, QTcpServer, QTcpSocket

from .config import browser_token


class BrowserServer(QObject):
    def __init__(self, handler, port: int = 47654):
        super().__init__()
        self.handler = handler
        self.port = port
        self.server = QTcpServer(self)
        self.server.newConnection.connect(self._accept)

    def start(self) -> bool:
        return self.server.listen(QHostAddress.SpecialAddress.LocalHost, self.port)

    def stop(self) -> None:
        self.server.close()

    @property
    def connected(self) -> bool:
        return self.server.isListening()

    def _accept(self) -> None:
        socket = self.server.nextPendingConnection()
        if socket is None:
            return
        buffer = bytearray()
        def read() -> None:
            buffer.extend(bytes(socket.readAll()))
            while b"\n" in buffer:
                line, _, remainder = bytes(buffer).partition(b"\n")
                buffer.clear()
                buffer.extend(remainder)
                try:
                    message = json.loads(line)
                    if message.pop("token",None) != browser_token():
                        raise ValueError("Invalid browser token")
                    response = self.handler(message)
                except Exception as exc:
                    response = {"type":"error","message":str(exc)}
                socket.write((json.dumps(response)+"\n").encode("utf-8"))
                socket.flush()
        socket.readyRead.connect(read)
        socket.disconnected.connect(socket.deleteLater)
