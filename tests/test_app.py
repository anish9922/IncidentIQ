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
    def test_auth_required(self):
        self.assertEqual(self.client.get('/api/incidents').status_code,401)
    def test_validation(self):
        self.assertEqual(self.client.post('/api/register',json={'name':'A','email':'bad','password':'123','role':'admin'}).status_code,400)

if __name__=='__main__': unittest.main()
