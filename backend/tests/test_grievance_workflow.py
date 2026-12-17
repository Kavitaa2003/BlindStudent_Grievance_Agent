import asyncio
from copy import deepcopy
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.models.grievance import GrievanceStatus
from app.schemas.auth import RegisterRequest
from app.schemas.grievance import GrievanceCreate, GrievanceUpdate
from app.services import auth_service, grievance_service


class FakeCollection:
    def __init__(self, documents=None):
        self.documents = deepcopy(documents or [])

    async def find_one(self, query, projection=None):
        return deepcopy(next((doc for doc in self.documents if self._matches(doc, query)), None))

    async def update_one(self, query, update):
        for doc in self.documents:
            if self._matches(doc, query):
                doc.update(deepcopy(update.get("$set", {})))
                for key, value in update.get("$push", {}).items():
                    doc.setdefault(key, []).append(deepcopy(value))
                return SimpleNamespace(modified_count=1)
        return SimpleNamespace(modified_count=0)

    async def insert_one(self, doc):
        self.documents.append(deepcopy(doc))

    def find(self, query, projection=None):
        return FakeCursor([doc for doc in self.documents if self._matches(doc, query)])

    @staticmethod
    def _matches(doc, query):
        for key, value in query.items():
            if isinstance(value, dict) and "$in" in value:
                if doc.get(key) not in value["$in"]:
                    return False
            elif doc.get(key) != value:
                return False
        return True


def fake_db(status_value="SUBMITTED"):
    return SimpleNamespace(
        grievances=FakeCollection([{
            "grievanceId": "G9001", "studentId": "U1001", "subject": "Exam concern",
            "description": "Incorrect timetable", "category": "Examination", "priority": "HIGH",
            "status": status_value, "assignedOfficer": None, "responses": [], "statusHistory": [],
            "createdAt": datetime.now(timezone.utc), "updatedAt": datetime.now(timezone.utc),
        }]),
        users=FakeCollection([{"userId": "U2001", "role": "OFFICER", "name": "Assigned Officer"}]),
        audit_logs=FakeCollection(),
        notifications=FakeCollection(),
    )


class FakeCursor:
    def __init__(self, documents):
        self.documents = deepcopy(documents)

    def sort(self, *_args):
        return self

    def __aiter__(self):
        self._index = 0
        return self

    async def __anext__(self):
        if self._index >= len(self.documents):
            raise StopAsyncIteration
        document = self.documents[self._index]
        self._index += 1
        return document


def test_public_registration_role_is_not_accepted_as_authority():
    request = RegisterRequest(name="New User", email="new@example.com", password="Password123", role="ADMIN")
    assert not hasattr(request, "role")

    async def register():
        db = SimpleNamespace(users=FakeCollection())
        result = await auth_service.register_user(db, request)
        assert result["user"]["role"] == "STUDENT"
        assert db.users.documents[0]["role"] == "STUDENT"

    asyncio.run(register())


def test_update_schema_rejects_client_controlled_assignment_and_identity_fields():
    with pytest.raises(ValidationError):
        GrievanceUpdate(status="IN_PROGRESS", assignedOfficer="U9999")
    with pytest.raises(ValidationError):
        GrievanceUpdate(status="IN_PROGRESS", studentId="U9999")
    with pytest.raises(ValidationError):
        GrievanceUpdate(isAnonymous=False)
    with pytest.raises(ValidationError):
        GrievanceCreate(subject="Issue", description="A valid issue", category="Other", studentId="U9999")


def test_admin_approval_persists_assignment_and_cannot_repeat():
    async def approve_flow():
        db = fake_db()
        admin = {"userId": "U3001", "role": "ADMIN"}
        approved = await grievance_service.approve_grievance(db, "G9001", admin, "U2001")
        assert approved["status"] == GrievanceStatus.FORWARDED_TO_OFFICER.value
        assert approved["assignedOfficer"] == "U2001"
        assert "approvedBy" not in approved
        assert "changedBy" not in approved["statusHistory"][-1]
        with pytest.raises(HTTPException) as exc:
            await grievance_service.approve_grievance(db, "G9001", admin, "U2001")
        assert exc.value.status_code == 409

    asyncio.run(approve_flow())


def test_only_valid_officer_accounts_can_be_assigned():
    async def invalid_officer():
        db = fake_db()
        with pytest.raises(HTTPException) as exc:
            await grievance_service.approve_grievance(db, "G9001", {"userId": "U3001", "role": "ADMIN"}, "U3001")
        assert exc.value.status_code == 400

    asyncio.run(invalid_officer())


def test_student_submission_waits_for_admin_and_records_history():
    async def submit():
        db = fake_db()
        db.grievances = FakeCollection()
        payload = GrievanceCreate(subject="Exam date issue", description="The exam date is incorrect.", category="Examination")
        result = await grievance_service.create_grievance(db, {"userId": "U1001", "role": "STUDENT"}, payload)
        assert result["status"] == GrievanceStatus.SUBMITTED.value
        assert result["assignedOfficer"] is None
        assert result["statusHistory"][0]["status"] == GrievanceStatus.SUBMITTED.value

    asyncio.run(submit())


def test_admin_rejection_persists_reason_and_prevents_reprocessing():
    async def reject_flow():
        db = fake_db()
        admin = {"userId": "U3001", "role": "ADMIN"}
        result = await grievance_service.reject_grievance(db, "G9001", admin, "Please provide supporting documentation.")
        assert result["status"] == GrievanceStatus.REJECTED.value
        assert result["rejectionReason"] == "Please provide supporting documentation."
        assert "note" not in result["statusHistory"][-1]
        with pytest.raises(HTTPException) as repeated:
            await grievance_service.reject_grievance(db, "G9001", admin, "Duplicate attempt")
        assert repeated.value.status_code == 409

    asyncio.run(reject_flow())


def test_officer_assignment_and_status_transitions_are_enforced():
    async def process():
        db = fake_db()
        db.grievances.documents[0]["status"] = GrievanceStatus.FORWARDED_TO_OFFICER.value
        db.grievances.documents[0]["assignedOfficer"] = "U2001"
        db.grievances.documents[0]["isAnonymous"] = True
        officer = {"userId": "U2001", "role": "OFFICER"}
        result = await grievance_service.update_grievance(
            db, "G9001", officer, GrievanceUpdate(status=GrievanceStatus.UNDER_REVIEW),
        )
        assert result["status"] == GrievanceStatus.UNDER_REVIEW.value
        assert result["isAnonymous"] is True
        assert "studentId" not in result
        with pytest.raises(HTTPException) as invalid_transition:
            await grievance_service.update_grievance(
                db, "G9001", officer, GrievanceUpdate(status=GrievanceStatus.FORWARDED_TO_OFFICER),
            )
        assert invalid_transition.value.status_code == 409
        with pytest.raises(HTTPException) as wrong_officer:
            await grievance_service.get_grievance_by_id(db, "G9001", {"userId": "U2999", "role": "OFFICER"})
        assert wrong_officer.value.status_code == 403

    asyncio.run(process())


def test_students_cannot_approve_or_process_grievances():
    async def deny_student():
        db = fake_db()
        student = {"userId": "U1001", "role": "STUDENT"}
        with pytest.raises(HTTPException) as approval:
            await grievance_service.approve_grievance(db, "G9001", student, "U2001")
        assert approval.value.status_code == 403
        with pytest.raises(HTTPException) as update:
            await grievance_service.update_grievance(db, "G9001", student, GrievanceUpdate(status="UNDER_REVIEW"))
        assert update.value.status_code == 403

    asyncio.run(deny_student())


def test_agent_my_grievances_lookup_uses_verified_user_identity(monkeypatch):
    from app.agent import agent

    async def execute(_db, user, tool_name, arguments):
        assert user == {"userId": "U1001", "role": "STUDENT"}
        assert tool_name == "get_my_grievances"
        assert arguments == {}
        return {"ok": True, "count": 1, "grievances": [{
            "grievanceId": "G9001", "subject": "Exam concern", "status": "SUBMITTED",
        }]}

    monkeypatch.setattr(agent, "_execute_tool", execute)
    monkeypatch.setattr(agent, "get_llm_provider", lambda: (_ for _ in ()).throw(AssertionError("LLM should not receive list intent")))

    async def send():
        result = await agent.handle_message(
            object(), {"userId": "U1001", "role": "STUDENT"}, "show my grievances", None,
        )
        assert result["action"] == "get_my_grievances"
        assert "Grievance ID: G9001" in result["response"]
        assert "Grievance Name: Exam concern" in result["response"]
        assert "Grievance Status: Pending Admin Approval" in result["response"]

    asyncio.run(send())


def test_grievance_list_query_isolated_between_students():
    async def list_by_owner():
        db = fake_db()
        db.grievances.documents.append({
            "grievanceId": "G9002", "studentId": "U2002", "subject": "Other student's record",
            "status": "IN_PROGRESS", "createdAt": datetime.now(timezone.utc),
        })
        own = await grievance_service.get_my_grievances(db, "U1001")
        other = await grievance_service.get_my_grievances(db, "U2002")
        assert [item["grievanceId"] for item in own] == ["G9001"]
        assert [item["grievanceId"] for item in other] == ["G9002"]

    asyncio.run(list_by_owner())


def test_anonymous_and_identified_creation_keep_private_owner_only_in_database():
    async def create_both():
        db = fake_db()
        db.grievances = FakeCollection()
        student = {"userId": "U1001", "role": "STUDENT"}
        anonymous = await grievance_service.create_grievance(
            db, student, GrievanceCreate(subject="Anonymous issue", description="Private concern", category="Other", isAnonymous=True),
        )
        identified = await grievance_service.create_grievance(
            db, student, GrievanceCreate(subject="Identified issue", description="Known concern", category="Other"),
        )
        assert anonymous["isAnonymous"] is True
        assert identified["isAnonymous"] is False
        assert "studentId" not in anonymous and "studentId" not in identified
        assert all(doc["studentId"] == "U1001" for doc in db.grievances.documents)

    asyncio.run(create_both())


def test_submitter_tracks_both_modes_but_other_student_cannot_access_anonymous_record():
    async def track():
        db = fake_db()
        db.grievances.documents[0]["isAnonymous"] = True
        db.grievances.documents[0]["assignedOfficer"] = "U2001"
        db.grievances.documents.append({
            "grievanceId": "G9002", "studentId": "U1001", "subject": "Identified concern",
            "status": "IN_PROGRESS", "isAnonymous": False, "assignedOfficer": "U2001",
            "createdAt": datetime.now(timezone.utc),
        })
        own = await grievance_service.get_my_grievances(db, "U1001")
        assert {g["isAnonymous"] for g in own} == {True, False}
        assert all("studentId" not in g for g in own)
        detail = await grievance_service.get_grievance_by_id(db, "G9001", {"userId": "U1001", "role": "STUDENT"})
        assert detail["isAnonymous"] is True
        with pytest.raises(HTTPException) as not_owner:
            await grievance_service.get_grievance_by_id(db, "G9001", {"userId": "U2999", "role": "STUDENT"})
        assert not_owner.value.status_code == 403

    asyncio.run(track())


def test_admin_and_officer_dtos_redact_anonymous_submitter_identity():
    async def redact():
        db = fake_db()
        db.users.documents.append({"userId": "U1001", "role": "STUDENT", "name": "Private Student", "email": "private@example.com"})
        grievance = db.grievances.documents[0]
        grievance.update({
            "isAnonymous": True, "assignedOfficer": "U2001", "attachments": ["original-name.pdf"],
            "statusHistory": [{"status": "SUBMITTED", "changedBy": "U1001", "changedAt": "now", "note": "Private note"}],
            "responses": [
                {"responderId": "U1001", "responderRole": "STUDENT", "text": "I am the student", "createdAt": "now"},
                {"responderId": "U2001", "responderRole": "OFFICER", "text": "We are reviewing", "createdAt": "later"},
            ],
        })
        admin_record = (await grievance_service.list_grievances_for_user(db, {"userId": "U3001", "role": "ADMIN"}))[0]
        officer_record = (await grievance_service.list_grievances_for_user(db, {"userId": "U2001", "role": "OFFICER"}))[0]
        for record in (admin_record, officer_record):
            encoded = str(record)
            assert record["isAnonymous"] is True
            assert "studentId" not in record and "student" not in record
            assert "private@example.com" not in encoded and "U1001" not in encoded
            assert "attachments" not in record
            assert all("changedBy" not in item and "note" not in item for item in record["statusHistory"])
            assert all(item["responderRole"] != "STUDENT" for item in record["responses"])
            assert all("responderId" not in item for item in record["responses"])
            assert not {"ownerEmail", "privateOwnerId", "submitterName", "accountId"}.intersection(record)
        detail = await grievance_service.get_grievance_by_id(db, "G9001", {"userId": "U2001", "role": "OFFICER"})
        assert "studentId" not in detail and "student" not in detail
        admin_detail = await grievance_service.get_grievance_by_id(db, "G9001", {"userId": "U3001", "role": "ADMIN"})
        assert "studentId" not in admin_detail and "student" not in admin_detail

    asyncio.run(redact())


def test_admin_identity_visibility_is_preserved_for_identified_and_old_records_default_false():
    async def identified():
        db = fake_db()
        db.users.documents.append({"userId": "U1001", "role": "STUDENT", "name": "Aisha Khan", "email": "student@example.com"})
        record = (await grievance_service.list_grievances_for_user(db, {"userId": "U3001", "role": "ADMIN"}))[0]
        assert record["isAnonymous"] is False
        assert record["student"] == {"name": "Aisha Khan", "email": "student@example.com"}
        assert "studentId" not in record
        assert grievance_service._serialize({"grievanceId": "G0001"}, "ADMIN")["isAnonymous"] is False

    asyncio.run(identified())


def test_agent_anonymity_choice_is_explicit_and_carried_to_pending_create():
    from app.agent import agent, fallback_router

    assert fallback_router.parse_anonymity_choice("anonymous") is True
    assert fallback_router.parse_anonymity_choice("submit anonymously") is True
    assert fallback_router.parse_anonymity_choice("identified") is False
    assert fallback_router.parse_anonymity_choice("not anonymous") is False
    assert fallback_router.parse_anonymity_choice("maybe") is None

    async def prepare():
        session = {"slots": {"subject": "Noise", "description": "Late night noise", "category": "Other", "priority": "HIGH"},
                   "pending_action": None, "history": []}
        result = await agent._continue_grievance_flow(object(), {"userId": "U1001", "role": "STUDENT"}, session, "anonymous")
        assert result["awaiting_confirmation"] is True
        assert session["pending_action"]["arguments"]["isAnonymous"] is True
        assert "anonymous" in result["response"]

    asyncio.run(prepare())


def test_llm_create_action_cannot_skip_anonymity_choice():
    from app.agent import agent

    class FakeProvider:
        async def generate(self, _prompt, _history):
            return '{"action":"create_grievance","arguments":{"subject":"Noise","description":"Late noise","category":"Other","priority":"HIGH"}}'

    async def intercept():
        session = {"history": [], "slots": {}, "pending_action": None}
        result = await agent._llm_turn(object(), {"userId": "U1001", "role": "STUDENT"}, session, "report noise", FakeProvider())
        assert result["action"] is None
        assert "submit this grievance anonymously" in result["response"]
        assert session["slots"]["_flow"] == "choose_submission_mode"
        assert session["pending_action"] is None

    asyncio.run(intercept())


def test_admin_approval_of_anonymous_grievance_has_no_submitter_identity_in_response_or_messages():
    async def approve_anonymous():
        db = fake_db()
        db.grievances.documents[0]["isAnonymous"] = True
        db.users.documents.append({"userId": "U1001", "role": "STUDENT", "name": "Private Student", "email": "private@example.com"})
        response = await grievance_service.approve_grievance(
            db, "G9001", {"userId": "U3001", "role": "ADMIN"}, "U2001",
        )
        assert response["isAnonymous"] is True
        assert "studentId" not in response and "student" not in response
        assert "Private Student" not in str(response) and "private@example.com" not in str(response)
        assert "U1001" not in str(response)
        assert all("Private Student" not in notification["message"] for notification in db.notifications.documents)
        assert all("private@example.com" not in notification["message"] for notification in db.notifications.documents)

    asyncio.run(approve_anonymous())
