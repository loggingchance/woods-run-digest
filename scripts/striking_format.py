"""Format the established daily striking parent and separate source reply without publication."""
import re
from datetime import datetime
from zoneinfo import ZoneInfo

CHRISTMAS_DATE = '2026-12-25'
CHRISTMAS_APPROVAL = 'owner-christmas-recovery-2026-12-25'
CHRISTMAS_TEXT = "In a 2020 NIST demonstration using two seven-foot Douglas firs cut four weeks earlier, the unwatered tree caught fire on the first try, while the watered one never sustained ignition in three attempts."
CHRISTMAS_SOURCE = "https://www.nist.gov/publications/fire-hazards-dry-versus-watered-christmas-trees"

def christmas_recovery(request, date):
    if date != CHRISTMAS_DATE or request.get('date') != date or request.get('action') != 'schedule_striking' or request.get('recovery_approval') != CHRISTMAS_APPROVAL:
        return False
    try:
        due = datetime.fromisoformat(request['due_at'].replace('Z','+00:00'))
        return due.tzinfo is not None and due.astimezone(ZoneInfo('America/New_York')).date().isoformat() == date and due.astimezone(ZoneInfo('America/Denver')).date().isoformat() == date
    except (KeyError, ValueError, TypeError):
        return False

def current_format(issue, request):
    """New dated editorial format: preserve the parent words and move only the source URL to a reply."""
    if christmas_recovery(request, issue.get('date')):
        return CHRISTMAS_TEXT, CHRISTMAS_SOURCE
    text = issue['strikingText'].strip()
    reply = issue.get('strikingReply')
    if not reply:
        # Compatibility with earlier canonical authors: split only one exact trailing HTTPS URL.
        match = re.fullmatch(r'(.*?)\s+(https://[^\s]+)', text, re.S)
        if match and len(re.findall(r'https?://|www\.', text, re.I)) == 1:
            text, reply = match.group(1).rstrip(), match.group(2)
    if reply:
        if not isinstance(reply, str) or not re.fullmatch(r'https://[^\s]+', reply) or not text or re.search(r'https?://|www\.', text, re.I):
            raise ValueError('Invalid striking text-only parent / source reply')
        if len(reply) > 280:
            raise ValueError('Striking source reply exceeds 280 characters')
    return text, reply
