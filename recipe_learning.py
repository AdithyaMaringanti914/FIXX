import json
import os
import time
import secrets
from typing import List, Dict, Optional

UNKNOWN_STORE = "unknown_issues.json"
DRAFT_STORE = "recipes_pending_review.json"
KB_STORE = "recipes.json"

def _read_json(path: str) -> List[Dict]:
    try:
        if not os.path.exists(path):
            return []
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except Exception:
        return []

def _write_json(path: str, data: List[Dict]) -> bool:
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False

def _normalize_text(text: str) -> str:
    return " ".join((text or "").lower().strip().split())

def upsert_unknown_issue(raw_text: str, snapshot: Optional[Dict] = None) -> Dict:
    store = _read_json(UNKNOWN_STORE)
    norm = _normalize_text(raw_text)
    now = time.time()
    found = None
    for rec in store:
        if rec.get("normalized_text") == norm:
            found = rec
            break
    if found:
        found["last_seen_at"] = now
        found["count"] = int(found.get("count", 1)) + 1
        ss = found.get("sample_snapshots") or []
        if snapshot:
            if len(ss) < 5:
                ss.append(snapshot)
            found["sample_snapshots"] = ss
    else:
        entry = {
            "id": secrets.token_hex(8),
            "normalized_text": norm,
            "raw_text": raw_text,
            "first_seen_at": now,
            "last_seen_at": now,
            "count": 1,
            "sample_snapshots": [snapshot] if snapshot else []
        }
        store.append(entry)
        found = entry
    _write_json(UNKNOWN_STORE, store)
    return found

def get_candidate_unknowns(min_count: int = 3) -> List[Dict]:
    store = _read_json(UNKNOWN_STORE)
    cands = [r for r in store if int(r.get("count", 0)) >= int(min_count)]
    cands.sort(key=lambda r: float(r.get("last_seen_at") or 0.0), reverse=True)
    return cands

def propose_recipe_for_unknown(issue: Dict) -> Dict:
    norm = issue.get("normalized_text") or ""
    title = norm[:60]
    ic = norm.replace(" ", "_")[:50]
    steps = [
        {
            "id": secrets.token_hex(6),
            "label": "Open Task Manager",
            "kind": "python_tool",
            "payload": {"tool_name": "open_task_manager", "params": {}},
            "needs_admin": False,
            "risk_level": "LOW",
            "user_title": "Inspect processes",
            "user_explanation": "Check for heavy or suspicious apps."
        },
        {
            "id": secrets.token_hex(6),
            "label": "Clear temporary files",
            "kind": "python_tool",
            "payload": {"tool_name": "clear_temp_files", "params": {}},
            "needs_admin": False,
            "risk_level": "LOW",
            "user_title": "Clear cache",
            "user_explanation": "Remove temp files to reduce background load."
        }
    ]
    draft = {
        "id": secrets.token_hex(8),
        "normalized_texts": [norm],
        "suggested_issue_class": ic,
        "suggested_title": title or "New Issue",
        "suggested_patterns": [norm.split(" ")[0], norm],
        "steps": steps,
        "created_at": time.time(),
        "status": "pending"
    }
    drafts = _read_json(DRAFT_STORE)
    drafts.append(draft)
    _write_json(DRAFT_STORE, drafts)
    return draft

def list_pending_drafts() -> List[Dict]:
    drafts = _read_json(DRAFT_STORE)
    return [d for d in drafts if d.get("status") == "pending"]

def get_draft(draft_id: str) -> Optional[Dict]:
    drafts = _read_json(DRAFT_STORE)
    for d in drafts:
        if d.get("id") == draft_id:
            return d
    return None

def approve_draft(draft_id: str) -> bool:
    drafts = _read_json(DRAFT_STORE)
    kb = _read_json(KB_STORE)
    target = None
    for d in drafts:
        if d.get("id") == draft_id:
            target = d
            break
    if not target:
        return False
    rec = {
        "issue_class": target.get("suggested_issue_class"),
        "title": target.get("suggested_title"),
        "patterns": target.get("suggested_patterns") or [],
        "steps": target.get("steps") or []
    }
    kb.append(rec)
    target["status"] = "approved"
    _write_json(KB_STORE, kb)
    _write_json(DRAFT_STORE, drafts)
    return True

def reject_draft(draft_id: str) -> bool:
    drafts = _read_json(DRAFT_STORE)
    target = None
    for d in drafts:
        if d.get("id") == draft_id:
            target = d
            break
    if not target:
        return False
    target["status"] = "rejected"
    _write_json(DRAFT_STORE, drafts)
    return True
