from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

SLA_HOURS = {'P1': 4, 'P2': 8, 'P3': 24}  # Demonstration policy, customize for your organization.

@dataclass
class User:
    id: int
    name: str
    email: str
    role: str

@dataclass
class Incident:
    id: int
    title: str
    priority: str
    status: str

class SLAService:
    @staticmethod
    def details(row):
        created = datetime.fromisoformat(row['created_at']).replace(tzinfo=timezone.utc)
        due = created + timedelta(hours=SLA_HOURS[row['priority']])
        finished = row['resolved_at']
        end = datetime.fromisoformat(finished).replace(tzinfo=timezone.utc) if finished else datetime.now(timezone.utc)
        return {'due_at': due.isoformat(), 'sla_hours': SLA_HOURS[row['priority']],
                'breached': end > due, 'remaining_minutes': max(0, int((due-end).total_seconds()/60))}

class TroubleshootingBot:
    RULES = [
      (('cpu','processor'), 'Check top CPU-consuming processes, recent deployments, traffic spikes, and thread dumps. Escalate if sustained CPU exceeds your agreed threshold.'),
      (('memory','ram','oom'), 'Check memory trend, process RSS, garbage collection, and out-of-memory logs. Capture diagnostics before restarting.'),
      (('database','sql','connection'), 'Verify database availability, connection pool exhaustion, slow queries, credentials, and network reachability.'),
      (('timeout','latency','response','slow'), 'Inspect request latency, upstream dependencies, application logs, and network errors. Compare against baseline.'),
      (('sla','breach'), 'Review ticket priority, creation time, SLA deadline, assignee, and escalation path. Update stakeholders.'),
      (('login','authentication','password'), 'Check account status, login errors, session expiration, and identity provider availability. Never share passwords in tickets.'),
      (('p1','critical'), 'For P1: acknowledge immediately, assign an owner, open an incident bridge, assess impact, and follow the escalation policy.'),
    ]
    def reply(self, message, incident=None):
        text = message.lower()
        for terms, answer in self.RULES:
            if any(term in text for term in terms): return answer
        if incident: return f"Incident #{incident['id']} is {incident['status']} ({incident['priority']}). Check logs, impact, ownership and SLA before deciding the next step."
        return 'I can help with CPU, memory, database, response time, login, SLA, or P1 incidents. Describe the symptoms or provide a ticket ID.'
