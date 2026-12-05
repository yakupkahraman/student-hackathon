"""Her yazma islemi bir denetim kaydi birakir: hangi ajan, hangi konusmada, neyi degistirdi."""
import json

from . import db, session


def record(server: str, tool: str, details: dict) -> None:
    s = session.current()
    db.insert("audit_log", {
        "ts": session.now_iso(),
        "patient_id": s.patient_id,
        "agent_role": s.agent_role,
        "conversation_id": s.conversation_id,
        "server": server,
        "tool": tool,
        "details": json.dumps(details, ensure_ascii=False, default=str),
    })
