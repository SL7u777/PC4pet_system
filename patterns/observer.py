from database import get_db


class UserObserver:
    def __init__(self, user_id, name):
        self.user_id = user_id
        self.name = name

    def update(self, pet_data):
        conn = get_db()
        conn.execute(
            'INSERT INTO notifications (user_id, message) VALUES (?, ?)',
            (self.user_id,
             f"Alerta: Se perdio '{pet_data['name']}' ({pet_data['species']}) cerca de tu zona. "
             f"Coordenadas: {pet_data.get('lat', '?')}, {pet_data.get('lng', '?')}.")
        )
        conn.commit()
        conn.close()


class AlertSubject:
    def __init__(self):
        self._observers = []

    def load_active_users(self):
        conn = get_db()
        rows = conn.execute('SELECT id, name FROM users WHERE alert_active = 1').fetchall()
        conn.close()
        self._observers = [UserObserver(r['id'], r['name']) for r in rows]

    def attach(self, observer):
        self._observers.append(observer)

    def notify(self, pet_data):
        for observer in self._observers:
            observer.update(pet_data)
        return [o.name for o in self._observers]


alert_system = AlertSubject()
