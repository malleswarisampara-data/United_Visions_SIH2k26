import os, re, sqlite3, uuid
from datetime import datetime
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, jsonify, flash
from werkzeug.utils import secure_filename

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.environ.get('DATA_DIR', os.path.join(BASE_DIR, 'data'))
os.makedirs(DATA_DIR, exist_ok=True)
DB_PATH = os.environ.get('DB_PATH', os.path.join(DATA_DIR, 'portal.db'))
UPLOAD_DIR = os.environ.get('UPLOAD_DIR', os.path.join(BASE_DIR, 'static', 'uploads'))
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
os.makedirs(UPLOAD_DIR, exist_ok=True)

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'CHANGE-ME-before-public-demo-use-a-long-random-secret')
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024

# Hosting platforms provide PORT; SnapDeploy is configured to use 1024.
PORT = int(os.environ.get('PORT', '1024'))

ROLES = {'citizen', 'industry', 'university', 'government'}
LANGUAGES = ['English', 'Hindi', 'Nagpuri', 'Santhali', 'Mundari', 'Kurukh', 'Ho', 'Khortha']

# The workflow is intentionally explicit so the progress bar, notifications and permissions
# always use the same source of truth.
STAGES = [
    ('Problem Submitted', 'Problem'),
    ('AI Analysis', 'AI Analysis'),
    ('Government Validation', 'Government Validation'),
    ('University Assigned', 'University'),
    ('Team Formed', 'Team'),
    ('Proposal Submitted', 'Proposal'),
    ('Industry Agreement', 'Industry'),
    ('Government Funding', 'Funding'),
    ('Prototype Development', 'Prototype'),
    ('Testing & Validation', 'Testing'),
    ('Pilot Approval', 'Pilot'),
    ('Scale-up', 'Scale-up'),
    ('Final Implementation', 'Implementation'),
    ('Completed & Closed', 'Closure'),
]

STATUS_STAGE = {
    'Submitted - AI Analysed': 1,
    'Invalid - Returned': 2,
    'Validated - Awaiting University Selection': 3,
    'University Assigned': 4,
    'Team Formed': 5,
    'Industry Review': 6,
    'Industry Agreed': 7,
    'Government Review': 8,
    'Revision Requested': 8,
    'Funding Rejected': 8,
    'Funding Approved': 8,
    'Prototype Development': 9,
    'Testing & Validation': 10,
    'Testing Completed': 10,
    'Pilot On Hold': 11,
    'Pilot Approved': 11,
    'Scale-up': 12,
    'Final Implementation': 13,
    'Implemented & Closed': 14,
}

CATEGORY_KEYWORDS = {
    'Water Management': ['water','drinking','borewell','well','irrigation','flood','pond','jal','pani','पानी'],
    'Agriculture': ['farm','farmer','crop','soil','agriculture','seed','kisan','खेती','किसान'],
    'Healthcare': ['hospital','health','medicine','doctor','clinic','disease','ambulance','स्वास्थ्य','अस्पताल'],
    'Education': ['school','college','teacher','student','education','classroom','शिक्षा','विद्यालय'],
    'Sanitation': ['toilet','garbage','waste','drain','sanitation','sewage','स्वच्छता','कचरा'],
    'Environment': ['forest','pollution','plastic','tree','environment','climate','वन','प्रदूषण'],
    'Energy': ['electricity','power','solar','street light','energy','बिजली','सौर'],
    'Urban Development': ['road','bridge','traffic','street','drainage','urban','bus','parking','सड़क'],
    'Accessibility': ['disabled','wheelchair','accessible','ramps','blind','दिव्यांग'],
    'Rural Livelihoods': ['employment','livelihood','self help','job','income','रोजगार'],
    'Public Administration': ['certificate','government service','ration','pension','office','सेवा','प्रमाणपत्र'],
}

UNIVERSITY_EXPERTISE = {
    'Water Management': ['water','environment','civil','hydrology','irrigation'],
    'Agriculture': ['agriculture','soil','crop','farm','food'],
    'Healthcare': ['health','medical','biomedical','public health'],
    'Education': ['education','teaching','computer','social science'],
    'Sanitation': ['civil','environment','waste','water'],
    'Environment': ['environment','forest','ecology','climate'],
    'Energy': ['energy','electrical','solar','renewable'],
    'Urban Development': ['civil','urban','transport','architecture','infrastructure'],
    'Accessibility': ['computer','design','rehabilitation','engineering'],
    'Rural Livelihoods': ['management','social science','agriculture','economics'],
    'Public Administration': ['management','law','public policy','computer'],
}


def now():
    return datetime.now().strftime('%Y-%m-%d %H:%M:%S')


def db():
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    c.execute('PRAGMA foreign_keys=ON')
    return c


def init_db():
    c = db()
    c.executescript('''
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        mobile TEXT UNIQUE NOT NULL,
        role TEXT NOT NULL,
        name TEXT NOT NULL,
        organization TEXT,
        language TEXT DEFAULT 'English',
        created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS challenges(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        challenge_code TEXT UNIQUE NOT NULL,
        citizen_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        description TEXT NOT NULL,
        category TEXT,
        priority TEXT,
        location_text TEXT,
        latitude REAL,
        longitude REAL,
        status TEXT NOT NULL,
        validation_reason TEXT,
        university_id INTEGER,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY(citizen_id) REFERENCES users(id),
        FOREIGN KEY(university_id) REFERENCES users(id)
    );
    CREATE TABLE IF NOT EXISTS attachments(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        challenge_id INTEGER NOT NULL,
        original_name TEXT NOT NULL,
        stored_name TEXT NOT NULL,
        kind TEXT NOT NULL,
        created_at TEXT NOT NULL,
        FOREIGN KEY(challenge_id) REFERENCES challenges(id) ON DELETE CASCADE
    );
    CREATE TABLE IF NOT EXISTS teams(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        challenge_id INTEGER NOT NULL,
        university_id INTEGER NOT NULL,
        mentor_name TEXT NOT NULL,
        student_names TEXT NOT NULL,
        created_at TEXT NOT NULL,
        FOREIGN KEY(challenge_id) REFERENCES challenges(id) ON DELETE CASCADE,
        FOREIGN KEY(university_id) REFERENCES users(id)
    );
    CREATE TABLE IF NOT EXISTS proposals(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        challenge_id INTEGER UNIQUE NOT NULL,
        university_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        solution TEXT NOT NULL,
        budget REAL NOT NULL DEFAULT 0,
        duration_months INTEGER NOT NULL DEFAULT 1,
        expected_impact TEXT NOT NULL,
        status TEXT NOT NULL,
        government_note TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY(challenge_id) REFERENCES challenges(id) ON DELETE CASCADE,
        FOREIGN KEY(university_id) REFERENCES users(id)
    );
    CREATE TABLE IF NOT EXISTS collaborations(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        challenge_id INTEGER NOT NULL,
        industry_id INTEGER NOT NULL,
        contribution TEXT NOT NULL,
        status TEXT NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY(challenge_id) REFERENCES challenges(id) ON DELETE CASCADE,
        FOREIGN KEY(industry_id) REFERENCES users(id)
    );
    CREATE TABLE IF NOT EXISTS chat_messages(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        challenge_id INTEGER NOT NULL,
        sender_id INTEGER NOT NULL,
        recipient_role TEXT,
        message TEXT NOT NULL,
        created_at TEXT NOT NULL,
        FOREIGN KEY(challenge_id) REFERENCES challenges(id) ON DELETE CASCADE,
        FOREIGN KEY(sender_id) REFERENCES users(id)
    );
    CREATE TABLE IF NOT EXISTS milestones(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        challenge_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        description TEXT,
        due_date TEXT,
        status TEXT NOT NULL DEFAULT 'Pending',
        updated_at TEXT NOT NULL,
        FOREIGN KEY(challenge_id) REFERENCES challenges(id) ON DELETE CASCADE
    );
    CREATE TABLE IF NOT EXISTS notifications(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        message TEXT NOT NULL,
        challenge_id INTEGER,
        is_read INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL,
        FOREIGN KEY(user_id) REFERENCES users(id),
        FOREIGN KEY(challenge_id) REFERENCES challenges(id)
    );
    CREATE TABLE IF NOT EXISTS audit_events(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        challenge_id INTEGER NOT NULL,
        actor_id INTEGER,
        actor_role TEXT,
        event_type TEXT NOT NULL,
        status TEXT NOT NULL,
        message TEXT NOT NULL,
        created_at TEXT NOT NULL,
        FOREIGN KEY(challenge_id) REFERENCES challenges(id) ON DELETE CASCADE,
        FOREIGN KEY(actor_id) REFERENCES users(id)
    );
    ''')
    # Safe migrations for demo databases created by an older version.
    cols = {r['name'] for r in c.execute('PRAGMA table_info(proposals)').fetchall()}
    if 'approved_amount' not in cols:
        c.execute('ALTER TABLE proposals ADD COLUMN approved_amount REAL')
    c.commit()
    c.close()


@app.before_request
def boot():
    init_db()


def current_user():
    uid = session.get('user_id')
    if not uid:
        return None
    c = db(); u = c.execute('SELECT * FROM users WHERE id=?', (uid,)).fetchone(); c.close()
    return u


def role_required(role):
    def deco(fn):
        @wraps(fn)
        def wrap(*a, **kw):
            u = current_user()
            if not u or u['role'] != role:
                flash('Please login with the correct role.', 'error')
                return redirect(url_for('home'))
            return fn(*a, **kw)
        return wrap
    return deco


def notify(uid, title, message, cid=None):
    if not uid:
        return
    c = db(); c.execute('INSERT INTO notifications(user_id,title,message,challenge_id,created_at) VALUES(?,?,?,?,?)', (uid,title,message,cid,now())); c.commit(); c.close()


def notify_role(role, title, message, cid=None):
    c = db(); ids = c.execute('SELECT id FROM users WHERE role=?', (role,)).fetchall(); c.close()
    for r in ids:
        notify(r['id'], title, message, cid)


def log_event(challenge_id, event_type, status, message, actor=None):
    role = actor['role'] if actor else 'system'
    aid = actor['id'] if actor else None
    c = db(); c.execute('INSERT INTO audit_events(challenge_id,actor_id,actor_role,event_type,status,message,created_at) VALUES(?,?,?,?,?,?,?)', (challenge_id,aid,role,event_type,status,message,now())); c.commit(); c.close()


def set_status(challenge_id, status, message, actor=None):
    c = db(); c.execute('UPDATE challenges SET status=?,updated_at=? WHERE id=?', (status,now(),challenge_id)); c.commit(); c.close()
    log_event(challenge_id, 'workflow', status, message, actor)


def repair_university_assignment_for_login(u):
    """Keep university assignments attached to the account used for login.

    Older demo databases can contain a university created from a typed name
    (for example organization='DemoUniversity') while the current login account
    has name='DemoUniversity'.  In that case the challenge is technically assigned
    to the older row, so the dashboard appears empty.  This one-time reconciliation
    safely links matching university accounts before loading the dashboard.
    """
    if not u or u['role'] != 'university':
        return
    name=(u['name'] or '').strip().lower()
    org=(u['organization'] or '').strip().lower()
    if not name and not org:
        return
    c=db()
    # Only reconcile when the current account has no direct assignment.
    direct=c.execute('SELECT id FROM challenges WHERE university_id=? LIMIT 1',(u['id'],)).fetchone()
    if direct:
        c.close(); return
    candidates=[]
    if name:
        candidates.append(name)
    if org and org not in candidates:
        candidates.append(org)
    if not candidates:
        c.close(); return
    matched_ids=set()
    for key in candidates:
        rows=c.execute(
            "SELECT id FROM users WHERE role='university' AND id<>? AND (LOWER(name)=? OR LOWER(COALESCE(organization,''))=? OR LOWER(name) LIKE ? OR LOWER(COALESCE(organization,'')) LIKE ?)",
            (u['id'],key,key,f'%{key}%',f'%{key}%')
        ).fetchall()
        matched_ids.update(r['id'] for r in rows)
    if not matched_ids:
        c.close(); return
    placeholders=','.join('?' for _ in matched_ids)
    rows=c.execute(f'SELECT id FROM challenges WHERE university_id IN ({placeholders})',(tuple(matched_ids))).fetchall()
    if rows:
        c.execute(f'UPDATE challenges SET university_id=? WHERE university_id IN ({placeholders})',(u['id'],*matched_ids))
        # Move unread assignment notifications to the logged-in account as well.
        c.execute(f'UPDATE notifications SET user_id=? WHERE user_id IN ({placeholders}) AND is_read=0',(u['id'],*matched_ids))
        c.commit()
    c.close()


def create_or_find_university(typed_name):
    name = (typed_name or '').strip()
    if not name:
        return None, None
    c = db()
    uni = c.execute("SELECT * FROM users WHERE role='university' AND (LOWER(name)=LOWER(?) OR LOWER(COALESCE(organization,''))=LOWER(?) OR LOWER(name) LIKE LOWER(?) OR LOWER(COALESCE(organization,'')) LIKE LOWER(?)) ORDER BY id LIMIT 1", (name,name,f'%{name}%',f'%{name}%')).fetchone()
    if uni:
        c.close(); return uni, None
    import secrets
    mobile = None
    for _ in range(50):
        candidate = '8' + ''.join(str(secrets.randbelow(10)) for _ in range(9))
        if not c.execute('SELECT 1 FROM users WHERE mobile=?', (candidate,)).fetchone():
            mobile = candidate; break
    if not mobile:
        c.close(); return None, None
    uid = c.execute('INSERT INTO users(mobile,role,name,organization,language,created_at) VALUES(?,?,?,?,?,?)', (mobile,'university','University Coordinator',name,'English',now())).lastrowid
    c.commit(); uni = c.execute('SELECT * FROM users WHERE id=?', (uid,)).fetchone(); c.close()
    return uni, mobile


def classify_problem(text):
    t = (text or '').lower()
    scores = {k: sum(1 for w in ws if w.lower() in t) for k,ws in CATEGORY_KEYWORDS.items()}
    category = max(scores, key=scores.get) if max(scores.values() or [0]) else 'General Societal Issue'
    score = scores.get(category, 0)
    priority = 'High' if any(x in t for x in ['urgent','critical','unsafe','emergency']) or score >= 3 else 'Medium' if score else 'Low'
    return category, priority


def recommend_universities(category, description=''):
    t = (description or '').lower(); keys = UNIVERSITY_EXPERTISE.get(category, [])
    c = db(); rows = c.execute("SELECT id,name,organization FROM users WHERE role='university'").fetchall(); c.close()
    scored = []
    for r in rows:
        org = (r['organization'] or r['name']).lower(); score = sum(1 for k in keys if k in org or k in t)
        scored.append((score,r))
    scored.sort(key=lambda x: (-x[0], (x[1]['organization'] or x[1]['name']).lower()))
    return [x[1] for x in scored[:8]]


def safe_upload(f, allowed):
    if not f or not f.filename: return None
    ext = f.filename.rsplit('.',1)[-1].lower() if '.' in f.filename else ''
    if ext not in allowed: raise ValueError('Unsupported file type: .' + ext)
    name = secure_filename(uuid.uuid4().hex + '.' + ext); f.save(os.path.join(UPLOAD_DIR,name)); return name


@app.context_processor
def globals_():
    u = current_user(); unread = 0
    if u:
        c = db(); unread = c.execute('SELECT COUNT(*) n FROM notifications WHERE user_id=? AND is_read=0', (u['id'],)).fetchone()['n']; c.close()
    return {'current_user':u,'languages':LANGUAGES,'unread_notifications':unread,'workflow_stages':STAGES}


@app.route('/')
def home(): return render_template('index.html')


@app.route('/login/<role>', methods=['GET','POST'])
def login(role):
    if role not in ROLES: return redirect(url_for('home'))
    if request.method == 'POST':
        mobile = re.sub(r'\D','',request.form.get('mobile','')); name = request.form.get('name','').strip(); org = request.form.get('organization','').strip(); language = request.form.get('language','English')
        if len(mobile) != 10 or not name:
            flash('Enter a valid 10-digit mobile number and name.','error'); return render_template('login.html',role=role)
        c = db(); ex = c.execute('SELECT * FROM users WHERE mobile=?',(mobile,)).fetchone()
        if ex and ex['role'] != role:
            c.close(); flash('This mobile number is already registered under another role.','error'); return render_template('login.html',role=role)
        if ex: uid = ex['id']; c.execute('UPDATE users SET name=?,organization=?,language=? WHERE id=?',(name,org,language,uid))
        else: uid = c.execute('INSERT INTO users(mobile,role,name,organization,language,created_at) VALUES(?,?,?,?,?,?)',(mobile,role,name,org,language,now())).lastrowid
        c.commit(); c.close(); session['pending_user_id']=uid; session['demo_otp']='123456'; return redirect(url_for('verify_otp'))
    return render_template('login.html',role=role)


@app.route('/verify-otp', methods=['GET','POST'])
def verify_otp():
    if 'pending_user_id' not in session: return redirect(url_for('home'))
    if request.method == 'POST':
        if request.form.get('otp','').strip() != session.get('demo_otp'):
            flash('Incorrect OTP. Demo OTP is 123456.','error'); return render_template('otp.html')
        session['user_id'] = session.pop('pending_user_id'); session.pop('demo_otp',None); return redirect(url_for('dashboard'))
    return render_template('otp.html')


@app.route('/logout')
def logout(): session.clear(); return redirect(url_for('home'))


@app.route('/set-language', methods=['POST'])
def set_language():
    u = current_user(); lang = (request.json or {}).get('language','English')
    if not u: return jsonify(ok=False),401
    if lang not in LANGUAGES: return jsonify(ok=False,error='Unsupported language'),400
    c = db(); c.execute('UPDATE users SET language=? WHERE id=?',(lang,u['id'])); c.commit(); c.close(); return jsonify(ok=True,language=lang)


@app.route('/dashboard')
def dashboard():
    u = current_user()
    if not u: return redirect(url_for('home'))
    if u['role']=='university':
        repair_university_assignment_for_login(u)
    c = db()
    if u['role']=='citizen': challenges=c.execute('SELECT * FROM challenges WHERE citizen_id=? ORDER BY updated_at DESC',(u['id'],)).fetchall()
    elif u['role']=='university': challenges=c.execute('SELECT * FROM challenges WHERE university_id=? ORDER BY updated_at DESC',(u['id'],)).fetchall()
    elif u['role']=='government': challenges=c.execute('SELECT * FROM challenges ORDER BY updated_at DESC').fetchall()
    else:
        challenges=c.execute("SELECT DISTINCT ch.* FROM challenges ch JOIN proposals p ON p.challenge_id=ch.id LEFT JOIN collaborations co ON co.challenge_id=ch.id WHERE co.industry_id=? OR p.status IN ('Industry Review','Industry Agreed','Government Review','Funding Approved','Prototype Development','Testing & Validation','Testing Completed','Pilot Approved','Scale-up','Final Implementation','Implemented & Closed') ORDER BY ch.updated_at DESC",(u['id'],)).fetchall()
    notes=c.execute('SELECT * FROM notifications WHERE user_id=? ORDER BY created_at DESC LIMIT 10',(u['id'],)).fetchall(); c.close()
    return render_template('dashboard.html',challenges=challenges,notifications=notes)


@app.route('/notifications/read', methods=['POST'])
def read_notifications():
    u=current_user()
    if not u:return jsonify(ok=False),401
    c=db(); c.execute('UPDATE notifications SET is_read=1 WHERE user_id=?',(u['id'],)); c.commit(); c.close(); return jsonify(ok=True)


@app.route('/challenge/new', methods=['GET','POST'])
@role_required('citizen')
def new_challenge():
    if request.method=='POST':
        title=request.form.get('title','').strip(); desc=request.form.get('description','').strip(); loc=request.form.get('location_text','').strip(); lat=request.form.get('latitude') or None; lon=request.form.get('longitude') or None
        if not title or not desc: flash('Title and description are required.','error'); return render_template('challenge_new.html')
        cat,pri=classify_problem(title+' '+desc); code=f"CH-{datetime.now():%y%m%d}-{uuid.uuid4().hex[:5].upper()}"; c=db()
        cid=c.execute('INSERT INTO challenges(challenge_code,citizen_id,title,description,category,priority,location_text,latitude,longitude,status,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',(code,current_user()['id'],title,desc,cat,pri,loc,float(lat) if lat else None,float(lon) if lon else None,'Submitted - AI Analysed',now(),now())).lastrowid
        try:
            allowed={'photos':({'png','jpg','jpeg','webp'},'photo'),'videos':({'mp4','mov','webm'},'video'),'documents':({'pdf','doc','docx'},'document')}
            for field,(exts,kind) in allowed.items():
                for f in request.files.getlist(field):
                    if f and f.filename:
                        stored=safe_upload(f,exts); c.execute('INSERT INTO attachments(challenge_id,original_name,stored_name,kind,created_at) VALUES(?,?,?,?,?)',(cid,f.filename,stored,kind,now()))
        except ValueError as e:
            c.rollback(); c.close(); flash(str(e),'error'); return render_template('challenge_new.html')
        c.commit(); c.close(); notify_role('government','New challenge submitted',f'{code}: {title}',cid); log_event(cid,'submission','Submitted - AI Analysed','Citizen submitted the challenge; AI category and priority were generated.',current_user()); flash(f'{code} submitted successfully.','success'); return redirect(url_for('challenge_detail',challenge_id=cid))
    return render_template('challenge_new.html')


@app.route('/challenge/<int:challenge_id>')
def challenge_detail(challenge_id):
    u=current_user()
    if not u:return redirect(url_for('home'))
    c=db(); ch=c.execute('''SELECT ch.*, cu.name citizen_name, cu.mobile citizen_mobile, un.name university_name, un.organization university_org FROM challenges ch JOIN users cu ON cu.id=ch.citizen_id LEFT JOIN users un ON un.id=ch.university_id WHERE ch.id=?''',(challenge_id,)).fetchone()
    if not ch:c.close();return 'Challenge not found',404
    attachments=c.execute('SELECT * FROM attachments WHERE challenge_id=?',(challenge_id,)).fetchall(); proposal=c.execute('SELECT * FROM proposals WHERE challenge_id=?',(challenge_id,)).fetchone(); team=c.execute('SELECT * FROM teams WHERE challenge_id=? ORDER BY id DESC LIMIT 1',(challenge_id,)).fetchone(); milestones=c.execute('SELECT * FROM milestones WHERE challenge_id=? ORDER BY id',(challenge_id,)).fetchall(); collaborations=c.execute('SELECT co.*,u.name industry_name,u.organization industry_org FROM collaborations co JOIN users u ON u.id=co.industry_id WHERE co.challenge_id=? ORDER BY co.id DESC',(challenge_id,)).fetchall(); chats=c.execute('SELECT m.*,u.name sender_name,u.role sender_role FROM chat_messages m JOIN users u ON u.id=m.sender_id WHERE m.challenge_id=? ORDER BY m.id',(challenge_id,)).fetchall(); events=c.execute('SELECT ae.*,u.name actor_name FROM audit_events ae LEFT JOIN users u ON u.id=ae.actor_id WHERE ae.challenge_id=? ORDER BY ae.id DESC',(challenge_id,)).fetchall(); universities=recommend_universities(ch['category'],ch['description']) if u['role']=='government' else []
    c.close()
    allowed=(u['role']=='government' or ch['citizen_id']==u['id'] or ch['university_id']==u['id'] or any(x['industry_id']==u['id'] for x in collaborations) or (u['role']=='industry' and proposal and proposal['status'] in {'Industry Review','Industry Agreed','Government Review','Funding Approved','Prototype Development','Testing & Validation','Testing Completed','Pilot Approved','Scale-up','Final Implementation','Implemented & Closed','Revision Requested','Funding Rejected'}))
    if not allowed:return 'You are not authorized to view this challenge.',403
    stage_index=STATUS_STAGE.get(ch['status'],2)
    completed_count=sum(1 for m in milestones if m['status']=='Completed')
    return render_template('challenge_detail.html',c=ch,attachments=attachments,proposal=proposal,team=team,milestones=milestones,collaborations=collaborations,chats=chats,events=events,recommended_universities=universities,stage_index=stage_index,completed_count=completed_count)


@app.route('/government/challenge/<int:challenge_id>/validate',methods=['POST'])
@role_required('government')
def validate_challenge(challenge_id):
    decision=request.form.get('decision'); reason=request.form.get('reason','').strip(); c=db(); ch=c.execute('SELECT * FROM challenges WHERE id=?',(challenge_id,)).fetchone(); c.close()
    if not ch:return 'Not found',404
    if decision not in {'valid','invalid'}:flash('Invalid choice.','error');return redirect(url_for('challenge_detail',challenge_id=challenge_id))
    if decision=='invalid' and not reason:flash('Reason is required for Invalid.','error');return redirect(url_for('challenge_detail',challenge_id=challenge_id))
    status='Validated - Awaiting University Selection' if decision=='valid' else 'Invalid - Returned'
    c=db();c.execute('UPDATE challenges SET status=?,validation_reason=?,updated_at=? WHERE id=?',(status,reason if decision=='invalid' else None,now(),challenge_id));c.commit();c.close()
    log_event(challenge_id,'government_validation',status,'Government marked the challenge '+('VALID and opened university assignment.' if decision=='valid' else 'INVALID and returned it with a reason.'),current_user())
    notify(ch['citizen_id'],'Government validation',f"{ch['challenge_code']}: {status}.",challenge_id)
    if decision=='valid': notify(ch['citizen_id'],'University selection opened',f"Government approved the problem. University assignment is now available.",challenge_id)
    return redirect(url_for('challenge_detail',challenge_id=challenge_id))


@app.route('/government/challenge/<int:challenge_id>/assign-university',methods=['POST'])
@role_required('government')
def assign_university(challenge_id):
    uid=request.form.get('university_id',type=int); typed_name=request.form.get('university_name','').strip(); c=db(); ch=c.execute('SELECT * FROM challenges WHERE id=?',(challenge_id,)).fetchone(); uni=None; generated_mobile=None
    if uid: uni=c.execute("SELECT * FROM users WHERE id=? AND role='university'",(uid,)).fetchone()
    c.close()
    if not uni and typed_name: uni,generated_mobile=create_or_find_university(typed_name)
    if not ch or not uni: flash('Please select a recommended university or type a university name.','error'); return redirect(url_for('challenge_detail',challenge_id=challenge_id))
    if ch['university_id']:
        flash('University assignment is already locked. It cannot be replaced during the active workflow.','error')
        return redirect(url_for('challenge_detail',challenge_id=challenge_id))
    c=db();c.execute("UPDATE challenges SET university_id=?,status='University Assigned',updated_at=? WHERE id=?",(uni['id'],now(),challenge_id));c.commit();c.close()
    org=uni['organization'] or uni['name']
    log_event(challenge_id,'university_assignment','University Assigned',f'Government assigned {org}. Assignment is now locked until an authorized workflow action changes it.',current_user())
    notify(uni['id'],'New challenge assigned','You have been assigned as the university partner for '+ch['challenge_code']+'.',challenge_id)
    notify(ch['citizen_id'],'University assigned',f'{org} has been assigned to {ch["challenge_code"]}.',challenge_id)
    notify_role('industry','University assigned',f'{org} is now the university partner for {ch["challenge_code"]}. Industry will be notified when the proposal is submitted.',challenge_id)
    notify_role('government','University assignment recorded',f'{ch["challenge_code"]}: {org} is the assigned university.',challenge_id)
    if generated_mobile: flash(f'{org} added as a demo partner. University login mobile: {generated_mobile} | OTP: 123456','success')
    else: flash(f'{org} assigned successfully. The assignment is now locked and visibly marked Assigned.','success')
    return redirect(url_for('challenge_detail',challenge_id=challenge_id))


@app.route('/university/challenge/<int:challenge_id>/team',methods=['POST'])
@role_required('university')
def create_team(challenge_id):
    u=current_user(); mentor=request.form.get('mentor_name','').strip(); students=request.form.get('student_names','').strip(); c=db(); ch=c.execute('SELECT * FROM challenges WHERE id=? AND university_id=?',(challenge_id,u['id'])).fetchone()
    if not ch:c.close();return 'Unauthorized',403
    if not mentor or not students:c.close();flash('Mentor and student names are required.','error');return redirect(url_for('challenge_detail',challenge_id=challenge_id))
    exists=c.execute('SELECT id FROM teams WHERE challenge_id=?',(challenge_id,)).fetchone()
    if exists:c.execute('UPDATE teams SET mentor_name=?,student_names=? WHERE id=?',(mentor,students,exists['id']))
    else:c.execute('INSERT INTO teams(challenge_id,university_id,mentor_name,student_names,created_at) VALUES(?,?,?,?,?)',(challenge_id,u['id'],mentor,students,now()))
    c.execute("UPDATE challenges SET status='Team Formed',updated_at=? WHERE id=?",(now(),challenge_id));c.commit();c.close();log_event(challenge_id,'team','Team Formed','University formed the project team.',u);notify(ch['citizen_id'],'University team formed',f'A university team is working on {ch["challenge_code"]}.',challenge_id);notify_role('government','University team formed',f'{ch["challenge_code"]}: university team is ready for proposal.',challenge_id);return redirect(url_for('challenge_detail',challenge_id=challenge_id))


@app.route('/university/challenge/<int:challenge_id>/proposal',methods=['POST'])
@role_required('university')
def create_proposal(challenge_id):
    u=current_user(); title=request.form.get('title','').strip(); sol=request.form.get('solution','').strip(); budget=request.form.get('budget',type=float); duration=request.form.get('duration_months',type=int); impact=request.form.get('expected_impact','').strip(); c=db(); ch=c.execute('SELECT * FROM challenges WHERE id=? AND university_id=?',(challenge_id,u['id'])).fetchone()
    if not ch:c.close();return 'Unauthorized',403
    if ch['status'] not in {'University Assigned','Team Formed','Industry Review','Revision Requested','Funding Rejected'}:c.close();flash('Proposal editing is locked at the current stage.','error');return redirect(url_for('challenge_detail',challenge_id=challenge_id))
    if not title or not sol or budget is None or duration is None or duration < 1 or not impact:c.close();flash('Complete all proposal fields.','error');return redirect(url_for('challenge_detail',challenge_id=challenge_id))
    ex=c.execute('SELECT id FROM proposals WHERE challenge_id=?',(challenge_id,)).fetchone()
    if ex:c.execute("UPDATE proposals SET title=?,solution=?,budget=?,duration_months=?,expected_impact=?,status='Industry Review',government_note=NULL,updated_at=? WHERE challenge_id=?",(title,sol,budget,duration,impact,now(),challenge_id))
    else:c.execute("INSERT INTO proposals(challenge_id,university_id,title,solution,budget,duration_months,expected_impact,status,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?)",(challenge_id,u['id'],title,sol,budget,duration,impact,'Industry Review',now(),now()))
    c.execute("UPDATE challenges SET status='Industry Review',updated_at=? WHERE id=?",(now(),challenge_id));c.commit();c.close()
    log_event(challenge_id,'proposal','Industry Review','University submitted the technical proposal to industry partners.',u)
    notify_role('industry','University proposal ready',f'{ch["challenge_code"]}: {title}. Please review and respond.',challenge_id);notify_role('government','University proposal submitted',f'{ch["challenge_code"]}: proposal is under Industry Review.',challenge_id);notify(ch['citizen_id'],'University proposal submitted',f'The university submitted a solution proposal for {ch["challenge_code"]}.',challenge_id)
    flash('Proposal sent to Industry.','success');return redirect(url_for('challenge_detail',challenge_id=challenge_id))


@app.route('/industry/challenge/<int:challenge_id>/collaborate',methods=['POST'])
@role_required('industry')
def collaborate(challenge_id):
    u=current_user(); contribution=request.form.get('contribution','').strip(); decision=request.form.get('decision','agree'); c=db(); ch=c.execute('SELECT * FROM challenges WHERE id=?',(challenge_id,)).fetchone(); p=c.execute('SELECT * FROM proposals WHERE challenge_id=?',(challenge_id,)).fetchone()
    if not ch or not p:c.close();return 'Proposal not found',404
    if not contribution:c.close();flash('Please describe how the industry will support the solution.','error');return redirect(url_for('challenge_detail',challenge_id=challenge_id))
    ex=c.execute('SELECT id FROM collaborations WHERE challenge_id=? AND industry_id=?',(challenge_id,u['id'])).fetchone(); status='Agreed' if decision=='agree' else 'Requested'
    if ex:c.execute('UPDATE collaborations SET contribution=?,status=?,updated_at=? WHERE id=?',(contribution,status,now(),ex['id']))
    else:c.execute('INSERT INTO collaborations(challenge_id,industry_id,contribution,status,created_at,updated_at) VALUES(?,?,?,?,?,?)',(challenge_id,u['id'],contribution,status,now(),now()))
    if status=='Agreed': c.execute("UPDATE proposals SET status='Industry Agreed',updated_at=? WHERE challenge_id=?",(now(),challenge_id)); c.execute("UPDATE challenges SET status='Industry Agreed',updated_at=? WHERE id=?",(now(),challenge_id))
    else: c.execute("UPDATE proposals SET status='Industry Review',updated_at=? WHERE challenge_id=?",(now(),challenge_id)); c.execute("UPDATE challenges SET status='Industry Review',updated_at=? WHERE id=?",(now(),challenge_id))
    c.commit();c.close()
    if status=='Agreed':
        log_event(challenge_id,'industry_agreement','Industry Agreed',f'{u["organization"] or u["name"]} agreed to support the university proposal.',u)
        notify(p['university_id'],'Industry AGREED',f'{u["organization"] or u["name"]} agreed. Confirm the agreement to send the joint proposal to Government.',challenge_id);notify_role('government','Industry AGREED',f'{ch["challenge_code"]}: industry agreement received. University confirmation is next.',challenge_id);notify(ch['citizen_id'],'Industry agreement reached',f'Industry agreed to support {ch["challenge_code"]}.',challenge_id)
    else: notify(p['university_id'],'Industry discussion updated',f'{u["organization"] or u["name"]} sent an updated collaboration response.',challenge_id)
    return redirect(url_for('challenge_detail',challenge_id=challenge_id))


@app.route('/university/challenge/<int:challenge_id>/confirm-industry',methods=['POST'])
@role_required('university')
def confirm_industry(challenge_id):
    u=current_user();c=db();ch=c.execute('SELECT * FROM challenges WHERE id=? AND university_id=?',(challenge_id,u['id'])).fetchone();agreed=c.execute("SELECT * FROM collaborations WHERE challenge_id=? AND status='Agreed' ORDER BY id DESC LIMIT 1",(challenge_id,)).fetchone()
    if not ch or not agreed:c.close();flash('An industry agreement is required first.','error');return redirect(url_for('challenge_detail',challenge_id=challenge_id))
    c.execute("UPDATE proposals SET status='Government Review',updated_at=? WHERE challenge_id=?",(now(),challenge_id));c.execute("UPDATE challenges SET status='Government Review',updated_at=? WHERE id=?",(now(),challenge_id));c.commit();c.close()
    log_event(challenge_id,'joint_confirmation','Government Review','University confirmed the industry agreement; joint proposal sent to Government for funding review.',u)
    notify_role('government','JOINT PROPOSAL → FUNDING REVIEW',f'{ch["challenge_code"]}: University + Industry agreement confirmed. Funding approval is now available.',challenge_id);notify_role('industry','University confirmed agreement',f'{ch["challenge_code"]} moved to Government funding review.',challenge_id);notify(ch['citizen_id'],'Funding review started',f'{ch["challenge_code"]} is now with Government for funding approval.',challenge_id);flash('Joint proposal sent to Government funding review.','success');return redirect(url_for('challenge_detail',challenge_id=challenge_id))


@app.route('/government/challenge/<int:challenge_id>/funding',methods=['POST'])
@role_required('government')
def funding_decision(challenge_id):
    decision=request.form.get('decision');note=request.form.get('note','').strip();amount=request.form.get('approved_amount',type=float);c=db();p=c.execute('SELECT * FROM proposals WHERE challenge_id=?',(challenge_id,)).fetchone();ch=c.execute('SELECT * FROM challenges WHERE id=?',(challenge_id,)).fetchone();c.close()
    if not p or not ch:return 'Proposal not found',404
    if decision not in {'approve','revise','reject'}:flash('Invalid funding decision.','error');return redirect(url_for('challenge_detail',challenge_id=challenge_id))
    if decision=='approve' and (amount is None or amount < 0):flash('Enter an approved funding amount.','error');return redirect(url_for('challenge_detail',challenge_id=challenge_id))
    status={'approve':'Funding Approved','revise':'Revision Requested','reject':'Funding Rejected'}[decision]
    c=db();c.execute('UPDATE proposals SET status=?,government_note=?,approved_amount=?,updated_at=? WHERE challenge_id=?',(status,note,amount if decision=='approve' else None,now(),challenge_id));c.execute('UPDATE challenges SET status=?,updated_at=? WHERE id=?',(status,now(),challenge_id));c.commit();c.close()
    log_event(challenge_id,'funding',status,('Government approved funding of ₹{:,.2f}. '.format(amount) if decision=='approve' else 'Government '+status+'. ')+note,current_user())
    if decision=='approve':
        notify(p['university_id'],'FUNDING APPROVED ✓',f'{ch["challenge_code"]}: Government approved ₹{amount:,.2f}. Prototype development can start.',challenge_id);notify_role('industry','FUNDING APPROVED ✓',f'{ch["challenge_code"]}: Government approved funding. Prototype development can start.',challenge_id);notify(ch['citizen_id'],'Funding approved',f'{ch["challenge_code"]}: Government approved funding.',challenge_id)
    else:
        notify(p['university_id'],'Government funding decision',f'{ch["challenge_code"]}: {status}. {note}',challenge_id);notify_role('industry','Government funding decision',f'{ch["challenge_code"]}: {status}.',challenge_id);notify(ch['citizen_id'],'Funding decision',f'{ch["challenge_code"]}: {status}.',challenge_id)
    flash('Funding decision recorded and notifications sent.','success');return redirect(url_for('challenge_detail',challenge_id=challenge_id))


@app.route('/project/<int:challenge_id>/milestone',methods=['POST'])
@role_required('university')
def add_milestone(challenge_id):
    u=current_user();title=request.form.get('title','').strip();description=request.form.get('description','').strip();due=request.form.get('due_date','').strip();c=db();ch=c.execute('SELECT * FROM challenges WHERE id=? AND university_id=?',(challenge_id,u['id'])).fetchone();c.close()
    if not ch:return 'Unauthorized',403
    if ch['status'] not in {'Funding Approved','Prototype Development','Testing & Validation'}:flash('Milestones can be managed after funding approval.','error');return redirect(url_for('challenge_detail',challenge_id=challenge_id))
    if not title:flash('Milestone title is required.','error');return redirect(url_for('challenge_detail',challenge_id=challenge_id))
    c=db();c.execute('INSERT INTO milestones(challenge_id,title,description,due_date,status,updated_at) VALUES(?,?,?,?,?,?)',(challenge_id,title,description,due,'Pending',now()));c.execute("UPDATE challenges SET status='Prototype Development',updated_at=? WHERE id=?",(now(),challenge_id));c.commit();c.close();log_event(challenge_id,'prototype_milestone','Prototype Development',f'Prototype milestone created: {title}.',u);notify_role('government','Prototype milestone created',f'{ch["challenge_code"]}: {title}.',challenge_id);notify_role('industry','Prototype milestone created',f'{ch["challenge_code"]}: {title}.',challenge_id);return redirect(url_for('challenge_detail',challenge_id=challenge_id))


@app.route('/project/<int:challenge_id>/milestone/<int:milestone_id>/status',methods=['POST'])
@role_required('university')
def milestone_status(challenge_id,milestone_id):
    u=current_user();st=request.form.get('status');c=db();ch=c.execute('SELECT * FROM challenges WHERE id=? AND university_id=?',(challenge_id,u['id'])).fetchone();m=c.execute('SELECT * FROM milestones WHERE id=? AND challenge_id=?',(milestone_id,challenge_id)).fetchone();c.close()
    if not ch or not m:return 'Milestone not found',404
    if st not in {'Pending','In Progress','Completed'}:return 'Invalid status',400
    c=db();c.execute('UPDATE milestones SET status=?,updated_at=? WHERE id=? AND challenge_id=?',(st,now(),milestone_id,challenge_id))
    if st=='Completed': c.execute("UPDATE challenges SET status='Testing & Validation',updated_at=? WHERE id=?",(now(),challenge_id))
    else: c.execute("UPDATE challenges SET status='Prototype Development',updated_at=? WHERE id=?",(now(),challenge_id))
    c.commit();c.close()
    log_event(challenge_id,'milestone_status', 'Testing & Validation' if st=='Completed' else 'Prototype Development', f'Milestone "{m["title"]}" marked {st}.',u)
    if st=='Completed':
        notify_role('government','TESTING READY ✓',f'{ch["challenge_code"]}: prototype milestone completed. Testing & validation is ready for review.',challenge_id);notify_role('industry','TESTING STARTED',f'{ch["challenge_code"]}: prototype milestone completed and testing has started.',challenge_id);notify(ch['citizen_id'],'Testing started',f'{ch["challenge_code"]} moved to Testing & Validation.',challenge_id)
    else:
        notify_role('government','Prototype progress updated',f'{ch["challenge_code"]}: milestone "{m["title"]}" is {st}.',challenge_id);notify_role('industry','Prototype progress updated',f'{ch["challenge_code"]}: milestone "{m["title"]}" is {st}.',challenge_id)
    return redirect(url_for('challenge_detail',challenge_id=challenge_id))


@app.route('/project/<int:challenge_id>/testing-complete',methods=['POST'])
@role_required('university')
def testing_complete(challenge_id):
    u=current_user();c=db();ch=c.execute('SELECT * FROM challenges WHERE id=? AND university_id=?',(challenge_id,u['id'])).fetchone();ms=c.execute('SELECT * FROM milestones WHERE challenge_id=?',(challenge_id,)).fetchall();c.close()
    if not ch:return 'Unauthorized',403
    if ch['status']!='Testing & Validation':flash('Testing must be in progress before completion.','error');return redirect(url_for('challenge_detail',challenge_id=challenge_id))
    if not ms or not all(m['status']=='Completed' for m in ms):flash('Complete every prototype/testing milestone before marking testing complete.','error');return redirect(url_for('challenge_detail',challenge_id=challenge_id))
    set_status(challenge_id,'Testing Completed','University marked testing and validation as completed; Government can approve the pilot.',u)
    notify_role('government','TESTING COMPLETED ✓',f'{ch["challenge_code"]}: testing and validation completed. Pilot approval is now available.',challenge_id);notify_role('industry','TESTING COMPLETED ✓',f'{ch["challenge_code"]}: testing and validation completed. Government pilot review is next.',challenge_id);notify(ch['citizen_id'],'Testing completed',f'{ch["challenge_code"]}: testing and validation completed.',challenge_id)
    return redirect(url_for('challenge_detail',challenge_id=challenge_id))


@app.route('/government/challenge/<int:challenge_id>/pilot',methods=['POST'])
@role_required('government')
def pilot_decision(challenge_id):
    d=request.form.get('decision');note=request.form.get('note','').strip();c=db();ch=c.execute('SELECT * FROM challenges WHERE id=?',(challenge_id,)).fetchone();c.close()
    if not ch:return 'Not found',404
    if d not in {'approve','hold'}:flash('Choose a valid pilot decision.','error');return redirect(url_for('challenge_detail',challenge_id=challenge_id))
    if ch['status'] not in {'Testing Completed','Pilot Approved','Pilot On Hold'}:flash('Complete Testing & Validation before pilot approval.','error');return redirect(url_for('challenge_detail',challenge_id=challenge_id))
    st='Pilot Approved' if d=='approve' else 'Pilot On Hold';set_status(challenge_id,st,('Government approved the pilot. ' if d=='approve' else 'Government placed the pilot on hold. ')+note,current_user())
    if ch['university_id']:notify(ch['university_id'],'PILOT '+('APPROVED ✓' if d=='approve' else 'ON HOLD'),f'{ch["challenge_code"]}: {st}. {note}',challenge_id)
    notify_role('industry','PILOT '+('APPROVED ✓' if d=='approve' else 'ON HOLD'),f'{ch["challenge_code"]}: {st}.',challenge_id);notify(ch['citizen_id'],'Pilot decision',f'{ch["challenge_code"]}: {st}.',challenge_id)
    return redirect(url_for('challenge_detail',challenge_id=challenge_id))


@app.route('/government/challenge/<int:challenge_id>/scale-up',methods=['POST'])
@role_required('government')
def scale_up(challenge_id):
    note=request.form.get('note','').strip();c=db();ch=c.execute('SELECT * FROM challenges WHERE id=?',(challenge_id,)).fetchone();c.close()
    if not ch:return 'Not found',404
    if ch['status']!='Pilot Approved':flash('Approve the pilot before starting scale-up.','error');return redirect(url_for('challenge_detail',challenge_id=challenge_id))
    set_status(challenge_id,'Scale-up','Government moved the approved pilot to Scale-up. '+note,current_user())
    if ch['university_id']:notify(ch['university_id'],'SCALE-UP STARTED ✓',f'{ch["challenge_code"]} moved to Scale-up.',challenge_id)
    notify_role('industry','SCALE-UP STARTED ✓',f'{ch["challenge_code"]} moved to Scale-up.',challenge_id);notify(ch['citizen_id'],'Scale-up started',f'{ch["challenge_code"]} moved to Scale-up.',challenge_id)
    return redirect(url_for('challenge_detail',challenge_id=challenge_id))


@app.route('/government/challenge/<int:challenge_id>/implementation',methods=['POST'])
@role_required('government')
def final_implementation(challenge_id):
    note=request.form.get('note','').strip();c=db();ch=c.execute('SELECT * FROM challenges WHERE id=?',(challenge_id,)).fetchone();c.close()
    if not ch:return 'Not found',404
    if ch['status']!='Scale-up':flash('The project must be in Scale-up before final implementation.','error');return redirect(url_for('challenge_detail',challenge_id=challenge_id))
    set_status(challenge_id,'Final Implementation','Government started final implementation. '+note,current_user())
    if ch['university_id']:notify(ch['university_id'],'FINAL IMPLEMENTATION STARTED',f'{ch["challenge_code"]}: final implementation is underway.',challenge_id)
    notify_role('industry','FINAL IMPLEMENTATION STARTED',f'{ch["challenge_code"]}: final implementation is underway.',challenge_id);notify(ch['citizen_id'],'Final implementation started',f'{ch["challenge_code"]}: final implementation is underway.',challenge_id)
    return redirect(url_for('challenge_detail',challenge_id=challenge_id))


@app.route('/government/challenge/<int:challenge_id>/close',methods=['POST'])
@role_required('government')
def close_project(challenge_id):
    note=request.form.get('note','').strip();c=db();ch=c.execute('SELECT * FROM challenges WHERE id=?',(challenge_id,)).fetchone();c.close()
    if not ch:return 'Not found',404
    if ch['status']!='Final Implementation':flash('Start Final Implementation before closing the project.','error');return redirect(url_for('challenge_detail',challenge_id=challenge_id))
    set_status(challenge_id,'Implemented & Closed','Government marked the complete implementation as successfully completed and closed the challenge. '+note,current_user())
    if ch['university_id']:notify(ch['university_id'],'PROJECT COMPLETED ✓',f'{ch["challenge_code"]}: Government marked the project COMPLETED & CLOSED.',challenge_id)
    notify_role('industry','PROJECT COMPLETED ✓',f'{ch["challenge_code"]}: Government marked the project COMPLETED & CLOSED.',challenge_id);notify(ch['citizen_id'],'PROJECT COMPLETED ✓',f'{ch["challenge_code"]}: final implementation and closure completed.',challenge_id)
    flash('Project marked COMPLETED & CLOSED.','success');return redirect(url_for('challenge_detail',challenge_id=challenge_id))


@app.route('/challenge/<int:challenge_id>/chat',methods=['POST'])
def chat_message(challenge_id):
    u=current_user();msg=request.form.get('message','').strip()
    if not u or not msg:return redirect(url_for('home'))
    c=db();ch=c.execute('SELECT * FROM challenges WHERE id=?',(challenge_id,)).fetchone();p=c.execute('SELECT * FROM proposals WHERE challenge_id=?',(challenge_id,)).fetchone();inds=c.execute('SELECT industry_id FROM collaborations WHERE challenge_id=?',(challenge_id,)).fetchall()
    if not ch:c.close();return 'Not found',404
    allowed=u['role'] in {'government','citizen'} or ch['university_id']==u['id'] or any(x['industry_id']==u['id'] for x in inds)
    if not allowed:c.close();return 'Unauthorized',403
    recipient='industry' if u['role']=='university' else 'university' if u['role']=='industry' else 'project';c.execute('INSERT INTO chat_messages(challenge_id,sender_id,recipient_role,message,created_at) VALUES(?,?,?,?,?)',(challenge_id,u['id'],recipient,msg,now()));c.commit();c.close()
    if u['role']=='university':notify_role('industry','New project chat message',f'New message for {ch["challenge_code"]}.',challenge_id)
    elif u['role']=='industry' and p:notify(p['university_id'],'New project chat message',f'New industry message for {ch["challenge_code"]}.',challenge_id)
    return redirect(url_for('challenge_detail',challenge_id=challenge_id))


HELP = {
 'government': {'valid':'Validate the problem first, assign a university, review the joint university + industry proposal, approve funding, review testing, approve the pilot, start scale-up, start final implementation, then mark the project COMPLETED & CLOSED.','funding':'Funding is available only after the university confirms an industry agreement. Enter the approved amount and click Approve Funding.','workflow':'The progress bar and Workflow Audit show the exact current stage and every decision.'},
 'university': {'proposal':'Form the team, submit the solution to Industry, confirm an Industry AGREED response, then manage prototype milestones and mark testing completed.','workflow':'After every milestone is completed, use Testing Complete. Government then receives the pilot approval notification.'},
 'industry': {'proposal':'Review the university proposal, describe how your organisation will support it, and click Agree to Collaborate.','workflow':'You receive notifications for proposal, funding, prototype, testing, pilot, scale-up and closure.'},
 'citizen': {'status':'Open your challenge to see the current stage, assigned university, decisions and implementation progress.'}
}

@app.route('/api/help',methods=['POST'])
def help_api():
    u=current_user();q=(request.json or {}).get('question','').strip().lower()
    if not u:return jsonify(answer='Please log in first.')
    h=HELP[u['role']]
    if 'fund' in q:return jsonify(answer=h.get('funding',h.get('workflow','Follow the workflow shown on the challenge page.')))
    if 'workflow' in q or 'next' in q:return jsonify(answer=h.get('workflow','Follow the current stage shown on the challenge page.'))
    if 'proposal' in q:return jsonify(answer=h.get('proposal','Follow the proposal stage shown on the dashboard.'))
    return jsonify(answer=next(iter(h.values())))


@app.route('/admin/stats')
@role_required('government')
def stats():
    c=db();totals=c.execute('SELECT COUNT(*) n FROM challenges').fetchone()['n'];by_status=c.execute('SELECT status,COUNT(*) count FROM challenges GROUP BY status ORDER BY count DESC').fetchall();by_cat=c.execute("SELECT COALESCE(category,'Unclassified') category,COUNT(*) count FROM challenges GROUP BY category ORDER BY count DESC").fetchall();users=c.execute('SELECT role,COUNT(*) count FROM users GROUP BY role').fetchall();c.close();return render_template('analytics.html',totals=totals,by_status=by_status,by_category=by_cat,users=users)


if __name__ == '__main__':
    init_db()
    print(f'\nUnited Voices running at: http://127.0.0.1:{PORT}\nDemo OTP: 123456\n')
    app.run(host='0.0.0.0', port=PORT, debug=False)
