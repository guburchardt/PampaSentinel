"""Proxy TCP de teste (QA): derruba ou trava uma dependência sem tocar no compose compartilhado.

Uso: proxy_tcp.py <porta_local> <host_destino> <porta_destino> [travado]
Normal: repassa os bytes. Travado: aceita a conexão e nunca responde. Sai no SIGTERM.
"""

import asyncio
import signal
import sys


async def _passar(origem: asyncio.StreamReader, destino: asyncio.StreamWriter) -> None:
    try:
        while dados := await origem.read(65536):
            destino.write(dados)
            await destino.drain()
    except OSError:
        pass
    finally:
        destino.close()


def _tratar(host: str, porta: int, travado: bool):  # type: ignore[no-untyped-def]
    async def tratar(leitor: asyncio.StreamReader, escritor: asyncio.StreamWriter) -> None:
        if travado:
            try:
                await asyncio.sleep(3600)
            finally:
                escritor.close()
            return
        try:
            leitor_dest, escritor_dest = await asyncio.open_connection(host, porta)
        except OSError:
            escritor.close()
            return
        await asyncio.gather(_passar(leitor, escritor_dest), _passar(leitor_dest, escritor))

    return tratar


async def main(local: int, host: str, porta: int, travado: bool) -> None:
    servidor = await asyncio.start_server(_tratar(host, porta, travado), "127.0.0.1", local)
    parar = asyncio.Event()
    for sinal in (signal.SIGTERM, signal.SIGINT):
        asyncio.get_running_loop().add_signal_handler(sinal, parar.set)
    await parar.wait()
    servidor.close()


if __name__ == "__main__":
    asyncio.run(main(int(sys.argv[1]), sys.argv[2], int(sys.argv[3]), len(sys.argv) > 4))
