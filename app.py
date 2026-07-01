import os
from flask import Flask, render_template, request, redirect, url_for, flash
from werkzeug.utils import secure_filename
from database import init_db, get_db
from patterns.observer import alert_system
from patterns.strategy import ImageSearcher
from patterns.chain import build_report_chain

app = Flask(__name__)
app.secret_key = 'pc4_pet_secret'

UPLOAD_FOLDER = 'static/uploads'
ALLOWED = {'png', 'jpg', 'jpeg'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED


def save_upload(file_field):
    file = request.files.get(file_field)
    if file and allowed_file(file.filename):
        name = secure_filename(file.filename)
        file.save(os.path.join(app.config['UPLOAD_FOLDER'], name))
        return name
    return ''


# ── RF 1 ──────────────────────────────────────────────────────────────────────

@app.route('/')
def index():
    db = get_db()
    total_lost = db.execute("SELECT COUNT(*) FROM pets WHERE status='lost'").fetchone()[0]
    total_users = db.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    total_notifs = db.execute("SELECT COUNT(*) FROM notifications").fetchone()[0]
    recent = db.execute("SELECT * FROM pets ORDER BY created_at DESC LIMIT 4").fetchall()
    db.close()
    return render_template('index.html',
                           total_lost=total_lost,
                           total_users=total_users,
                           total_notifs=total_notifs,
                           recent=recent)


@app.route('/lost', methods=['GET', 'POST'])
def report_lost():
    if request.method == 'POST':
        report = {
            'name': request.form.get('name', '').strip(),
            'species': request.form.get('species', '').strip(),
            'breed': request.form.get('breed', '').strip(),
            'description': request.form.get('description', '').strip(),
            'lat': request.form.get('lat', '').strip(),
            'lng': request.form.get('lng', '').strip(),
            'owner_name': request.form.get('owner_name', '').strip(),
        }

        chain = build_report_chain(alert_system)
        result = chain.handle(report)

        if not result['success']:
            flash(result['error'], 'danger')
            return render_template('lost_pet.html', form=report)

        photo = save_upload('photo')
        db = get_db()
        db.execute(
            'INSERT INTO pets (name, species, breed, description, photo, lat, lng, owner_name) VALUES (?,?,?,?,?,?,?,?)',
            (report['name'], report['species'], report['breed'], report['description'],
             photo, float(report['lat']), float(report['lng']), report['owner_name'])
        )
        db.commit()
        db.close()

        flash(f"Reporte registrado. Se notifico a {result['notified']} cuidador(es).", 'success')
        return redirect(url_for('index'))

    return render_template('lost_pet.html', form={})


@app.route('/sighting', methods=['GET', 'POST'])
def sighting():
    db = get_db()
    pets = db.execute("SELECT id, name, species FROM pets WHERE status='lost'").fetchall()
    db.close()

    if request.method == 'POST':
        lat = request.form.get('lat', '').strip()
        lng = request.form.get('lng', '').strip()
        try:
            float(lat); float(lng)
        except ValueError:
            flash('Coordenadas invalidas', 'danger')
            return render_template('sighting.html', pets=pets)

        photo = save_upload('photo')
        pet_id = request.form.get('pet_id') or None
        db = get_db()
        db.execute(
            'INSERT INTO sightings (pet_id, photo, lat, lng, description) VALUES (?,?,?,?,?)',
            (pet_id, photo, float(lat), float(lng), request.form.get('description', ''))
        )
        db.commit()
        db.close()
        flash('Avistamiento registrado. Gracias por tu ayuda!', 'success')
        return redirect(url_for('index'))

    return render_template('sighting.html', pets=pets)


@app.route('/pets')
def pets():
    db = get_db()
    pets_list = db.execute("SELECT * FROM pets ORDER BY created_at DESC").fetchall()
    db.close()
    return render_template('pets.html', pets=pets_list)


# ── RF 2 ──────────────────────────────────────────────────────────────────────

@app.route('/search', methods=['GET', 'POST'])
def search():
    if request.method == 'POST':
        intention = request.form.get('intention', 'adopcion')
        photo = save_upload('photo')

        searcher = ImageSearcher()
        searcher.set_strategy(intention)
        results = searcher.search(photo)

        return render_template('results.html', results=results, photo=photo)

    return render_template('search.html')


# ── RF 3 ──────────────────────────────────────────────────────────────────────

@app.route('/caregivers', methods=['GET', 'POST'])
def caregivers():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        if not name or not email:
            flash('Nombre y email son obligatorios', 'danger')
        else:
            species = ','.join(request.form.getlist('species_accepted'))
            sizes = ','.join(request.form.getlist('sizes_accepted'))
            medication = 1 if request.form.get('medication') else 0
            db = get_db()
            db.execute(
                'INSERT INTO users (name, email, phone, role, species_accepted, sizes_accepted, medication) VALUES (?,?,?,?,?,?,?)',
                (name, email, request.form.get('phone', ''),
                 request.form.get('role', 'Cuidador Solidario'),
                 species, sizes, medication)
            )
            db.commit()
            db.close()
            flash(f'Perfil de cuidador creado para {name}!', 'success')
            return redirect(url_for('caregivers'))

    db = get_db()
    cuidadores = db.execute('SELECT * FROM users ORDER BY created_at DESC').fetchall()
    db.close()
    return render_template('caregivers.html', caregivers=cuidadores)


@app.route('/caregivers/<int:uid>/toggle', methods=['POST'])
def toggle_alerts(uid):
    db = get_db()
    user = db.execute('SELECT * FROM users WHERE id=?', (uid,)).fetchone()
    if user:
        new_val = 0 if user['alert_active'] else 1
        db.execute('UPDATE users SET alert_active=? WHERE id=?', (new_val, uid))
        db.commit()
        estado = 'activadas' if new_val else 'desactivadas'
        flash(f'Alertas {estado} para {user["name"]}', 'success')
    db.close()
    return redirect(url_for('caregivers'))


@app.route('/caregivers/<int:uid>/review', methods=['POST'])
def add_review(uid):
    rating = int(request.form.get('rating', 5))
    comment = request.form.get('comment', '').strip()
    db = get_db()
    db.execute('INSERT INTO reviews (caregiver_id, rating, comment) VALUES (?,?,?)', (uid, rating, comment))
    avg = db.execute('SELECT AVG(rating) FROM reviews WHERE caregiver_id=?', (uid,)).fetchone()[0]
    db.execute('UPDATE users SET rating=? WHERE id=?', (round(avg, 1), uid))
    db.commit()
    db.close()
    flash('Resena agregada correctamente', 'success')
    return redirect(url_for('caregivers'))


@app.route('/notifications')
def notifications():
    db = get_db()
    notifs = db.execute(
        'SELECT n.message, n.created_at, u.name as cuidador '
        'FROM notifications n JOIN users u ON n.user_id = u.id '
        'ORDER BY n.created_at DESC LIMIT 30'
    ).fetchall()
    db.close()
    return render_template('notifications.html', notifications=notifs)


if __name__ == '__main__':
    init_db()
    app.run(debug=True)
