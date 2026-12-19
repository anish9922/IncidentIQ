import os
import uuid
import unittest
from app import app
from database import get_db
from database import init_db

class APITests(unittest.TestCase):
    def setUp(self):
        url=os.environ.get('TEST_DATABASE_URL')
        if not url: self.skipTest('Set TEST_DATABASE_URL to a disposable PostgreSQL test database')
        app.config.update(TESTING=True,DATABASE_URL=url,SECRET_KEY='test-only')
        with app.app_context():
            db=get_db()
            db.execute('DROP TABLE IF EXISTS incident_history CASCADE')
            db.execute('DROP TABLE IF EXISTS incidents CASCADE')
            db.execute('DROP TABLE IF EXISTS users CASCADE')
            db.commit()
            init_db()
        self.client=app.test_client()

    def test_auth_and_incident_flow(self):
        r=self.client.post('/api/register',json={'name':'Admin User','email':'admin@example.com','password':'password123','role':'admin'})
        self.assertEqual(r.status_code,201)
        r=self.client.post('/api/login',json={'email':'admin@example.com','password':'password123'})
        self.assertEqual(r.status_code,200)
        r=self.client.post('/api/incidents',json={'title':'API down','application':'Payments','description':'Gateway unavailable','priority':'P1'})
        self.assertEqual(r.status_code,201)
        self.assertEqual(self.client.get('/api/dashboard').json['total'],1)
        self.assertEqual(self.client.get('/api/incidents').json['items'][0]['priority'],'P1')
        self.assertIn('Check',self.client.post('/api/chat',json={'message':'CPU high'}).json['reply'])

    def test_engineer_incident_scope_and_status_permissions(self):
        self.client.post(
            '/api/register',
            json={
                'name': 'Admin User',
                'email': 'admin@example.com',
                'password': 'password123',
                'role': 'admin'
            }
        )
        self.client.post(
            '/api/login',
            json={'email': 'admin@example.com', 'password': 'password123'}
        )

        engineer = self.client.post(
            '/api/register',
            json={
                'name': 'Engineer User',
                'email': 'engineer@example.com',
                'password': 'password123',
                'role': 'engineer'
            }
        ).json

        assigned_ticket = self.client.post(
            '/api/incidents',
            json={
                'title': 'Assigned issue',
                'application': 'Payments',
                'description': 'Assigned issue description',
                'priority': 'P1'
            }
        ).json['id']
        unassigned_ticket = self.client.post(
            '/api/incidents',
            json={
                'title': 'Other issue',
                'application': 'Payments',
                'description': 'Other issue description',
                'priority': 'P2'
            }
        ).json['id']

        self.client.patch(
            f'/api/incidents/{assigned_ticket}',
            json={'assigned_to': engineer['id']}
        )

        self.client.post('/api/logout')
        self.client.post(
            '/api/login',
            json={
                'email': 'engineer@example.com',
                'password': 'password123'
            }
        )

        self.assertEqual(self.client.get('/api/dashboard').json['total'], 1)
        incidents = self.client.get('/api/incidents').json
        self.assertEqual(incidents['total'], 1)
        self.assertEqual(
            [incident['id'] for incident in incidents['items']],
            [assigned_ticket]
        )
        chatbot_incidents = self.client.post(
            '/api/chat',
            json={'message': 'show all incidents'}
        )
        self.assertEqual(chatbot_incidents.status_code, 200)
        self.assertEqual(
            [incident['id'] for incident in chatbot_incidents.json['tickets']],
            [assigned_ticket]
        )

        self.assertEqual(
            self.client.patch(
                f'/api/incidents/{unassigned_ticket}',
                json={'status': 'In Progress'}
            ).status_code,
            403
        )
        self.assertEqual(
            self.client.patch(
                f'/api/incidents/{assigned_ticket}',
                json={'status': 'Open'}
            ).status_code,
            403
        )
        self.assertEqual(
            self.client.patch(
                f'/api/incidents/{assigned_ticket}',
                json={'status': 'Closed'}
            ).status_code,
            403
        )
        self.assertEqual(
            self.client.patch(
                f'/api/incidents/{assigned_ticket}',
                json={'status': 'In Progress'}
            ).status_code,
            200
        )
        self.assertEqual(
            self.client.patch(
                f'/api/incidents/{assigned_ticket}',
                json={'status': 'Resolved'}
            ).status_code,
            200
        )

        self.client.post('/api/logout')
        self.client.post(
            '/api/login',
            json={'email': 'admin@example.com', 'password': 'password123'}
        )
        self.assertEqual(
            self.client.patch(
                f'/api/incidents/{assigned_ticket}',
                json={'status': 'Closed'}
            ).status_code,
            200
        )

        self.client.post('/api/logout')
        self.client.post(
            '/api/login',
            json={
                'email': 'engineer@example.com',
                'password': 'password123'
            }
        )
        self.assertEqual(
            self.client.patch(
                f'/api/incidents/{assigned_ticket}',
                json={'status': 'Resolved'}
            ).status_code,
            403
        )

    def test_incident_activity_history(self):
        admin = self.client.post(
            '/api/register',
            json={
                'name': 'Admin User',
                'email': 'admin@example.com',
                'password': 'password123',
                'role': 'admin'
            }
        )
        self.assertEqual(admin.status_code, 201)
        self.client.post(
            '/api/login',
            json={'email': 'admin@example.com', 'password': 'password123'}
        )

        engineer = self.client.post(
            '/api/register',
            json={
                'name': 'Engineer User',
                'email': 'engineer@example.com',
                'password': 'password123',
                'role': 'engineer'
            }
        )
        self.assertEqual(engineer.status_code, 201)

        created = self.client.post(
            '/api/incidents',
            json={
                'title': 'API down',
                'application': 'Payments',
                'description': 'Gateway unavailable',
                'priority': 'P1'
            }
        )
        ticket_id = created.json['id']

        updated = self.client.patch(
            f'/api/incidents/{ticket_id}',
            json={'status': 'In Progress', 'assigned_to': engineer.json['id']}
        )
        self.assertEqual(updated.status_code, 200)

        history = self.client.get(
            f'/api/incidents/{ticket_id}/history'
        ).json['history']
        self.assertEqual(
            {entry['action'] for entry in history},
            {'CREATED', 'STATUS_CHANGED', 'ASSIGNED'}
        )
        self.assertEqual(
            self.client.get('/api/admin/incident-history').json['total'],
            3
        )

        self.client.post('/api/logout')
        self.client.post(
            '/api/login',
            json={
                'email': 'engineer@example.com',
                'password': 'password123'
            }
        )
        self.assertEqual(
            self.client.get(
                f'/api/incidents/{ticket_id}/history'
            ).status_code,
            200
        )
        self.assertEqual(
            self.client.get('/api/admin/incident-history').status_code,
            403
        )

    def test_archive_incident(self):
        self.client.post(
            '/api/register',
            json={
                'name': 'Admin User',
                'email': 'admin@example.com',
                'password': 'password123',
                'role': 'admin'
            }
        )
        self.client.post(
            '/api/login',
            json={'email': 'admin@example.com', 'password': 'password123'}
        )

        created = self.client.post(
            '/api/incidents',
            json={
                'title': 'API down',
                'application': 'Payments',
                'description': 'Gateway unavailable',
                'priority': 'P1'
            }
        )
        ticket_id = created.json['id']

        archived = self.client.delete(
            f'/api/incidents/{ticket_id}'
        )
        self.assertEqual(archived.status_code, 200)
        self.assertEqual(
            self.client.delete(
                f'/api/incidents/{ticket_id}'
            ).status_code,
            409
        )
        self.assertEqual(
            self.client.patch(
                f'/api/incidents/{ticket_id}',
                json={'status': 'Closed'}
            ).status_code,
            409
        )
        self.assertEqual(self.client.get('/api/incidents').json['total'], 0)
        self.assertEqual(
            self.client.get('/api/admin/incident-history').json['total'],
            2
        )

    def test_auth_required(self):
        self.assertEqual(self.client.get('/api/incidents').status_code,401)
    def test_validation(self):
        self.assertEqual(self.client.post('/api/register',json={'name':'A','email':'bad','password':'123','role':'admin'}).status_code,400)

if __name__=='__main__': unittest.main()
