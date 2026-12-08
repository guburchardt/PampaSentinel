"""TCP entre o processo e uma dependência real, para derrubar, travar e religar sem tocar no container."""

import socket
import threading
from contextlib import suppress


class Passagem:
    """modo: no_ar repassa; parada fecha a conexão; travada aceita e nunca responde.

    Com gatilho, passa a travada quando o cliente manda esses bytes.
    """

    def __init__(self, destino: tuple[str, int]) -> None:
        self.destino = destino
        self.modo = "no_ar"
        self.gatilho = b""
        self.soquetes = [socket.create_server(("127.0.0.1", 0))]
        self.porta = self.soquetes[0].getsockname()[1]
        threading.Thread(target=self._aceitar, daemon=True).start()

    def _aceitar(self) -> None:
        with suppress(OSError):
            while True:
                cliente, _ = self.soquetes[0].accept()
                self.soquetes.append(cliente)
                if self.modo == "parada":
                    cliente.close()
                elif self.modo == "no_ar":
                    servidor = socket.create_connection(self.destino)
                    self.soquetes.append(servidor)
                    for par in ((cliente, servidor), (servidor, cliente)):
                        threading.Thread(target=self._repassar, args=par, daemon=True).start()

    def _repassar(self, origem: socket.socket, alvo: socket.socket) -> None:
        with suppress(OSError):
            while dados := origem.recv(65536):
                if self.gatilho and self.gatilho in dados:
                    self.modo = "travada"
                if self.modo != "travada":
                    alvo.sendall(dados)
            alvo.shutdown(socket.SHUT_RDWR)

    def fechar(self) -> None:
        for soquete in self.soquetes:
            with suppress(OSError):
                soquete.shutdown(socket.SHUT_RDWR)
            soquete.close()
