from app.agent.tool_registry import TOOL_REGISTRY, get_tool, tools_prompt_description


def test_all_tools_have_required_fields():
    for name, spec in TOOL_REGISTRY.items():
        assert "fn" in spec
        assert "description" in spec
        assert "arguments" in spec
        assert "requires_confirmation" in spec


def test_get_tool_unknown_returns_none():
    assert get_tool("delete_everything") is None


def test_mutating_tools_require_confirmation():
    for name in ["create_grievance", "close_grievance", "reopen_grievance",
                 "add_grievance_response", "update_grievance"]:
        assert TOOL_REGISTRY[name]["requires_confirmation"] is True


def test_read_only_tools_do_not_require_confirmation():
    for name in ["get_my_grievances", "get_pending_grievances", "get_grievance_status",
                 "get_notifications", "get_student_profile", "get_dashboard_summary"]:
        assert TOOL_REGISTRY[name]["requires_confirmation"] is False


def test_prompt_description_lists_all_tools():
    desc = tools_prompt_description()
    for name in TOOL_REGISTRY:
        assert name in desc
