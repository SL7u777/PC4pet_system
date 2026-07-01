from abc import ABC, abstractmethod
from database import get_db


class SearchStrategy(ABC):
    @abstractmethod
    def search(self, filename):
        pass


class AdoptionSearchStrategy(SearchStrategy):
    def search(self, filename):
        results = [
            {"name": "Refugio Huellitas Felices", "tipo": "ONG", "contacto": "contacto@huellitas.org", "disponibles": 8},
            {"name": "Protectora Patitas", "tipo": "Protectora", "contacto": "adopcion@patitas.org", "disponibles": 5},
            {"name": "Fundacion Amor Animal", "tipo": "Fundacion", "contacto": "info@amoranimal.org", "disponibles": 12},
        ]
        return {"intencion": "Adopcion", "resultados": results}


class SaleSearchStrategy(SearchStrategy):
    def search(self, filename):
        results = [
            {"name": "Criadero Golden Dreams", "tipo": "Criadero Certificado", "contacto": "ventas@goldendreams.com", "licencia": "CRI-2023-001"},
            {"name": "Kennel Los Pinos", "tipo": "Criadero Certificado", "contacto": "info@kennelpinos.com", "licencia": "CRI-2023-045"},
        ]
        return {"intencion": "Venta", "resultados": results}


class LossVerificationStrategy(SearchStrategy):
    def search(self, filename):
        conn = get_db()
        pets = conn.execute(
            "SELECT name, species, breed, lat, lng, created_at FROM pets WHERE status='lost' ORDER BY created_at DESC LIMIT 6"
        ).fetchall()
        conn.close()
        results = [
            {
                "name": p["name"],
                "especie": p["species"],
                "raza": p["breed"] or "Desconocida",
                "coordenadas": f"{p['lat']}, {p['lng']}",
                "reportado": p["created_at"],
            }
            for p in pets
        ]
        return {"intencion": "Verificar Perdida", "resultados": results}


class ImageSearcher:
    _strategies = {
        "adopcion": AdoptionSearchStrategy,
        "venta": SaleSearchStrategy,
        "perdida": LossVerificationStrategy,
    }

    def __init__(self):
        self._strategy = None

    def set_strategy(self, intention):
        cls = self._strategies.get(intention, AdoptionSearchStrategy)
        self._strategy = cls()

    def search(self, filename):
        if not self._strategy:
            raise ValueError("Estrategia no definida")
        return self._strategy.search(filename)
