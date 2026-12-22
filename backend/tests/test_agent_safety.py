"""Dependency-free safety and routing checks (no MongoDB or LLM)."""
import unittest
from app.agent import fallback_router as router
from app.agent.validation import validate_arguments, describe_pending_action, SPECS

class AgentSafetyTests(unittest.TestCase):
    def test_unambiguous_confirmation(self):
        self.assertTrue(router.is_confirmation("Yes!"))
        self.assertTrue(router.is_confirmation("yes please"))
        self.assertFalse(router.is_confirmation("yes but do not submit"))
        self.assertFalse(router.is_confirmation("no thanks"))
        self.assertIsNone(router.is_confirmation("yes maybe later"))
    def test_negated_command(self):
        self.assertIsNone(router.route("do not close G1024"))
    def test_reopen(self):
        self.assertEqual(router.route("reopen G1024")["action"],"reopen_grievance")
    def test_tool_allowlist(self):
        self.assertEqual(len(SPECS),13)
        for value in (None,[],{},123,"delete_everything"):
            with self.assertRaises(ValueError):validate_arguments(value,{})
    def test_argument_type(self):
        for args in ([], {"grievance_id":"G1024","userId":"other"}, {"grievance_id":"whatever"}, {"grievance_id":123}):
            with self.assertRaises(ValueError):validate_arguments("get_grievance_status",args)
        self.assertEqual(validate_arguments("get_grievance_status",{"grievance_id":"g1024"}),{"grievance_id":"G1024"})
    def test_explicit_anonymity(self):
        draft={"subject":"Library","description":"Books inaccessible","category":"Library","priority":"HIGH"}
        self.assertEqual(validate_arguments("create_grievance",draft,draft=True),draft)
        with self.assertRaises(ValueError):validate_arguments("create_grievance",draft)
        self.assertEqual(validate_arguments("create_grievance",dict(draft,isAnonymous=True))["isAnonymous"],True)
        with self.assertRaises(ValueError):validate_arguments("create_grievance",dict(draft,isAnonymous="false"))
    def test_update_confirmation(self):
        args=validate_arguments("update_grievance",{"grievance_id":"G1024","status":"IN_PROGRESS"})
        self.assertIn("G1024",describe_pending_action("update_grievance",args))
        with self.assertRaises(ValueError):validate_arguments("update_grievance",{"grievance_id":"G1024","assignedOfficer":"U1001"})
    def test_notification(self):
        with self.assertRaises(ValueError):validate_arguments("get_notifications",{"unread_only":"true"})
        self.assertEqual(validate_arguments("mark_notification_read",{"notification_id":"N1234567"}),{"notification_id":"N1234567"})

if __name__=="__main__":unittest.main()
