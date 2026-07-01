from abc import ABC, abstractmethod


class ReportHandler(ABC):
    def __init__(self):
        self._next = None

    def set_next(self, handler):
        self._next = handler
        return handler

    @abstractmethod
    def handle(self, report):
        pass


class DataValidationHandler(ReportHandler):
    def handle(self, report):
        for field in ('name', 'species'):
            if not report.get(field, '').strip():
                return {"success": False, "error": f"Campo requerido faltante: '{field}'"}
        if self._next:
            return self._next.handle(report)
        return {"success": True}


class CoordinateHandler(ReportHandler):
    def handle(self, report):
        try:
            lat = float(report.get('lat', ''))
            lng = float(report.get('lng', ''))
            if not (-90 <= lat <= 90) or not (-180 <= lng <= 180):
                return {"success": False, "error": "Coordenadas fuera de rango valido"}
        except (ValueError, TypeError):
            return {"success": False, "error": "Ingresa coordenadas validas en formato decimal (ej: -12.0464)"}
        if self._next:
            return self._next.handle(report)
        return {"success": True}


class NotificationHandler(ReportHandler):
    def __init__(self, alert_system):
        super().__init__()
        self.alert_system = alert_system

    def handle(self, report):
        self.alert_system.load_active_users()
        notified = self.alert_system.notify(report)
        if self._next:
            return self._next.handle(report)
        return {"success": True, "notified": len(notified), "users": notified}


def build_report_chain(alert_system):
    validation = DataValidationHandler()
    coordinates = CoordinateHandler()
    notification = NotificationHandler(alert_system)
    validation.set_next(coordinates).set_next(notification)
    return validation
