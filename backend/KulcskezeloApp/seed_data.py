import os

from app import create_app
from app.extensions import db
from app.models import (
    Classroom,
    Key,
    Role,
    RoomTool,
    Tool,
    Type,
    User,
)

app = create_app()


def seed_database():
    with app.app_context():
        try:
            # Szerepkörök
            role_names = [
                "Admin",
                "Instructor",
                "Director",
                "Receptionist",
            ]

            for name in role_names:
                if not Role.query.filter_by(name=name).first():
                    db.session.add(Role(name=name))

            db.session.flush()

            # Teremtípusok
            if not Type.query.filter_by(name="Lab").first():
                db.session.add(
                    Type(
                        id=1,
                        name="Lab",
                        description="Számítógépekkel felszerelt labor.",
                    )
                )

            if not Type.query.filter_by(name="Seminar Room").first():
                db.session.add(
                    Type(
                        id=2,
                        name="Seminar Room",
                        description="Szemináriumi terem.",
                    )
                )

            db.session.flush()

            # Eszközök
            tool_names = [
                "Projector",
                "Interactive Whiteboard",
                "Whiteboard marker",
                "Remote Controller",
            ]

            for name in tool_names:
                if not Tool.query.filter_by(name=name).first():
                    db.session.add(Tool(name=name))

            db.session.flush()

            # Termek
            lab = Type.query.filter_by(name="Lab").first()
            seminar = Type.query.filter_by(name="Seminar Room").first()

            rooms = [
                ("I1", 60, seminar.id),
                ("PC0", 24, lab.id),
                ("I3", 16, lab.id),
            ]

            for room_id, capacity, type_id in rooms:
                if not db.session.get(Classroom, room_id):
                    db.session.add(
                        Classroom(
                            id=room_id,
                            capacity=capacity,
                            is_active=True,
                            room_type=type_id,
                        )
                    )

            db.session.flush()

            # Teremhez rendelt eszközök
            projector = Tool.query.filter_by(name="Projector").first()

            marker = Tool.query.filter_by(name="Whiteboard marker").first()

            room_tools = [
                ("I1", projector.id, 1),
                ("I1", marker.id, 4),
                ("PC0", projector.id, 1),
            ]

            for room_id, tool_id, quantity in room_tools:
                if not db.session.get(RoomTool, (room_id, tool_id)):
                    db.session.add(
                        RoomTool(
                            classroom_id=room_id,
                            tool_id=tool_id,
                            quantity=quantity,
                            active=True,
                        )
                    )

            # Kulcsok
            keys = [
                ("I1", "101-A", False),
                ("PC0", "LAB-01", False),
                ("I1", "FŐKULCS", True),
            ]

            for room_id, name, is_master in keys:
                if not Key.query.filter_by(name=name).first():
                    db.session.add(
                        Key(
                            room_id=room_id,
                            name=name,
                            status="available",
                            is_master=is_master,
                        )
                    )

            db.session.flush()

            # Kezdeti felhasználók
            users = [
                (
                    os.environ.get("INITIAL_ADMIN_EMAIL", "admin@teszt.hu"),
                    "Admin Adrián",
                    os.environ.get("INITIAL_ADMIN_PASSWORD", "Password123"),
                    "Admin",
                    None,
                ),
                (
                    "eloado.elod@teszt.hu",
                    "Előadó Előd",
                    "Password123",
                    "Instructor",
                    None,
                ),
                (
                    "foni.feri@teszt.hu",
                    "Főnök Ferenc",
                    "Password123",
                    "Director",
                    None,
                ),
                (
                    "portas@teszt.hu",
                    "Portás Péter",
                    "Password123",
                    "Receptionist",
                    "1234",
                ),
            ]

            for email, name, password, role_name, pin in users:
                user = User.query.filter_by(email=email).first()

                if not user:
                    user = User(
                        email=email,
                        name=name,
                    )
                    user.set_password(password)

                    if pin:
                        user.set_pin(pin)

                    db.session.add(user)
                    db.session.flush()

                role = Role.query.filter_by(name=role_name).first()

                if role and role not in user.roles:
                    user.roles.append(role)

            db.session.commit()

            print("A kezdeti adatok ellenőrzése sikeres.")

        except Exception:
            db.session.rollback()
            raise


if __name__ == "__main__":
    seed_database()
