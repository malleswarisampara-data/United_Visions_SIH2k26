import os, sqlite3
from app import init_db, db, now

init_db()
c=db()
users=[
 ('9000000001','government','Demo Government','Government of Jharkhand'),
 ('9000000002','industry','Demo Industry','Jharkhand Infrastructure Industries'),
 ('9000000009','university','DemoUniversity','DemoUniversity'),
 ('9000000010','university','BIT Mesra','Birla Institute of Technology, Mesra'),
 ('9000000011','university','NIT Jamshedpur','National Institute of Technology Jamshedpur'),
 ('9000000012','university','Birsa Agricultural University','Birsa Agricultural University'),
 ('9000000013','university','IIT (ISM) Dhanbad','IIT (ISM) Dhanbad'),
 ('9000000014','university','Central University of Jharkhand','Central University of Jharkhand'),
 ('9000000015','citizen','Demo Citizen','Community Member'),
]
for mobile,role,name,org in users:
    c.execute('INSERT OR IGNORE INTO users(mobile,role,name,organization,language,created_at) VALUES(?,?,?,?,?,?)',(mobile,role,name,org,'English',now()))
c.commit(); c.close()
print('Demo accounts seeded. OTP for every account: 123456')
print('Government: 9000000001')
print('Industry:   9000000002')
print('Universities: 9000000009-9000000014')
print('Citizen:    9000000015')
