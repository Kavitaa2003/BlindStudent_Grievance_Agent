"""
The agent orchestration loop:

  message -> (LLM available?) -> LLM turn -> JSON action? -> validate -> execute tool -> speak result
                                -> plain text? -> just speak it (question / clarification)
          -> (LLM unavailable) -> rule-based fallback -> execute tool -> speak result

This module is the ONLY place that decides which tool actually runs, and
it always executes tools through app/agent/tool_registry.py + the
authenticated `user` dict from the JWT — the model itself never receives
raw database access, and it never picks up a stronger identity than the
one already verified by the API layer.
"""
import logging

from app.agent import fallback_router, memory
from app.agent.prompts import build_system_prompt
from app.agent.tool_registry import get_tool
from app.agent.validation import validate_arguments, describe_pending_action
from app.ai.llm import get_llm_provider, extract_json_action

logger = logging.getLogger("agent")

REQUIRED_GRIEVANCE_SLOTS = ["subject", "description", "category", "priority"]

SLOT_QUESTIONS = {
    "subject": "Sure. What is the problem about, in a few words?",
    "description": "Please tell me what exactly happened.",
    "category": ("What category does this belong to? For example: Examination, Academics, Fees, "
                 "Scholarship, Hostel, Library, Infrastructure, Faculty, Administration, Accessibility, or Other."),
    "priority": "What priority would you like: Low, Medium, High, or Urgent?",
    "isAnonymous": "Would you like to submit this grievance anonymously? Say anonymous or identified.",
}


async def handle_message(db, user: dict, message: str, conversation_id: str | None, language: str = "en-US") -> dict:
    if not conversation_id:
        conversation_id = memory.new_conversation_id()
    session = memory.get_session(user["userId"], conversation_id)
    memory.append_turn(session, "user", message)

    # 1. A confirmation was pending from a previous turn — handle yes/no first,
    #    regardless of whether the LLM is available, so behavior is consistent.
    if session["pending_action"]:
        result = await _handle_pending_confirmation(db, user, session, message)
        memory.save_session(user["userId"], conversation_id, session)
        result["conversation_id"] = conversation_id
        return result

    # 2. We're mid-way through slot-filling a new grievance.
    if session["slots"].get("_in_progress"):
        result = await _continue_grievance_flow(db, user, session, message)
        memory.save_session(user["userId"], conversation_id, session)
        result["conversation_id"] = conversation_id
        return result

    # Make the submission mode an explicit, deterministic choice regardless
    # of whether the local model is available.
    matched_intent = fallback_router.route(message)
    if matched_intent and matched_intent["action"] == "START_GRIEVANCE_FLOW":
        result = await _fallback_turn(db, user, session, message)
        memory.save_session(user["userId"], conversation_id, session)
        result["conversation_id"] = conversation_id
        result["source"] = "fallback"
        return result

    # A direct, authenticated database lookup is more reliable than asking
    # a small local model to choose the user's grievance-listing action.
    if fallback_router.route(message) == {"action": "get_my_grievances", "arguments": {}}:
        result = await _my_grievances_turn(db, user, session)
        memory.save_session(user["userId"], conversation_id, session)
        result["conversation_id"] = conversation_id
        result["source"] = "fallback"
        return result

    # 3. Try the local LLM first.
    provider = get_llm_provider()
    if await provider.is_available():
        try:
            result = await _llm_turn(db, user, session, message, provider, language)
            memory.save_session(user["userId"], conversation_id, session)
            result["conversation_id"] = conversation_id
            result["source"] = "llm"
            return result
        except Exception as e:
            logger.warning("LLM turn failed, falling back to rule-based router: %s", e)

    # 4. Fallback: rule-based intent router (fully offline).
    result = await _fallback_turn(db, user, session, message)
    memory.save_session(user["userId"], conversation_id, session)
    result["conversation_id"] = conversation_id
    result["source"] = "fallback"
    return result


async def _llm_turn(db, user, session, message, provider, language="en-US") -> dict:
    system_prompt = build_system_prompt(language)
    raw = await provider.generate(system_prompt, session["history"])
    action = extract_json_action(raw)

    if action is None:
        # Plain-text clarification / conversational reply from the model.
        memory.append_turn(session, "assistant", raw.strip())
        return {"response": raw.strip(), "action": None, "data": None, "awaiting_confirmation": False}

    tool_name = action.get("action")
    try:
        arguments = validate_arguments(tool_name, action.get("arguments", {}), draft=True)
    except ValueError:
        reply = "I couldn't interpret that request safely. Please rephrase it."
        memory.append_turn(session, "assistant", reply)
        return {"response": reply, "action": None, "data": None, "awaiting_confirmation": False}
    if tool_name == "create_grievance":
        arguments.pop("isAnonymous", None)
        session["slots"] = {"_in_progress": True, "_flow": "choose_submission_mode", "draft": arguments}
        question = SLOT_QUESTIONS["isAnonymous"]
        memory.append_turn(session, "assistant", question)
        return {"response": question, "action": None, "data": None, "awaiting_confirmation": False}
    tool_spec = get_tool(tool_name)

    if tool_spec is None:
        reply = "Sorry, I couldn't do that. Could you rephrase your request?"
        memory.append_turn(session, "assistant", reply)
        return {"response": reply, "action": None, "data": None, "awaiting_confirmation": False}

    if tool_spec["requires_confirmation"]:
        session["pending_action"] = {"action": tool_name, "arguments": arguments}
        confirm_msg = describe_pending_action(tool_name, arguments)
        memory.append_turn(session, "assistant", confirm_msg)
        return {"response": confirm_msg, "action": tool_name, "data": None, "awaiting_confirmation": True}

    data = await _execute_tool(db, user, tool_name, arguments)
    reply = _summarize_result(tool_name, data)
    memory.append_turn(session, "assistant", reply)
    return {"response": reply, "action": tool_name, "data": data, "awaiting_confirmation": False}


async def _fallback_turn(db, user, session, message) -> dict:
    confirm = fallback_router.is_confirmation(message)
    if confirm is not None:
        # No pending action to confirm — nothing to do with a stray yes/no.
        reply = "There's nothing waiting for confirmation right now. How can I help?"
        memory.append_turn(session, "assistant", reply)
        return {"response": reply, "action": None, "data": None, "awaiting_confirmation": False}

    matched = fallback_router.route(message)
    if matched is None:
        reply = ("I couldn't quite understand that. You can say things like "
                 "'show my grievances', 'check G1024', 'show pending complaints', "
                 "'read my notifications', or 'submit a grievance'.")
        memory.append_turn(session, "assistant", reply)
        return {"response": reply, "action": None, "data": None, "awaiting_confirmation": False}

    if matched["action"] == "START_GRIEVANCE_FLOW":
        session["slots"] = {"_in_progress": True}
        question = SLOT_QUESTIONS["subject"]
        memory.append_turn(session, "assistant", question)
        return {"response": question, "action": None, "data": None, "awaiting_confirmation": False}

    if matched["action"] == "ASK_FOR_GRIEVANCE_ID":
        session["slots"] = {"_in_progress": True, "_flow": "status_lookup"}
        reply = "Please tell me the grievance ID. For example, G1024."
        memory.append_turn(session, "assistant", reply)
        return {"response": reply, "action": None, "data": None, "awaiting_confirmation": False}

    tool_spec = get_tool(matched["action"])
    arguments = matched["arguments"]

    if matched["action"] == "delete_not_supported":
        grievance_id = arguments["grievance_id"]
        reply = (f"Grievance {grievance_id} cannot be deleted because it is kept as an audit record. "
                 f"If the issue is finished, you can say close grievance {grievance_id}.")
        memory.append_turn(session, "assistant", reply)
        return {"response": reply, "action": None, "data": None, "awaiting_confirmation": False}

    if tool_spec["requires_confirmation"]:
        # add_grievance_response needs the text; ask for it first via slot flow.
        if matched["action"] == "add_grievance_response" and "text" not in arguments:
            session["slots"] = {"_in_progress": True, "_flow": "add_response", "grievance_id": arguments["grievance_id"]}
            question = "What would you like to add to this grievance?"
            memory.append_turn(session, "assistant", question)
            return {"response": question, "action": None, "data": None, "awaiting_confirmation": False}

        session["pending_action"] = {"action": matched["action"], "arguments": arguments}
        confirm_msg = f"Are you sure you want to {matched['action'].replace('_', ' ')} {arguments.get('grievance_id', '')}?".strip()
        memory.append_turn(session, "assistant", confirm_msg)
        return {"response": confirm_msg, "action": matched["action"], "data": None, "awaiting_confirmation": True}

    data = await _execute_tool(db, user, matched["action"], arguments)
    reply = _summarize_result(matched["action"], data)
    memory.append_turn(session, "assistant", reply)
    return {"response": reply, "action": matched["action"], "data": data, "awaiting_confirmation": False}


async def _my_grievances_turn(db, user, session) -> dict:
    data = await _execute_tool(db, user, "get_my_grievances", {})
    if not data.get("ok", True):
        reply = "Sorry, I couldn't retrieve your grievances right now. Please try again."
        data = {"ok": False, "grievances": [], "count": 0}
    else:
        reply = _summarize_result("get_my_grievances", data)
    memory.append_turn(session, "assistant", reply)
    return {"response": reply, "action": "get_my_grievances", "data": data, "awaiting_confirmation": False}


async def _continue_grievance_flow(db, user, session, message) -> dict:
    slots = session["slots"]

    if slots.get("_flow") == "choose_submission_mode":
        anonymity = fallback_router.parse_anonymity_choice(message)
        if anonymity is None:
            reply = "Please choose one: say anonymous to hide your account identity from staff, or identified to share it with staff."
            memory.append_turn(session, "assistant", reply)
            return {"response": reply, "action": None, "data": None, "awaiting_confirmation": False}
        draft = slots["draft"]
        draft["isAnonymous"] = anonymity
        session["slots"] = {}
        session["pending_action"] = {"action": "create_grievance", "arguments": draft}
        reply = (f"I have prepared the grievance. Submission mode: {'anonymous' if anonymity else 'identified'}. "
                 "Would you like me to submit it? Say yes or no.")
        memory.append_turn(session, "assistant", reply)
        return {"response": reply, "action": "create_grievance", "data": None, "awaiting_confirmation": True}

    if slots.get("_flow") == "status_lookup":
        grievance_id = fallback_router.extract_grievance_id(message)
        if not grievance_id:
            reply = "I need the grievance ID to check its status. Please say an ID such as G1024."
            memory.append_turn(session, "assistant", reply)
            return {"response": reply, "action": None, "data": None, "awaiting_confirmation": False}

        session["slots"] = {}
        data = await _execute_tool(db, user, "get_grievance_status", {"grievance_id": grievance_id})
        reply = _summarize_result("get_grievance_status", data)
        memory.append_turn(session, "assistant", reply)
        return {"response": reply, "action": "get_grievance_status", "data": data, "awaiting_confirmation": False}

    if slots.get("_flow") == "add_response":
        session["pending_action"] = {"action": "add_grievance_response",
                                      "arguments": {"grievance_id": slots["grievance_id"], "text": message}}
        session["slots"] = {}
        confirm_msg = f"I'll add this to grievance {slots['grievance_id']}. Shall I go ahead?"
        memory.append_turn(session, "assistant", confirm_msg)
        return {"response": confirm_msg, "action": "add_grievance_response", "data": None, "awaiting_confirmation": True}

    if slots.get("_flow") == "review_add_details":
        draft = slots["draft"]
        draft["description"] = f"{draft['description']} Additional details: {message.strip()}"
        session["slots"] = {}
        session["pending_action"] = {"action": "create_grievance", "arguments": draft}
        summary = (f"I have updated your grievance. Subject: {draft['subject']}. "
                   f"Description: {draft['description']}. Category: {draft['category']}. "
                   f"Priority: {draft['priority']}. Submission mode: {'anonymous' if draft.get('isAnonymous', False) else 'identified'}. "
                   f"Would you like to add more details, or should I submit it? "
                   f"Say add more details or submit it.")
        memory.append_turn(session, "assistant", summary)
        return {"response": summary, "action": "create_grievance", "data": None, "awaiting_confirmation": True}

    # New-grievance slot filling.
    if "subject" not in slots:
        slots["subject"] = message.strip()
        question = SLOT_QUESTIONS["description"]
    elif "description" not in slots:
        slots["description"] = message.strip()
        guessed = fallback_router.guess_category(slots["subject"] + " " + slots["description"])
        if guessed:
            slots["category"] = guessed
            question = SLOT_QUESTIONS["priority"]
        else:
            question = SLOT_QUESTIONS["category"]
    elif "category" not in slots:
        guessed = fallback_router.guess_category(message) or "Other"
        slots["category"] = guessed
        question = SLOT_QUESTIONS["priority"]
    elif "priority" not in slots:
        priority = fallback_router.extract_priority(message) or "MEDIUM"
        slots["priority"] = priority
        question = SLOT_QUESTIONS["isAnonymous"]
    elif "isAnonymous" not in slots:
        anonymity = fallback_router.parse_anonymity_choice(message)
        if anonymity is None:
            question = "Please choose one: say anonymous to hide your account identity from staff, or identified to share it with staff."
            memory.append_turn(session, "assistant", question)
            return {"response": question, "action": None, "data": None, "awaiting_confirmation": False}
        slots["isAnonymous"] = anonymity
        summary = (f"I have prepared your grievance. Subject: {slots['subject']}. "
                   f"Description: {slots['description']}. Category: {slots['category']}. "
                   f"Priority: {slots['priority']}. Submission mode: {'anonymous' if slots['isAnonymous'] else 'identified'}. "
                   f"Would you like to add more details, or should I submit it? "
                   f"Say add more details or submit it.")
        session["pending_action"] = {
            "action": "create_grievance",
            "arguments": {**{k: slots[k] for k in REQUIRED_GRIEVANCE_SLOTS}, "isAnonymous": slots["isAnonymous"]},
        }
        session["slots"] = {}
        memory.append_turn(session, "assistant", summary)
        return {"response": summary, "action": "create_grievance", "data": None, "awaiting_confirmation": True}
    else:
        question = "Let's continue — could you repeat that?"

    memory.append_turn(session, "assistant", question)
    return {"response": question, "action": None, "data": None, "awaiting_confirmation": False}


async def _handle_pending_confirmation(db, user, session, message) -> dict:
    confirm = fallback_router.is_confirmation(message)
    pending = session["pending_action"]

    message_lower = message.strip().lower()
    if pending["action"] == "create_grievance" and any(phrase in message_lower for phrase in [
        "add more", "add detail", "add information", "more detail", "more information",
    ]):
        session["pending_action"] = None
        session["slots"] = {"_in_progress": True, "_flow": "review_add_details", "draft": pending["arguments"]}
        reply = "Please tell me the additional details you would like to include."
        memory.append_turn(session, "assistant", reply)
        return {"response": reply, "action": None, "data": None, "awaiting_confirmation": False}

    if confirm is False:
        session["pending_action"] = None
        reply = "Okay, I've cancelled that."
        memory.append_turn(session, "assistant", reply)
        return {"response": reply, "action": None, "data": None, "awaiting_confirmation": False}

    if confirm is not True:
        reply = "Sorry, should I go ahead? Please say yes or no."
        memory.append_turn(session, "assistant", reply)
        return {"response": reply, "action": pending["action"], "data": None, "awaiting_confirmation": True}

    session["pending_action"] = None
    data = await _execute_tool(db, user, pending["action"], pending["arguments"])
    reply = _summarize_result(pending["action"], data)
    memory.append_turn(session, "assistant", reply)
    return {"response": reply, "action": pending["action"], "data": data, "awaiting_confirmation": False}


async def _execute_tool(db, user, tool_name: str, arguments: dict) -> dict:
    tool_spec = get_tool(tool_name)
    if tool_spec is None:
        return {"ok": False, "error": f"Unknown tool {tool_name}"}
    try:
        validated = validate_arguments(tool_name, arguments)
        return await tool_spec["fn"](db, user, validated)
    except ValueError as e:
        return {"ok": False, "error": str(e)}
    except Exception as e:
        logger.exception("Tool execution failed: %s", tool_name)
        return {"ok": False, "error": "The requested action could not be completed."}


def _summarize_result(action: str, data: dict) -> str:
    if not data.get("ok", True):
        return f"Sorry, I couldn't complete that. {data.get('error', '')}".strip()

    if action == "create_grievance":
        g = data["grievance"]
        visibility = " anonymously" if g.get("isAnonymous", False) else ""
        return f"Your grievance has been submitted{visibility}. Your grievance ID is {g['grievanceId']}."
    if action == "get_grievance_status":
        return f"Grievance {data['grievanceId']} is currently {data['status'].replace('_', ' ').title()}. {data.get('explanation', '')}"
    if action == "get_grievance_by_id":
        g = data["grievance"]
        return (f"Grievance {g['grievanceId']}: {g['subject']}. Status is {g['status'].replace('_', ' ').title()}, "
                f"priority {g['priority'].title()}.")
    if action in ("get_my_grievances", "get_pending_grievances"):
        count = data["count"]
        if count == 0:
            return "You have not submitted any grievances yet." if action == "get_my_grievances" else "You have no grievances matching that right now."
        if action == "get_my_grievances":
            rows = [
                f"Grievance ID: {g['grievanceId']}; Grievance Name: {g['subject']}; "
                f"Grievance Status: {_display_status(g['status'])}; "
                f"Submission Type: {'Anonymous' if g.get('isAnonymous', False) else 'Identified'}"
                for g in data["grievances"]
            ]
            return "Your Grievances\n" + "\n".join(rows)
        ids = ", ".join(g["grievanceId"] for g in data["grievances"][:5])
        return f"You have {count} grievance{'s' if count != 1 else ''}: {ids}."
    if action == "get_notifications":
        count = data["count"]
        if count == 0:
            return "You have no notifications."
        latest = data["notifications"][0]
        return f"You have {count} notification{'s' if count != 1 else ''}. Latest: {latest['message']}"
    if action == "close_grievance":
        return f"Grievance {data['grievanceId']} has been closed."
    if action == "reopen_grievance":
        return f"Grievance {data['grievanceId']} has been reopened."
    if action == "add_grievance_response":
        return f"Your update has been added to grievance {data['grievanceId']}."
    if action == "get_dashboard_summary":
        return f"You have {data['total']} grievances in total."
    if action == "get_student_profile":
        p = data["profile"]
        return f"You are logged in as {p['name']}, role {p['role']}."
    return "Done."


def _display_status(status: str) -> str:
    labels = {
        "SUBMITTED": "Pending Admin Approval",
        "FORWARDED_TO_OFFICER": "Forwarded to Officer",
    }
    return labels.get(status, status.replace("_", " ").title())
