"""Disparo dos conectores. Nesta rodada só conecta no RabbitMQ e fica de pé: ainda não há conector."""

from app.plataforma.processo import executar

if __name__ == "__main__":
    executar("pampasentinel-scheduler")
