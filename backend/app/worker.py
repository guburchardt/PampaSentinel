"""Consumidores do RabbitMQ. Nesta rodada só conecta e fica de pé: ainda não há fila."""

from app.plataforma.processo import executar

if __name__ == "__main__":
    executar("pampasentinel-worker")
