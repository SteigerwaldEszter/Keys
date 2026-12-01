import os
from datetime import datetime, timedelta

from app import create_app
from app.extensions import db
from app.models import (
    Classroom,
    IssueTicket,
    Key,
    Reservation,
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
            room_types = [
                (1, "Lab", "Számítógépekkel felszerelt labor."),
                (2, "Seminar Room", "Szemináriumi terem."),
                (3, "Lecture Hall", "Előadások megtartására szolgáló terem."),
                (4, "Office", "Iroda."),
                (5, "Meeting Room", "Tárgyaló."),
                (6, "Storage", "Raktár."),
            ]

            for type_id, name, description in room_types:
                if not Type.query.filter_by(name=name).first():
                    db.session.add(
                        Type(
                            id=type_id,
                            name=name,
                            description=description,
                        )
                    )

            db.session.flush()

            # Eszközök
            tool_names = [
                "Projector",
                "Interactive Whiteboard",
                "Whiteboard marker",
                "Remote Controller",
                "Computer",
                "Monitor",
                "Keyboard",
                "Mouse",
                "Whiteboard",
                "Microphone",
                "Speaker",
                "Printer",
                "Webcam",
                "Storage cabinet",
            ]

            for name in tool_names:
                if not Tool.query.filter_by(name=name).first():
                    db.session.add(Tool(name=name))

            db.session.flush()

            lab = Type.query.filter_by(name="Lab").first()
            seminar = Type.query.filter_by(name="Seminar Room").first()
            lecture = Type.query.filter_by(name="Lecture Hall").first()
            office = Type.query.filter_by(name="Office").first()
            meeting = Type.query.filter_by(name="Meeting Room").first()
            storage = Type.query.filter_by(name="Storage").first()

            rooms = [
                ("I1", 60, seminar.id),
                ("PC0", 24, lab.id),
                ("I3", 16, lab.id),
                ("PC1", 25, lab.id),
                ("PC2", 20, lab.id),
                ("I2", 39, lab.id),
                ("I103", 15, lab.id),
                ("I104", 24, lab.id),
                ("I203", 18, lab.id),
                ("I207B", 16, lab.id),
                ("I304", 20, lab.id),
                ("I317", 20, lab.id),
                ("I318", 24, lab.id),
                ("I320", 20, lab.id),
                ("I413", 8, lab.id),
                ("I416", 24, lab.id),
                ("I417", 27, lab.id),
                ("I502", 20, lab.id),
                ("I100", 90, lecture.id),
                ("I415", 80, lecture.id),
                ("I726", 60, lecture.id),
                ("I101", 28, seminar.id),
                ("I102", 24, seminar.id),
                ("I202", 26, seminar.id),
                ("I210", 30, seminar.id),
                ("I303", 24, seminar.id),
                ("I403", 28, seminar.id),
                ("I501", 24, seminar.id),
                ("I601", 26, seminar.id),
                ("I701", 32, seminar.id),
                ("I001", 4, storage.id),
                ("I002", 10, meeting.id),
                ("I105", 4, office.id),
                ("I106", 14, meeting.id),
                ("I201", 4, office.id),
                ("I204", 12, meeting.id),
                ("I301", 4, office.id),
                ("I302", 12, meeting.id),
                ("I305", 4, storage.id),
                ("I401", 6, office.id),
                ("I603", 4, storage.id),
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

            projector = Tool.query.filter_by(name="Projector").first()
            marker = Tool.query.filter_by(name="Whiteboard marker").first()
            remote = Tool.query.filter_by(name="Remote Controller").first()
            whiteboard = Tool.query.filter_by(name="Whiteboard").first()
            interactive = Tool.query.filter_by(name="Interactive Whiteboard").first()
            computer = Tool.query.filter_by(name="Computer").first()
            monitor = Tool.query.filter_by(name="Monitor").first()
            keyboard = Tool.query.filter_by(name="Keyboard").first()
            mouse = Tool.query.filter_by(name="Mouse").first()
            mic = Tool.query.filter_by(name="Microphone").first()
            speaker = Tool.query.filter_by(name="Speaker").first()
            printer = Tool.query.filter_by(name="Printer").first()
            webcam = Tool.query.filter_by(name="Webcam").first()
            cabinet = Tool.query.filter_by(name="Storage cabinet").first()

            room_tools = [
                ("I1", projector.id, 1),
                ("I1", marker.id, 4),
                ("PC0", projector.id, 1),
                ("I1", computer.id, 1),
                ("I1", whiteboard.id, 1),
                ("I1", remote.id, 1),
                ("PC0", computer.id, 24),
                ("PC0", monitor.id, 24),
                ("PC0", keyboard.id, 24),
                ("PC0", mouse.id, 24),
                ("I3", computer.id, 16),
                ("I3", monitor.id, 16),
                ("I3", projector.id, 1),
                ("PC1", computer.id, 25),
                ("PC1", monitor.id, 25),
                ("PC1", keyboard.id, 25),
                ("PC1", mouse.id, 25),
                ("PC1", projector.id, 1),
                ("PC2", computer.id, 20),
                ("PC2", monitor.id, 20),
                ("PC2", projector.id, 1),
                ("I2", computer.id, 39),
                ("I2", monitor.id, 39),
                ("I2", projector.id, 1),
                ("I103", computer.id, 15),
                ("I103", monitor.id, 15),
                ("I104", computer.id, 24),
                ("I104", monitor.id, 24),
                ("I203", computer.id, 18),
                ("I207B", computer.id, 16),
                ("I304", computer.id, 20),
                ("I317", computer.id, 20),
                ("I318", computer.id, 24),
                ("I320", computer.id, 20),
                ("I413", computer.id, 8),
                ("I416", computer.id, 24),
                ("I417", computer.id, 27),
                ("I502", computer.id, 20),
                ("I100", projector.id, 1),
                ("I100", computer.id, 1),
                ("I100", mic.id, 2),
                ("I100", speaker.id, 2),
                ("I100", interactive.id, 1),
                ("I415", projector.id, 1),
                ("I415", computer.id, 1),
                ("I415", mic.id, 2),
                ("I415", speaker.id, 2),
                ("I726", projector.id, 1),
                ("I726", computer.id, 1),
                ("I726", mic.id, 2),
                ("I101", projector.id, 1),
                ("I101", whiteboard.id, 1),
                ("I101", marker.id, 4),
                ("I102", projector.id, 1),
                ("I102", whiteboard.id, 1),
                ("I202", projector.id, 1),
                ("I210", projector.id, 1),
                ("I210", interactive.id, 1),
                ("I303", projector.id, 1),
                ("I403", projector.id, 1),
                ("I501", projector.id, 1),
                ("I601", projector.id, 1),
                ("I701", projector.id, 1),
                ("I105", computer.id, 2),
                ("I105", monitor.id, 2),
                ("I105", printer.id, 1),
                ("I201", computer.id, 2),
                ("I201", printer.id, 1),
                ("I301", computer.id, 2),
                ("I401", computer.id, 3),
                ("I401", printer.id, 1),
                ("I002", projector.id, 1),
                ("I002", webcam.id, 1),
                ("I106", projector.id, 1),
                ("I106", webcam.id, 1),
                ("I106", speaker.id, 1),
                ("I204", projector.id, 1),
                ("I302", whiteboard.id, 1),
                ("I001", cabinet.id, 4),
                ("I305", cabinet.id, 3),
                ("I603", cabinet.id, 3),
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
                ("I3", "I3-1", False),
                ("I3", "I3-2", False),
                ("PC1", "PC1-1", False),
                ("PC1", "PC1-2", False),
                ("PC2", "PC2-1", False),
                ("PC2", "PC2-2", False),
                ("I2", "I2-1", False),
                ("I2", "I2-2", False),
                ("I103", "I103-1", False),
                ("I103", "I103-2", False),
                ("I104", "I104-1", False),
                ("I104", "I104-2", False),
                ("I203", "I203-1", False),
                ("I207B", "I207B-1", False),
                ("I304", "I304-1", False),
                ("I317", "I317-1", False),
                ("I317", "I317-2", False),
                ("I318", "I318-1", False),
                ("I318", "I318-2", False),
                ("I320", "I320-1", False),
                ("I413", "I413-1", False),
                ("I416", "I416-1", False),
                ("I416", "I416-2", False),
                ("I417", "I417-1", False),
                ("I417", "I417-2", False),
                ("I502", "I502-1", False),
                ("I100", "I100-1", False),
                ("I100", "I100-2", False),
                ("I415", "I415-1", False),
                ("I415", "I415-2", False),
                ("I726", "I726-1", False),
                ("I726", "I726-2", False),
                ("I101", "I101-1", False),
                ("I101", "I101-2", False),
                ("I102", "I102-1", False),
                ("I102", "I102-2", False),
                ("I202", "I202-1", False),
                ("I210", "I210-1", False),
                ("I210", "I210-2", False),
                ("I303", "I303-1", False),
                ("I403", "I403-1", False),
                ("I501", "I501-1", False),
                ("I601", "I601-1", False),
                ("I701", "I701-1", False),
                ("I001", "I001-1", False),
                ("I002", "I002-1", False),
                ("I105", "I105-1", False),
                ("I106", "I106-1", False),
                ("I201", "I201-1", False),
                ("I204", "I204-1", False),
                ("I301", "I301-1", False),
                ("I302", "I302-1", False),
                ("I305", "I305-1", False),
                ("I401", "I401-1", False),
                ("I603", "I603-1", False),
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

            admin_email = os.environ.get("INITIAL_ADMIN_EMAIL", "admin@teszt.hu")

            users = [
                (
                    admin_email,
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
                ("kovacs.gabor@teszt.hu", "Kovács Gábor", "Password123", "Admin", None),
                (
                    "szabo.katalin@teszt.hu",
                    "Szabó Katalin",
                    "Password123",
                    "Director",
                    None,
                ),
                (
                    "toth.anna@teszt.hu",
                    "Tóth Anna",
                    "Password123",
                    "Receptionist",
                    "2345",
                ),
                (
                    "nagy.istvan@teszt.hu",
                    "Nagy István",
                    "Password123",
                    "Receptionist",
                    "3456",
                ),
                (
                    "horvath.eszter@teszt.hu",
                    "Horváth Eszter",
                    "Password123",
                    "Receptionist",
                    "4567",
                ),
                (
                    "varga.laszlo@teszt.hu",
                    "Varga László",
                    "Password123",
                    "Instructor",
                    None,
                ),
                (
                    "kiss.julia@teszt.hu",
                    "Kiss Júlia",
                    "Password123",
                    "Instructor",
                    None,
                ),
                (
                    "molnar.tamas@teszt.hu",
                    "Molnár Tamás",
                    "Password123",
                    "Instructor",
                    None,
                ),
                (
                    "nemeth.dora@teszt.hu",
                    "Németh Dóra",
                    "Password123",
                    "Instructor",
                    None,
                ),
                (
                    "farkas.balazs@teszt.hu",
                    "Farkas Balázs",
                    "Password123",
                    "Instructor",
                    None,
                ),
                (
                    "balogh.reka@teszt.hu",
                    "Balogh Réka",
                    "Password123",
                    "Instructor",
                    None,
                ),
                (
                    "papp.zoltan@teszt.hu",
                    "Papp Zoltán",
                    "Password123",
                    "Instructor",
                    None,
                ),
                (
                    "takacs.nora@teszt.hu",
                    "Takács Nóra",
                    "Password123",
                    "Instructor",
                    None,
                ),
                (
                    "juhasz.marton@teszt.hu",
                    "Juhász Márton",
                    "Password123",
                    "Instructor",
                    None,
                ),
                (
                    "lakatos.boglarka@teszt.hu",
                    "Lakatos Boglárka",
                    "Password123",
                    "Instructor",
                    None,
                ),
                (
                    "meszaros.daniel@teszt.hu",
                    "Mészáros Dániel",
                    "Password123",
                    "Instructor",
                    None,
                ),
                (
                    "olah.csilla@teszt.hu",
                    "Oláh Csilla",
                    "Password123",
                    "Instructor",
                    None,
                ),
                (
                    "simon.bence@teszt.hu",
                    "Simon Bence",
                    "Password123",
                    "Instructor",
                    None,
                ),
                (
                    "racz.viktoria@teszt.hu",
                    "Rácz Viktória",
                    "Password123",
                    "Instructor",
                    None,
                ),
                (
                    "fekete.adam@teszt.hu",
                    "Fekete Ádám",
                    "Password123",
                    "Instructor",
                    None,
                ),
                (
                    "szilagyi.hanna@teszt.hu",
                    "Szilágyi Hanna",
                    "Password123",
                    "Instructor",
                    None,
                ),
                (
                    "torok.gergo@teszt.hu",
                    "Török Gergő",
                    "Password123",
                    "Instructor",
                    None,
                ),
                (
                    "feher.petra@teszt.hu",
                    "Fehér Petra",
                    "Password123",
                    "Instructor",
                    None,
                ),
                (
                    "gulyas.andras@teszt.hu",
                    "Gulyás András",
                    "Password123",
                    "Instructor",
                    None,
                ),
                (
                    "kocsis.emese@teszt.hu",
                    "Kocsis Emese",
                    "Password123",
                    "Instructor",
                    None,
                ),
                (
                    "bodnar.david@teszt.hu",
                    "Bodnár Dávid",
                    "Password123",
                    "Instructor",
                    None,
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

            db.session.flush()

            # Foglalások
            base_day = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)

            admin_user = User.query.filter_by(email=admin_email).first()
            admin_gabor = User.query.filter_by(email="kovacs.gabor@teszt.hu").first()
            director_feri = User.query.filter_by(email="foni.feri@teszt.hu").first()
            director_katalin = User.query.filter_by(
                email="szabo.katalin@teszt.hu"
            ).first()
            elod = User.query.filter_by(email="eloado.elod@teszt.hu").first()
            laszlo = User.query.filter_by(email="varga.laszlo@teszt.hu").first()
            julia = User.query.filter_by(email="kiss.julia@teszt.hu").first()
            tamas = User.query.filter_by(email="molnar.tamas@teszt.hu").first()
            dora = User.query.filter_by(email="nemeth.dora@teszt.hu").first()
            balazs = User.query.filter_by(email="farkas.balazs@teszt.hu").first()
            reka = User.query.filter_by(email="balogh.reka@teszt.hu").first()
            zoltan = User.query.filter_by(email="papp.zoltan@teszt.hu").first()
            nora = User.query.filter_by(email="takacs.nora@teszt.hu").first()
            marton = User.query.filter_by(email="juhasz.marton@teszt.hu").first()
            boglarka = User.query.filter_by(email="lakatos.boglarka@teszt.hu").first()
            daniel = User.query.filter_by(email="meszaros.daniel@teszt.hu").first()
            csilla = User.query.filter_by(email="olah.csilla@teszt.hu").first()
            bence = User.query.filter_by(email="simon.bence@teszt.hu").first()
            viktoria = User.query.filter_by(email="racz.viktoria@teszt.hu").first()

            if (
                Reservation.query.filter(Reservation.status != "maintenance").count()
                == 0
            ):
                reservations = [
                    (
                        elod.id,
                        "I1",
                        base_day + timedelta(days=-3, hours=8),
                        base_day + timedelta(days=-3, hours=10),
                        "completed",
                    ),
                    (
                        laszlo.id,
                        "PC0",
                        base_day + timedelta(days=-3, hours=10),
                        base_day + timedelta(days=-3, hours=12),
                        "completed",
                    ),
                    (
                        julia.id,
                        "I2",
                        base_day + timedelta(days=-2, hours=12),
                        base_day + timedelta(days=-2, hours=14),
                        "completed",
                    ),
                    (
                        tamas.id,
                        "I101",
                        base_day + timedelta(days=-2, hours=14),
                        base_day + timedelta(days=-2, hours=16),
                        "completed",
                    ),
                    (
                        dora.id,
                        "I415",
                        base_day + timedelta(days=-1, hours=8),
                        base_day + timedelta(days=-1, hours=10),
                        "completed",
                    ),
                    (
                        balazs.id,
                        "PC1",
                        base_day + timedelta(days=-1, hours=10),
                        base_day + timedelta(days=-1, hours=12),
                        "completed",
                    ),
                    (
                        elod.id,
                        "I1",
                        base_day + timedelta(hours=8),
                        base_day + timedelta(hours=10),
                        "active",
                    ),
                    (
                        reka.id,
                        "PC0",
                        base_day + timedelta(hours=10),
                        base_day + timedelta(hours=12),
                        "active",
                    ),
                    (
                        zoltan.id,
                        "I3",
                        base_day + timedelta(hours=12),
                        base_day + timedelta(hours=14),
                        "active",
                    ),
                    (
                        director_feri.id,
                        "I002",
                        base_day + timedelta(hours=14),
                        base_day + timedelta(hours=16),
                        "active",
                    ),
                    (
                        nora.id,
                        "I102",
                        base_day + timedelta(hours=16),
                        base_day + timedelta(hours=18),
                        "active",
                    ),
                    (
                        marton.id,
                        "I100",
                        base_day + timedelta(days=1, hours=8),
                        base_day + timedelta(days=1, hours=10),
                        "active",
                    ),
                    (
                        boglarka.id,
                        "PC2",
                        base_day + timedelta(days=1, hours=10),
                        base_day + timedelta(days=1, hours=12),
                        "pending",
                    ),
                    (
                        daniel.id,
                        "I210",
                        base_day + timedelta(days=1, hours=14),
                        base_day + timedelta(days=1, hours=16),
                        "pending",
                    ),
                    (
                        csilla.id,
                        "I104",
                        base_day + timedelta(days=2, hours=10),
                        base_day + timedelta(days=2, hours=12),
                        "pending",
                    ),
                    (
                        bence.id,
                        "I726",
                        base_day + timedelta(days=2, hours=12),
                        base_day + timedelta(days=2, hours=14),
                        "active",
                    ),
                    (
                        viktoria.id,
                        "I202",
                        base_day + timedelta(days=3, hours=10),
                        base_day + timedelta(days=3, hours=12),
                        "pending",
                    ),
                    (
                        director_katalin.id,
                        "I106",
                        base_day + timedelta(days=4, hours=9),
                        base_day + timedelta(days=4, hours=11),
                        "active",
                    ),
                    (
                        laszlo.id,
                        "I103",
                        base_day + timedelta(days=1, hours=12),
                        base_day + timedelta(days=1, hours=14),
                        "cancelled",
                    ),
                    (
                        julia.id,
                        "I317",
                        base_day + timedelta(days=2, hours=14),
                        base_day + timedelta(days=2, hours=16),
                        "cancelled",
                    ),
                ]

                for user_id, room_id, start_time, end_time, status in reservations:
                    db.session.add(
                        Reservation(
                            user_id=user_id,
                            room_id=room_id,
                            start_time=start_time,
                            end_time=end_time,
                            status=status,
                        )
                    )

            if Reservation.query.filter_by(status="maintenance").count() == 0:
                maintenance_windows = [
                    (
                        admin_user.id,
                        "PC0",
                        base_day + timedelta(days=-5, hours=8),
                        base_day + timedelta(days=-5, hours=12),
                    ),
                    (
                        admin_gabor.id,
                        "I1",
                        base_day + timedelta(days=-4, hours=14),
                        base_day + timedelta(days=-4, hours=18),
                    ),
                    (
                        admin_user.id,
                        "I104",
                        base_day + timedelta(days=2, hours=9),
                        base_day + timedelta(days=2, hours=13),
                    ),
                    (
                        admin_gabor.id,
                        "PC1",
                        base_day + timedelta(days=3, hours=8),
                        base_day + timedelta(days=3, hours=12),
                    ),
                    (
                        admin_user.id,
                        "I415",
                        base_day + timedelta(days=4, hours=13),
                        base_day + timedelta(days=4, hours=17),
                    ),
                    (
                        director_feri.id,
                        "I2",
                        base_day + timedelta(days=5, hours=8),
                        base_day + timedelta(days=5, hours=14),
                    ),
                    (
                        admin_gabor.id,
                        "I203",
                        base_day + timedelta(days=6, hours=10),
                        base_day + timedelta(days=6, hours=15),
                    ),
                ]

                for user_id, room_id, start_time, end_time in maintenance_windows:
                    db.session.add(
                        Reservation(
                            user_id=user_id,
                            room_id=room_id,
                            start_time=start_time,
                            end_time=end_time,
                            status="maintenance",
                        )
                    )

            # Hibajegyek
            issue_tickets = [
                (
                    "PC0",
                    elod.id,
                    "A projektor képe vibrál",
                    "Bekapcsolás után 10 perccel a projektor képe időnként elmegy "
                    "és vibrál, HDMI kábel csere szükséges lehet.",
                    "open",
                ),
                (
                    "I1",
                    laszlo.id,
                    "Vezeték nélküli mikrofon lemerült",
                    "Az előadótermi kézi mikrofon akkumulátora "
                    "nem töltődik a dokkolóban.",
                    "in_progress",
                ),
                (
                    "I2",
                    julia.id,
                    "3-as munkaállomás nem indul",
                    "A terem bal hátsó sorában lévő 3-as számú számítógép "
                    "bekapcsoláskor nem ad képet.",
                    "open",
                ),
                (
                    "I102",
                    tamas.id,
                    "Kifogyott táblafilcek",
                    "A fehértáblához tartozó összes fekete és kék filc "
                    "kifogyott, pótlásuk szükséges.",
                    "resolved",
                ),
                (
                    "PC1",
                    balazs.id,
                    "Hálózati kapcsolat akadozik",
                    "Több gépen is szakadozik az internetelérés gyakorlat közben.",
                    "in_progress",
                ),
                (
                    "I415",
                    dora.id,
                    "Projektor távirányító hiányzik",
                    "Az óra elején nem volt a tanári asztalon "
                    "a projektor távirányítója.",
                    "open",
                ),
                (
                    "I3",
                    reka.id,
                    "Billentyűzet hibás a 7-es gépen",
                    "A 7-es munkaállomás billentyűzetén több billentyű beragad.",
                    "resolved",
                ),
                (
                    "I100",
                    marton.id,
                    "Interaktív tábla kalibrációs hiba",
                    "Az interaktív tábla érintésérzékelése "
                    "el van csúszva a jobb szélen.",
                    "open",
                ),
                (
                    "I210",
                    daniel.id,
                    "Klíma túl hangosan zúg",
                    "A mennyezeti klímaberendezés erős zúgó "
                    "hangot ad ki működés közben.",
                    "open",
                ),
                (
                    "PC2",
                    boglarka.id,
                    "Hiányzó egér a 12-es gépnél",
                    "A 12-es számú számítógép mellől hiányzik az USB-s egér.",
                    "in_progress",
                ),
                (
                    "I105",
                    director_katalin.id,
                    "Nyomtató papírelakadás és toner csere",
                    "Az irodai nyomtató alacsony tonerszintet jelez, "
                    "valamint gyakran gyűri a papírt.",
                    "resolved",
                ),
                (
                    "I726",
                    bence.id,
                    "Hangszóró recseg magas hangerőn",
                    "Előadás közben a bal oldali falihangszóró torzít és recseg.",
                    "open",
                ),
                (
                    "I104",
                    csilla.id,
                    "Sötétítő roló elakadt",
                    "Az ablakon lévő egyik sötétítő rolót nem lehet teljesen lehúzni.",
                    "in_progress",
                ),
                (
                    "I318",
                    zoltan.id,
                    "Több gépen lejárt szoftverlicenc",
                    "A fejlesztőkörnyezet indításakor licencmegújítási "
                    "figyelmeztetés jelenik meg.",
                    "open",
                ),
                (
                    "I002",
                    director_feri.id,
                    "Webkamera képminősége homályos",
                    "A tárgyalóban lévő webkamera lencséje karcos vagy hibás, "
                    "videóhívásban életlen a kép.",
                    "resolved",
                ),
            ]

            for room_id, user_id, title, description, status in issue_tickets:
                if not IssueTicket.query.filter_by(
                    room_id=room_id, title=title
                ).first():
                    db.session.add(
                        IssueTicket(
                            room_id=room_id,
                            user_id=user_id,
                            title=title,
                            description=description,
                            status=status,
                        )
                    )

            db.session.commit()

            print("A kezdeti adatok ellenőrzése sikeres.")

        except Exception:
            db.session.rollback()
            raise


if __name__ == "__main__":
    seed_database()
