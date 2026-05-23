import os
from app import app, db
from models import User, Clinic, Specialty, Doctor

def seed_data():
    with app.app_context():
        db.create_all()

        # Check if already seeded
        if User.query.filter_by(document_id='12345678').first():
            print("Database already seeded.")
            return

        # Create Admin
        admin = User(
            document_id='12345678',
            full_name='Admin Mediconnect',
            email='admin@mediconnect.com',
            phone='5551234',
            role='Administrador'
        )
        admin.set_password('admin123')
        db.session.add(admin)

        # Create Clinic
        clinic = Clinic(name='Sede Norte', address='Calle 100 #15-20')
        db.session.add(clinic)

        # Create Specialty
        specialty = Specialty(name='Medicina General')
        db.session.add(specialty)

        db.session.commit()

        # Create Doctor (User + Profile)
        doctor_user = User(
            document_id='87654321',
            full_name='Dr. Gregory House',
            email='house@mediconnect.com',
            phone='5559876',
            role='Medico'
        )
        doctor_user.set_password('doctor123')
        db.session.add(doctor_user)
        db.session.commit()

        doctor_profile = Doctor(
            user_id=doctor_user.id,
            specialty_id=specialty.id,
            clinic_id=clinic.id
        )
        db.session.add(doctor_profile)

        # Create Patient
        patient = User(
            document_id='11223344',
            full_name='Juan Perez',
            email='juan@example.com',
            phone='5554433',
            role='Paciente'
        )
        patient.set_password('paciente123')
        db.session.add(patient)

        # Create Receptionist
        recep = User(
            document_id='55667788',
            full_name='Maria Recepcion',
            email='maria@mediconnect.com',
            phone='5558877',
            role='Recepcionista'
        )
        recep.set_password('recep123')
        db.session.add(recep)

        db.session.commit()
        print("Database seeded successfully.")

if __name__ == '__main__':
    seed_data()
