"""One-time demo data seed. Run: python seed_demo.py"""
import sys, os, random, json, uuid, string
from datetime import datetime, timedelta
sys.path.insert(0, os.path.dirname(__file__))

from backend.app import create_app
from backend.models.database import db
from backend.models.user import User
from backend.models.booking import Booking, BookingStatus, generate_reference

app = create_app()

DEMO_USERS = [  # made-up people at made-up companies (.example addresses can never be real); the demo's login card names the first
    {'first_name': 'Alex',     'last_name': 'Morgan',     'email': 'alex.morgan@meridian-group.example',       'phone': '+442079460101',  'nationality': 'GB'},
    {'first_name': 'Sofia',    'last_name': 'Becker',     'email': 'sofia.becker@meridian-group.example',      'phone': '+492315550102',  'nationality': 'DE'},
    {'first_name': 'Omar',     'last_name': 'Haddad',     'email': 'omar.haddad@meridian-group.example',       'phone': '+97145550103',   'nationality': 'AE'},
    {'first_name': 'Priya',    'last_name': 'Sharma',     'email': 'priya.sharma@atlas-consulting.example',    'phone': '+912255550104',  'nationality': 'IN'},
    {'first_name': 'Daniel',   'last_name': 'Okoye',      'email': 'daniel.okoye@atlas-consulting.example',    'phone': '+2348055550105', 'nationality': 'NG'},
    {'first_name': 'Grace',    'last_name': 'Kim',        'email': 'grace.kim@atlas-consulting.example',       'phone': '+12125550106',   'nationality': 'US'},
    {'first_name': 'Lucas',    'last_name': 'Martin',     'email': 'lucas.martin@lumen-energy.example',        'phone': '+33155550107',   'nationality': 'FR'},
    {'first_name': 'Mei',      'last_name': 'Tanaka',     'email': 'mei.tanaka@lumen-energy.example',          'phone': '+81355550108',   'nationality': 'JP'},
    {'first_name': 'Carlos',   'last_name': 'Mendes',     'email': 'carlos.mendes@vela-logistics.example',     'phone': '+551155550109',  'nationality': 'BR'},
    {'first_name': 'Emma',     'last_name': 'Johansson',  'email': 'emma.johansson@vela-logistics.example',    'phone': '+46855550110',   'nationality': 'SE'},
]

ROUTES = [  # a global mix, Europe first
    {'o': 'FRA', 'd': 'JFK', 'airlines': ['Lufthansa', 'United Airlines', 'Delta'],              'eco': (450,1100),  'biz': (2800,5200)},
    {'o': 'DUS', 'd': 'BCN', 'airlines': ['Eurowings', 'Iberia', 'Lufthansa'],                   'eco': (110,295),   'biz': (450,900)},
    {'o': 'MUC', 'd': 'SIN', 'airlines': ['Singapore Airlines', 'Lufthansa', 'Qatar Airways'],   'eco': (550,1200),  'biz': (3200,5800)},
    {'o': 'LHR', 'd': 'DXB', 'airlines': ['Emirates', 'British Airways'],                        'eco': (340,720),   'biz': (1800,3200)},
    {'o': 'CDG', 'd': 'NRT', 'airlines': ['Air France', 'Japan Airlines', 'ANA'],                'eco': (650,1250),  'biz': (3500,6500)},
    {'o': 'AMS', 'd': 'GRU', 'airlines': ['KLM', 'LATAM Airlines'],                              'eco': (600,1150),  'biz': (3000,5500)},
    {'o': 'LOS', 'd': 'LHR', 'airlines': ['British Airways', 'Virgin Atlantic'],                 'eco': (550,1100),  'biz': (3200,5500)},
    {'o': 'JFK', 'd': 'LHR', 'airlines': ['British Airways', 'Delta', 'Virgin Atlantic'],        'eco': (430,1050),  'biz': (2600,5000)},
    {'o': 'BER', 'd': 'IST', 'airlines': ['Turkish Airlines', 'Lufthansa'],                      'eco': (130,320),   'biz': (600,1200)},
    {'o': 'DXB', 'd': 'BOM', 'airlines': ['Emirates', 'Air India', 'IndiGo'],                    'eco': (160,380),   'biz': (800,1600)},
]

IATA_PREFIX = {
    'British Airways': 'BA', 'Air Peace': 'P4', 'Virgin Atlantic': 'VS',
    'Emirates': 'EK', 'Turkish Airlines': 'TK', 'United Airlines': 'UA',
    'Delta': 'DL', 'Air France': 'AF', 'KLM': 'KL', 'Ethiopian Airlines': 'ET',
    'Qatar Airways': 'QR', 'Air Canada': 'AC', 'Lufthansa': 'LH', 'Eurowings': 'EW',
    'Iberia': 'IB', 'Singapore Airlines': 'SQ', 'Japan Airlines': 'JL', 'ANA': 'NH',
    'LATAM Airlines': 'LA', 'Air India': 'AI', 'IndiGo': '6E',
}

MARKUP_PCT = 0.08
SERVICE_FEE = 15.0
COMMISSION_PCT = 0.03

# 21 confirmed, 6 pending, 3 cancelled
STATUS_POOL = [BookingStatus.CONFIRMED]*21 + [BookingStatus.PENDING]*6 + [BookingStatus.CANCELLED]*3


def seed():
    with app.app_context():
        import bcrypt

        if User.query.filter(User.email.like('%@meridian-group.example')).first():
            print('[SEED] Demo data already seeded. Delete airfinder.db to re-seed.')
            return

        demo_hash = bcrypt.hashpw(b'Demo@2024!', bcrypt.gensalt()).decode('utf-8')
        users = []
        for ud in DEMO_USERS:
            u = User(
                email=ud['email'],
                password_hash=demo_hash,
                first_name=ud['first_name'],
                last_name=ud['last_name'],
                phone=ud['phone'],
                is_active=True,
                is_verified=True,
            )
            db.session.add(u)
            users.append(u)

        db.session.flush()  # assign user IDs before referencing them in bookings
        ud_by_id = {u.id: ud for u, ud in zip(users, DEMO_USERS)}

        statuses = STATUS_POOL[:]
        random.shuffle(statuses)

        for i in range(30):
            user = random.choice(users)
            route = random.choice(ROUTES)
            cabin = random.choices(['economy', 'business'], weights=[75, 25])[0]
            airline = random.choice(route['airlines'])

            fare_range = route['eco'] if cabin == 'economy' else route['biz']
            base_fare = round(random.uniform(*fare_range), 2)
            markup = round(base_fare * MARKUP_PCT, 2)
            total = round(base_fare + markup + SERVICE_FEE, 2)
            commission = round(base_fare * COMMISSION_PCT, 2)

            days_ago = random.randint(0, 90)
            created_at = datetime.utcnow() - timedelta(days=days_ago)
            dep_date = (created_at + timedelta(days=random.randint(3, 45))).strftime('%Y-%m-%d')

            prefix = IATA_PREFIX.get(airline, 'XX')
            flight_number = f"{prefix}{random.randint(100, 999)}"

            passengers_json = json.dumps([{
                'first_name': user.first_name,
                'last_name': user.last_name,
                'dob': '1985-06-15',
                'passport': f'A{random.randint(10000000, 99999999)}',
                'nationality': ud_by_id[user.id]['nationality'],
            }])

            b = Booking(
                id=str(uuid.uuid4()),
                reference=generate_reference(),
                user_id=user.id,
                flight_id=f'{route["o"]}-{route["d"]}-{flight_number}',
                origin=route['o'],
                destination=route['d'],
                departure_date=dep_date,
                airline=airline,
                flight_number=flight_number,
                cabin_class=cabin,
                passengers_json=passengers_json,
                passenger_count=1,
                base_fare_usd=base_fare,
                markup_usd=markup,
                service_fee_usd=SERVICE_FEE,
                baggage_fee_usd=0.0,
                seat_fee_usd=0.0,
                total_usd=total,
                commission_usd=commission,
                status=statuses[i],
                created_at=created_at,
            )
            db.session.add(b)

        db.session.commit()

        confirmed = sum(1 for s in statuses if s == BookingStatus.CONFIRMED)
        total_rev = sum(
            b.total_usd for b in Booking.query.filter_by(status=BookingStatus.CONFIRMED).all()
        )
        print(f'[SEED] {len(DEMO_USERS)} customers + 30 bookings created.')
        print(f'[SEED] {confirmed} confirmed | Revenue: ${total_rev:,.2f}')


if __name__ == '__main__':
    seed()
