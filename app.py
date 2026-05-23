import os
from flask import Flask, render_template, request, redirect, url_for, flash, abort
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from flask_migrate import Migrate
from models import db, User, Clinic, Specialty, Doctor, Appointment
from functools import wraps
from datetime import datetime, date, time, timedelta
from sqlalchemy import func

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'mediconnect-secret-key-default')
# Use SQLite if DATABASE_URL is not set (for local development without PG)
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'sqlite:///mediconnect.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)
migrate = Migrate(app, db)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

def role_required(*roles):
    def wrapper(f):
        @wraps(f)
        @login_required
        def decorated_view(*args, **kwargs):
            if current_user.role not in roles:
                abort(403)
            return f(*args, **kwargs)
        return decorated_view
    return wrapper

# Auth Routes
@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        user = User.query.filter_by(email=email).first()
        if user and user.check_password(password):
            login_user(user)
            return redirect(url_for('dashboard'))
        flash('Credenciales inválidas')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/')
def index():
    return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def dashboard():
    # HU 09: Metrics for Admin
    metrics = {}
    if current_user.role == 'Administrador':
        last_30_days = date.today() - timedelta(days=30)
        total_apps = Appointment.query.filter(Appointment.date >= last_30_days).count()
        attended_apps = Appointment.query.filter(Appointment.date >= last_30_days, Appointment.status == 'Atendida').count()
        absent_apps = Appointment.query.filter(Appointment.date >= last_30_days, Appointment.status == 'Ausente').count()

        metrics['occupancy'] = (attended_apps / total_apps * 100) if total_apps > 0 else 0
        metrics['absenteeism'] = (absent_apps / total_apps * 100) if total_apps > 0 else 0
        metrics['total'] = total_apps

    # Appointments for today
    today = date.today()
    if current_user.role == 'Medico':
        today_appointments = Appointment.query.join(Doctor).filter(
            Doctor.user_id == current_user.id,
            Appointment.date == today
        ).order_by(Appointment.time).all()
    elif current_user.role == 'Paciente':
        today_appointments = Appointment.query.filter(
            Appointment.patient_id == current_user.id,
            Appointment.date >= today
        ).order_by(Appointment.date, Appointment.time).all()
    else:
        today_appointments = Appointment.query.filter(Appointment.date == today).order_by(Appointment.time).all()

    return render_template('dashboard.html', metrics=metrics, appointments=today_appointments)

# HU 10: CRUD Clinics and Specialties
@app.route('/entities', methods=['GET', 'POST'])
@role_required('Administrador')
def entities():
    if request.method == 'POST':
        entity_type = request.form.get('type')
        if entity_type == 'clinic':
            name = request.form.get('name')
            address = request.form.get('address')
            new_clinic = Clinic(name=name, address=address)
            db.session.add(new_clinic)
        elif entity_type == 'specialty':
            name = request.form.get('name')
            new_specialty = Specialty(name=name)
            db.session.add(new_specialty)
        db.session.commit()
        flash('Entidad creada exitosamente')
        return redirect(url_for('entities'))

    clinics = Clinic.query.all()
    specialties = Specialty.query.all()
    return render_template('entities.html', clinics=clinics, specialties=specialties)

@app.route('/entities/edit/<string:entity_type>/<int:id>', methods=['POST'])
@role_required('Administrador')
def edit_entity(entity_type, id):
    if entity_type == 'clinic':
        entity = db.session.get(Clinic, id)
        entity.name = request.form.get('name')
        entity.address = request.form.get('address')
    elif entity_type == 'specialty':
        entity = db.session.get(Specialty, id)
        entity.name = request.form.get('name')
    db.session.commit()
    flash('Entidad actualizada')
    return redirect(url_for('entities'))

@app.route('/entities/delete/<string:entity_type>/<int:id>')
@role_required('Administrador')
def delete_entity(entity_type, id):
    if entity_type == 'clinic':
        entity = db.session.get(Clinic, id)
    elif entity_type == 'specialty':
        entity = db.session.get(Specialty, id)

    if entity:
        db.session.delete(entity)
        db.session.commit()
        flash('Entidad eliminada')
    return redirect(url_for('entities'))

# HU 02: Booking
@app.route('/booking', methods=['GET', 'POST'])
@role_required('Paciente')
def booking():
    if request.method == 'POST':
        doctor_id = request.form.get('doctor_id')
        date_str = request.form.get('date')
        time_str = request.form.get('time')

        appt_date = datetime.strptime(date_str, '%Y-%m-%d').date()
        appt_time = datetime.strptime(time_str, '%H:%M').time()

        # Validate availability
        existing = Appointment.query.filter_by(
            doctor_id=doctor_id,
            date=appt_date,
            time=appt_time,
            status='Agendada'
        ).first()

        if existing:
            flash('El horario ya no está disponible.')
        else:
            doctor = db.session.get(Doctor, doctor_id)
            new_appt = Appointment(
                patient_id=current_user.id,
                doctor_id=doctor_id,
                clinic_id=doctor.clinic_id,
                date=appt_date,
                time=appt_time,
                status='Agendada'
            )
            db.session.add(new_appt)
            db.session.commit()
            flash('Cita agendada exitosamente')
            return redirect(url_for('dashboard'))

    clinics = Clinic.query.all()
    doctors = Doctor.query.all()
    return render_template('booking.html', clinics=clinics, doctors=doctors, today=date.today().strftime('%Y-%m-%d'))

# HU 03: Cancel
@app.route('/cancel-appointment/<int:id>')
@login_required
def cancel_appointment(id):
    appt = db.get_or_404(Appointment, id)
    if current_user.role == 'Paciente' and appt.patient_id != current_user.id:
        abort(403)

    appt.status = 'Cancelada'
    db.session.commit()
    flash('Cita cancelada')
    return redirect(url_for('dashboard'))

# HU 08: Master Agenda
@app.route('/calendar')
@role_required('Recepcionista', 'Administrador')
def calendar():
    appointments = Appointment.query.order_by(Appointment.date, Appointment.time).all()
    return render_template('calendar.html', appointments=appointments)

# HU 11: Update Status (Doctor)
@app.route('/update-status/<int:id>/<string:status>')
@role_required('Medico')
def update_status(id, status):
    appt = db.get_or_404(Appointment, id)
    if appt.doctor.user_id != current_user.id:
        abort(403)
    if status in ['Atendida', 'Ausente']:
        appt.status = status
        db.session.commit()
        flash(f'Cita marcada como {status}')
    return redirect(url_for('dashboard'))

if __name__ == '__main__':
    app.run(debug=True)
