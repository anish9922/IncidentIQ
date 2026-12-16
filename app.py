import os
import re
import psycopg
import time
from functools import wraps
from flask import Flask, request, jsonify, session, render_template, g
from werkzeug.security import generate_password_hash, check_password_hash
from database import get_db, close_db, init_db
from models import SLAService, TroubleshootingBot
from flasgger import Swagger


# ================= FLASK APPLICATION =================

app = Flask(__name__)

app.config.from_object('config.Config')

app.teardown_appcontext(close_db)


# ================= SWAGGER CONFIGURATION =================

swagger_config = {

    "headers": [],

    "specs": [
        {
            "endpoint": "apispec",

            "route": "/apispec.json",

            "rule_filter": lambda rule: (
                rule.rule.startswith("/api/")
            ),

            "model_filter": lambda tag: True
        }
    ],

    "static_url_path": "/flasgger_static",

    "swagger_ui": True,

    "specs_route": "/docs/"
}


# ================= SWAGGER INFORMATION =================

swagger_template = {

    "swagger": "2.0",

    "info": {

        "title": "IncidentIQ REST API",

        "description": (
            "Incident Management and Production Support System. "
            "Built using Python Flask and PostgreSQL. "
            "Supports Admin and Engineer authentication, "
            "incident management, SLA monitoring, "
            "application monitoring, and chatbot APIs."
        ),

        "version": "1.0.0",

        "contact": {
            "name": "IncidentIQ Development Team"
        }
    },

    "basePath": "/",

    "schemes": ["http"]
}


# ================= INITIALIZE SWAGGER =================

swagger = Swagger(
    app,
    config=swagger_config,
    template=swagger_template
)

@app.cli.command('init-db')
def init_command():
    init_db()
    print('Database initialized')

def response_error(message, code=400): return jsonify(error=message), code

def body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict): raise ValueError('Expected a JSON object')
    return data

def require_login(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get('user_id'): return response_error('Please log in', 401)
        return fn(*args, **kwargs)
    return wrapper

def admin_only(fn):
    @wraps(fn)
    @require_login
    def wrapper(*args, **kwargs):
        if session.get('role') != 'admin': return response_error('Admin access required', 403)
        return fn(*args, **kwargs)
    return wrapper

def incident_dict(row):
    result = dict(row)
    result.update(SLAService.details(row))
    return result

@app.errorhandler(ValueError)
def validation_error(exc): return response_error(str(exc))

@app.errorhandler(404)
def missing(exc): return response_error('Not found', 404)

@app.errorhandler(500)
def unexpected(exc):
    app.logger.exception('Internal error')
    return response_error('Internal server error', 500)

@app.get('/')
def home(): return render_template('index.html')

@app.post('/api/register')
def register():
    """
    Register a New User
    ---
    tags:
      - Authentication

    summary: Register an Admin or Engineer

    description: >
      Creates a user account.
      Engineer registration is available through the application.
      Additional Admin accounts require Admin authorization.

    consumes:
      - application/json

    parameters:
      - in: body
        name: user
        required: true
        schema:
          type: object
          required:
            - name
            - email
            - password
          properties:
            name:
              type: string
              example: Rahul Sharma
            email:
              type: string
              example: rahul@example.com
            password:
              type: string
              format: password
              example: ExamplePassword123
            role:
              type: string
              enum:
                - admin
                - engineer
              example: engineer

    responses:
      201:
        description: Account created successfully
      400:
        description: Invalid registration details
      403:
        description: Admin registration not authorized
      409:
        description: Email already registered
    """
    data = body()
    name = str(data.get('name','')).strip()
    email = str(data.get('email','')).strip().lower()
    password = str(data.get('password',''))
    role = data.get('role','engineer')
    if len(name)<2 or len(name)>80: raise ValueError('Name must be 2 to 80 characters')
    if not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', email): raise ValueError('Valid email required')
    if len(password)<8 or len(password)>128: raise ValueError('Password must be 8 to 128 characters')
    if role not in ('admin','engineer'): raise ValueError('Invalid role')
    # First account may bootstrap admin; later admins must be created by an existing admin.
    db = get_db()
    admin_count = db.execute(
        "SELECT COUNT(*) AS n FROM users WHERE role='admin'"
    ).fetchone()['n']

    if role == 'admin' and admin_count > 0 and session.get('role') != 'admin':
        return response_error(
            'Only an existing Admin can create another Admin account',
            403
        )

    cursor = db.execute(
        'INSERT INTO users(name,email,password,role) VALUES(?,?,?,?) RETURNING id',
        (name, email, generate_password_hash(password), role)
    )
    db.commit()
    return jsonify(id=cursor.fetchone()['id'], message='Account created'), 201

@app.post('/api/login')
def login():
    """
    User Login
    ---
    tags:
      - Authentication

    summary: Login as Admin or Engineer

    description: >
      Authenticates a registered user using
      email and password.

    consumes:
      - application/json

    parameters:
      - in: body
        name: credentials
        required: true
        schema:
          type: object
          required:
            - email
            - password
          properties:
            email:
              type: string
              example: admin@example.com
            password:
              type: string
              format: password
              example: ExamplePassword123

    responses:
      200:
        description: Login successful
      400:
        description: Invalid request
      401:
        description: Invalid credentials
    """
    data = body()
    email = str(data.get('email','')).strip().lower()
    user = get_db().execute('SELECT * FROM users WHERE email=?',(email,)).fetchone()
    if not user or not check_password_hash(user['password'],str(data.get('password',''))): return response_error('Invalid credentials',401)
    session.clear()
    session.update(user_id=user['id'],role=user['role'])
    return jsonify(user={'id':user['id'],'name':user['name'],'email':user['email'],'role':user['role']})

@app.post('/api/logout')
def logout(): session.clear(); return jsonify(message='Logged out')

@app.get('/api/me')
@require_login
def me():
    row=get_db().execute('SELECT id,name,email,role FROM users WHERE id=?',(session['user_id'],)).fetchone()
    if not row: session.clear(); return response_error('Account not found',401)
    return jsonify(user=dict(row))

@app.patch('/api/me')
@require_login
def update_profile():
    data=body(); name=str(data.get('name','')).strip()
    if not 2<=len(name)<=80: raise ValueError('Name must be 2 to 80 characters')
    db=get_db(); db.execute('UPDATE users SET name=? WHERE id=?',(name,session['user_id']));db.commit()
    return jsonify(message='Profile updated')

@app.post('/api/me/password')
@require_login
def change_password():
    data=body(); db=get_db()
    row=db.execute('SELECT password FROM users WHERE id=?',(session['user_id'],)).fetchone()
    if not check_password_hash(row['password'],str(data.get('old_password',''))): return response_error('Current password incorrect',403)
    new=str(data.get('new_password',''))
    if not 8<=len(new)<=128: raise ValueError('New password must be 8 to 128 characters')
    db.execute('UPDATE users SET password=? WHERE id=?',(generate_password_hash(new),session['user_id']));db.commit()
    return jsonify(message='Password changed')

@app.get('/api/engineers')
@require_login
def engineers():
    return jsonify(engineers=[dict(x) for x in get_db().execute("SELECT id,name,email FROM users WHERE role='engineer' ORDER BY name")])

@app.get('/api/incidents')
@require_login
def incidents():
    """
    Get Incidents
    ---
    tags:
      - Incident Management

    summary: Retrieve incidents with pagination

    description: >
      Retrieves incidents from PostgreSQL.
      Supports filtering by status and priority.

    parameters:
      - name: page
        in: query
        type: integer
        required: false
        default: 1

      - name: size
        in: query
        type: integer
        required: false
        default: 8
        minimum: 1
        maximum: 50

      - name: status
        in: query
        type: string
        required: false
        enum:
          - Open
          - In Progress
          - Resolved
          - Closed

      - name: priority
        in: query
        type: string
        required: false
        enum:
          - P1
          - P2
          - P3

    responses:
      200:
        description: Incident records retrieved successfully
      400:
        description: Invalid filter or pagination
      401:
        description: Login required
    """
    db=get_db()
    try: page=max(1,int(request.args.get('page',1)));size=min(50,max(1,int(request.args.get('size',8))))
    except ValueError: raise ValueError('Invalid pagination')
    status=request.args.get('status',''); priority=request.args.get('priority','')
    where=[];params=[]
    if status:
        if status not in ('Open','In Progress','Resolved','Closed'): raise ValueError('Invalid status')
        where.append('i.status=?');params.append(status)
    if priority:
        if priority not in ('P1','P2','P3'): raise ValueError('Invalid priority')
        where.append('i.priority=?');params.append(priority)
    clause=' WHERE '+' AND '.join(where) if where else ''
    count=db.execute('SELECT COUNT(*) AS n FROM incidents i'+clause,params).fetchone()['n']
    rows=db.execute('SELECT i.*,u.name AS assignee FROM incidents i LEFT JOIN users u ON u.id=i.assigned_to'+clause+' ORDER BY i.id DESC LIMIT ? OFFSET ?',params+[size,(page-1)*size]).fetchall()
    return jsonify(items=[incident_dict(x) for x in rows],total=count,page=page,size=size)

@app.post('/api/incidents')
@require_login
def create_incident():
    """
    Create Incident
    ---
    tags:
      - Incident Management

    summary: Create a production support incident

    consumes:
      - application/json

    parameters:
      - in: body
        name: incident
        required: true
        schema:
          type: object
          required:
            - title
            - application
            - description
            - priority
          properties:
            title:
              type: string
              example: PostgreSQL Connection Failure

            application:
              type: string
              example: Payment Gateway

            description:
              type: string
              example: Application cannot connect to PostgreSQL.

            priority:
              type: string
              enum:
                - P1
                - P2
                - P3
              example: P1

    responses:
      201:
        description: Incident created successfully
      400:
        description: Invalid incident details
      401:
        description: Login required
    """
    data=body();title=str(data.get('title','')).strip();application=str(data.get('application','')).strip();description=str(data.get('description','')).strip();priority=data.get('priority')
    if not 3<=len(title)<=120 or not 2<=len(application)<=80 or not 5<=len(description)<=2000: raise ValueError('Title (3-120), application (2-80), description (5-2000) required')
    if priority not in ('P1','P2','P3'): raise ValueError('Priority must be P1, P2 or P3')
    db=get_db();cur=db.execute('INSERT INTO incidents(title,application,description,priority,created_by) VALUES(?,?,?,?,?) RETURNING id',(title,application,description,priority,session['user_id']));db.commit()
    return jsonify(id=cur.fetchone()['id'],message='Incident created'),201

@app.patch('/api/incidents/<int:ticket_id>')
@require_login
def update_incident(ticket_id):
    data=body();db=get_db();row=db.execute('SELECT * FROM incidents WHERE id=?',(ticket_id,)).fetchone()
    if not row: return response_error('Incident not found',404)
    updates=[];params=[]
    if 'status' in data:
        status=data['status']
        if status not in ('Open','In Progress','Resolved','Closed'): raise ValueError('Invalid status')
        if row['status']=='Closed' and status!='Closed' and session['role']!='admin': return response_error('Only admin can reopen closed incidents',403)
        updates.append('status=?');params.append(status)
        updates.append('resolved_at=?');params.append(None if status in ('Open','In Progress') else row['resolved_at'] or __import__('datetime').datetime.now(__import__('datetime').timezone.utc).strftime('%Y-%m-%d %H:%M:%S'))
    if 'assigned_to' in data:
        if session['role']!='admin': return response_error('Only admin can assign tickets',403)
        engineer=data['assigned_to']
        if engineer is not None:
            found=db.execute("SELECT id FROM users WHERE id=? AND role='engineer'",(engineer,)).fetchone()
            if not found: raise ValueError('Assignee must be an engineer')
        updates.append('assigned_to=?');params.append(engineer)
    if not updates: raise ValueError('Provide status or assigned_to')
    updates.append("updated_at=to_char(now() AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS')")
    db.execute('UPDATE incidents SET '+','.join(updates)+' WHERE id=?',params+[ticket_id]);db.commit()
    return jsonify(message='Incident updated')

@app.get('/api/dashboard')
@require_login
def dashboard():
    db=get_db()
    rows=db.execute('SELECT status,priority,COUNT(*) n FROM incidents GROUP BY status,priority').fetchall()
    statuses={s:0 for s in ('Open','In Progress','Resolved','Closed')};priorities={p:0 for p in ('P1','P2','P3')};unresolved={p:0 for p in priorities}
    for r in rows:
        statuses[r['status']]+=r['n'];priorities[r['priority']]+=r['n']
        if r['status'] not in ('Resolved','Closed'): unresolved[r['priority']]+=r['n']
    return jsonify(total=sum(statuses.values()),statuses=statuses,priorities=priorities,unresolved=unresolved)

# ================= APPLICATION MONITORING =================

@app.get('/api/monitoring')
@require_login
def monitoring():
    """
    Application Monitoring
    ---
    tags:
      - Application Monitoring

    summary: Get system and database monitoring metrics

    description: >
      Retrieves CPU utilization, memory utilization,
      PostgreSQL query response time, and system health.
      CPU and memory measurements are taken from
      the machine running Flask.

    responses:
      200:
        description: Monitoring metrics retrieved successfully
        schema:
          type: object
          properties:
            cpu_percent:
              type: number
              example: 35.5

            memory_percent:
              type: number
              example: 68.2

            response_time_ms:
              type: number
              example: 12.4

            health:
              type: string
              example: Healthy

      401:
        description: Login required

      503:
        description: Monitoring unavailable
    """

    import psutil

    # Measure CPU utilization
    cpu = psutil.cpu_percent(interval=0.5)

    # Measure RAM utilization
    memory = psutil.virtual_memory().percent

    # Start database response-time measurement
    start_time = time.perf_counter()

    database_status = "Connected"
    response_time = None

    try:

        # Connect to PostgreSQL
        db = get_db()

        # Execute a simple health-check query
        result = db.execute(
            "SELECT 1 AS health"
        ).fetchone()

        # Calculate query response time
        response_time = round(
            (time.perf_counter() - start_time) * 1000,
            2
        )

        # Verify PostgreSQL response
        if result["health"] != 1:
            database_status = "Disconnected"

    except psycopg.Error:

        database_status = "Disconnected"

        app.logger.exception(
            "PostgreSQL monitoring failed"
        )

    # Determine overall health
    if database_status == "Disconnected":

        health = "Critical"

    elif cpu >= 90 or memory >= 90:

        health = "Critical"

    elif cpu >= 75 or memory >= 85:

        health = "Warning"

    else:

        health = "Healthy"

    # Return monitoring information
    return jsonify({

        "cpu_percent": cpu,

        "memory_percent": memory,

        "response_time_ms": response_time,

        "database_status": database_status,

        "health": health,

        "source": (
            "Local machine CPU/memory; "
            "PostgreSQL database query latency"
        )

    })

@app.post('/api/chat')
@require_login
def chat():
    """
    IncidentIQ Chatbot
    ---
    tags:
      - Chatbot

    summary: Ask the production support chatbot

    description: >
      Sends a question to the IncidentIQ chatbot.
      The response depends on the chatbot backend
      configured in the application.

    consumes:
      - application/json

    parameters:
      - in: body
        name: chatbot_request
        required: true
        schema:
          type: object
          required:
            - message
          properties:
            message:
              type: string
              example: Which incidents are closed?

            page:
              type: integer
              example: 1

    responses:
      200:
        description: Chatbot response generated
        schema:
          type: object
          properties:
            reply:
              type: string
              example: Here are the matching incidents.

      400:
        description: Invalid message

      401:
        description: Login required

      503:
        description: Chatbot service unavailable
    """

    data = body()

    message = str(data.get('message', '')).strip()

    if not 1 <= len(message) <= 1000:
        raise ValueError('Message must be 1 to 1000 characters')

    text = message.lower()

    db = get_db()

    statuses = {
        "open": "Open",
        "in progress": "In Progress",
        "progress": "In Progress",
        "unresolved": "Unresolved",
        "resolved": "Resolved",
        "closed": "Closed",
    }

    priorities = ["P1", "P2", "P3"]

    # Identify status requested by user
    selected_status = None

    for keyword, status in statuses.items():
        if re.search(r'\b' + re.escape(keyword) + r'\b', text):
            selected_status = status
            break

    # Identify priority requested by user
    selected_priority = None

    for priority in priorities:
        if re.search(r'\b' + priority.lower() + r'\b', text):
            selected_priority = priority
            break

    # Check if user wants incident information
    incident_keywords = [
        "incident", "ticket", "show", "list",
        "display", "how many", "count", "total",
        "all", "open", "closed", "resolved",
        "unresolved", "priority"
    ]

    is_incident_query = any(
        keyword in text for keyword in incident_keywords
    )

    # Check whether user mentioned a specific ticket ID
    match = re.search(
        r'(?:ticket|incident|#)\s*#?(\d+)',
        text,
        re.I
    )

    if match:

        ticket_id = int(match.group(1))

        incident = db.execute(
            "SELECT * FROM incidents WHERE id=?",
            (ticket_id,)
        ).fetchone()

        if not incident:
            return jsonify(
                reply=f"Incident #{ticket_id} was not found.",
                tickets=[]
            )

        ticket = incident_dict(incident)

        return jsonify(
            reply=(
                f"Incident #{ticket_id}\n"
                f"Title: {ticket['title']}\n"
                f"Application: {ticket['application']}\n"
                f"Priority: {ticket['priority']}\n"
                f"Status: {ticket['status']}\n"
                f"Description: {ticket['description']}\n"
                f"SLA Breached: {'Yes' if ticket['breached'] else 'No'}"
            ),
            tickets=[ticket]
        )

    # Handle incident queries
    if is_incident_query and (
        selected_status
        or selected_priority
        or any(word in text for word in [
            "incident", "ticket", "how many", "count", "total"
        ])
    ):

        conditions = []
        params = []

        if selected_status == "Unresolved":

            conditions.append(
                "status IN ('Open', 'In Progress')"
            )

        elif selected_status:

            conditions.append("status=?")
            params.append(selected_status)

        if selected_priority:

            conditions.append("priority=?")
            params.append(selected_priority)

        where_clause = ""

        if conditions:
            where_clause = " WHERE " + " AND ".join(conditions)

        # Count matching incidents
        count_query = (
            "SELECT COUNT(*) AS total FROM incidents"
            + where_clause
        )

        total = db.execute(
            count_query,
            params
        ).fetchone()['total']

        # Pagination for chatbot results
        try:
            page = int(data.get('page', 1))
        except (ValueError, TypeError):
            raise ValueError("Invalid page number")

        page = max(1, page)

        page_size = 10

        offset = (page - 1) * page_size

        query = (
            "SELECT * FROM incidents"
            + where_clause
            + " ORDER BY id DESC LIMIT ? OFFSET ?"
        )

        rows = db.execute(
            query,
            params + [page_size, offset]
        ).fetchall()

        tickets = [incident_dict(row) for row in rows]

        status_name = selected_status or "All statuses"
        priority_name = selected_priority or "All priorities"

        reply = (
            f"Found {total} incidents.\n"
            f"Status: {status_name}\n"
            f"Priority: {priority_name}\n\n"
        )

        for ticket in tickets:

            reply += (
                f"#{ticket['id']} | "
                f"{ticket['title']}\n"
                f"Priority: {ticket['priority']} | "
                f"Status: {ticket['status']}\n"
                f"Application: {ticket['application']}\n\n"
            )

        if not tickets:
            reply += "No incidents found."

        total_pages = max(
            1,
            (total + page_size - 1) // page_size
        )

        reply += (
            f"\nPage {page} of {total_pages}"
        )

        return jsonify(
            reply=reply,
            tickets=tickets,
            total=total,
            page=page,
            total_pages=total_pages
        )

    # Troubleshooting questions
    answer = TroubleshootingBot().reply(message)

    return jsonify(
        reply=answer,
        tickets=[]
    )
# ================= ADMIN USER MANAGEMENT =================

@app.get('/api/admin/users')
@admin_only
def get_all_users():

    db = get_db()

    users = db.execute(
        """
        SELECT id, name, email, role
        FROM users
        ORDER BY id
        """
    ).fetchall()

    return jsonify(
        users=[dict(user) for user in users]
    )


# ================= CHANGE USER ROLE =================

@app.patch('/api/admin/users/<int:user_id>/role')
@admin_only
def change_user_role(user_id):

    data = body()

    new_role = data.get('role')

    if new_role not in ('admin', 'engineer'):
        return response_error('Invalid role', 400)

    if user_id == session['user_id']:
        return response_error(
            'You cannot change your own role',
            403
        )

    db = get_db()

    result = db.execute(
        """
        UPDATE users
        SET role=?
        WHERE id=?
        RETURNING id
        """,
        (new_role, user_id)
    ).fetchone()

    if not result:
        db.rollback()
        return response_error('User not found', 404)

    db.commit()

    return jsonify(
        message='User role updated successfully'
    )
@app.post('/api/admin/create-admin')
@admin_only
def create_new_admin():

    data = body()

    name = str(data.get('name', '')).strip()
    email = str(data.get('email', '')).strip().lower()
    password = str(data.get('password', ''))

    if not 2 <= len(name) <= 80:
        return response_error('Invalid name', 400)

    if not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', email):
        return response_error('Invalid email', 400)

    if not 8 <= len(password) <= 128:
        return response_error('Password must be 8 to 128 characters', 400)

    db = get_db()

    try:
        cursor = db.execute(
            """
            INSERT INTO users (name, email, password, role)
            VALUES (?, ?, ?, 'admin')
            RETURNING id
            """,
            (
                name,
                email,
                generate_password_hash(password)
            )
        )

        new_id = cursor.fetchone()['id']

        db.commit()

        return jsonify(
            message='New Admin created successfully',
            id=new_id
        ), 201

    except psycopg.errors.UniqueViolation:

        db.rollback()

        return response_error('Email already registered', 409)

    
if __name__=='__main__':
    with app.app_context(): init_db()
    app.run(debug=os.environ.get('FLASK_DEBUG')=='1')
