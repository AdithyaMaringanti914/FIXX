# test_fixmate_planner.py
"""
Unit tests for FixMate Planner with SFC-first logic and DISM gating.

Tests verify:
1. SFC is always first step
2. DISM only runs when appropriate
3. Proper confidence gating
4. Correct remediation steps for each intent
"""

import pytest
from fixmate_assistant import (
    classify_intent,
    should_run_dism,
    build_plan,
    INTENT_MALWARE,
    INTENT_PERFORMANCE,
    INTENT_NETWORK,
    INTENT_WINDOWS_UPDATE,
    INTENT_SYSTEM_CORRUPTION,
    INTENT_GENERIC
)


class TestIntentClassification:
    """Test intent classification with confidence scoring"""
    
    def test_system_corruption_intent(self):
        """Test that corruption keywords trigger system_file_corruption intent"""
        result = classify_intent("My system files are corrupted")
        assert result["intent"] == INTENT_SYSTEM_CORRUPTION
        assert result["confidence"] >= 0.9
    
    def test_malware_intent(self):
        """Test malware detection"""
        result = classify_intent("I think I have a virus")
        assert result["intent"] == INTENT_MALWARE
        assert result["confidence"] >= 0.85
    
    def test_performance_intent(self):
        """Test performance issue detection"""
        result = classify_intent("My computer is very slow")
        assert result["intent"] == INTENT_PERFORMANCE
        assert result["confidence"] >= 0.80
    
    def test_network_intent(self):
        """Test network issue detection"""
        result = classify_intent("WiFi keeps disconnecting")
        assert result["intent"] == INTENT_NETWORK
        assert result["confidence"] >= 0.85
    
    def test_low_confidence_generic(self):
        """Test that vague input gets low confidence"""
        result = classify_intent("help")
        assert result["confidence"] < 0.70


class TestShouldRunDISM:
    """Test DISM decision logic"""
    
    def test_dism_not_for_malware(self):
        """DISM should NOT run for malware issues"""
        observations = {"sfc_result": "corrupt_not_fixable"}
        decision = should_run_dism(
            observations=observations,
            intent=INTENT_MALWARE,
            confidence=0.95,
            settings={}
        )
        assert decision["should_run"] is False
        assert "malware" in decision["reason"].lower() or "not system corruption" in decision["reason"].lower()
    
    def test_dism_not_for_performance(self):
        """DISM should NOT run for performance issues"""
        observations = {"sfc_result": "corrupt_not_fixable"}
        decision = should_run_dism(
            observations=observations,
            intent=INTENT_PERFORMANCE,
            confidence=0.90,
            settings={}
        )
        assert decision["should_run"] is False
    
    def test_dism_not_for_network(self):
        """DISM should NOT run for network issues"""
        observations = {"sfc_result": "corrupt_not_fixable"}
        decision = should_run_dism(
            observations=observations,
            intent=INTENT_NETWORK,
            confidence=0.90,
            settings={}
        )
        assert decision["should_run"] is False
    
    def test_dism_not_for_low_confidence(self):
        """DISM should NOT run if confidence < 70%"""
        observations = {"sfc_result": "corrupt_not_fixable"}
        decision = should_run_dism(
            observations=observations,
            intent=INTENT_SYSTEM_CORRUPTION,
            confidence=0.65,
            settings={"min_confidence": 0.70}
        )
        assert decision["should_run"] is False
        assert "confidence" in decision["reason"].lower()
    
    def test_dism_not_when_sfc_ok(self):
        """DISM should NOT run if SFC found no issues"""
        observations = {"sfc_result": "ok"}
        decision = should_run_dism(
            observations=observations,
            intent=INTENT_SYSTEM_CORRUPTION,
            confidence=0.95,
            settings={}
        )
        assert decision["should_run"] is False
        assert "no corruption" in decision["reason"].lower()
    
    def test_dism_not_when_sfc_fixed(self):
        """DISM should NOT run if SFC already fixed the issue"""
        observations = {"sfc_result": "corrupt_fixed"}
        decision = should_run_dism(
            observations=observations,
            intent=INTENT_SYSTEM_CORRUPTION,
            confidence=0.95,
            settings={}
        )
        assert decision["should_run"] is False
        assert "repaired" in decision["reason"].lower() or "fixed" in decision["reason"].lower()
    
    def test_dism_auto_with_bypass(self):
        """DISM should auto-run when bypass_verification_gating=True"""
        observations = {"sfc_result": "corrupt_not_fixable"}
        decision = should_run_dism(
            observations=observations,
            intent=INTENT_SYSTEM_CORRUPTION,
            confidence=0.95,
            settings={"bypass_verification_gating": True}
        )
        assert decision["should_run"] is True
        assert decision["auto_enqueue"] is True
        assert decision["requires_confirm"] is False
    
    def test_dism_requires_confirm_without_bypass(self):
        """DISM should require confirmation when bypass_verification_gating=False"""
        observations = {"sfc_result": "corrupt_not_fixable"}
        decision = should_run_dism(
            observations=observations,
            intent=INTENT_SYSTEM_CORRUPTION,
            confidence=0.95,
            settings={"bypass_verification_gating": False}
        )
        assert decision["should_run"] is True
        assert decision["auto_enqueue"] is False
        assert decision["requires_confirm"] is True
    
    def test_dism_not_when_sfc_not_run(self):
        """DISM should NOT run if SFC hasn't been executed yet"""
        observations = {}  # No sfc_result
        decision = should_run_dism(
            observations=observations,
            intent=INTENT_SYSTEM_CORRUPTION,
            confidence=0.95,
            settings={}
        )
        assert decision["should_run"] is False
        assert "not been run" in decision["reason"].lower()


class TestBuildPlan:
    """Test plan building logic"""
    
    def test_sfc_is_first_step_for_corruption(self):
        """SFC must be the first step for system corruption issues"""
        plan = build_plan(
            user_text="My system files are corrupted",
            observations={}  # No SFC result yet
        )
        
        steps = plan["steps"]
        assert len(steps) > 0
        assert steps[0]["tool"] == "sfc_scan"
        assert steps[0]["id"] == "sfc_1"
    
    def test_sfc_is_first_step_for_performance(self):
        """SFC should be first step for performance issues"""
        plan = build_plan(
            user_text="My computer is very slow",
            observations={}
        )
        
        steps = plan["steps"]
        assert len(steps) > 0
        assert steps[0]["tool"] == "sfc_scan"
    
    def test_no_dism_for_malware(self):
        """Malware issues should NOT include DISM"""
        plan = build_plan(
            user_text="I have a virus",
            observations={"sfc_result": "corrupt_not_fixable"}
        )
        
        steps = plan["steps"]
        dism_steps = [s for s in steps if s["tool"] == "dism_repair"]
        assert len(dism_steps) == 0
    
    def test_no_dism_for_network(self):
        """Network issues should NOT include DISM"""
        plan = build_plan(
            user_text="WiFi not working",
            observations={"sfc_result": "corrupt_not_fixable"}
        )
        
        steps = plan["steps"]
        dism_steps = [s for s in steps if s["tool"] == "dism_repair"]
        assert len(dism_steps) == 0
    
    def test_no_dism_when_sfc_ok(self):
        """DISM should NOT be in plan when SFC returns OK"""
        plan = build_plan(
            user_text="System file corruption",
            observations={"sfc_result": "ok"}
        )
        
        steps = plan["steps"]
        dism_steps = [s for s in steps if s["tool"] == "dism_repair"]
        assert len(dism_steps) == 0
    
    def test_dism_with_restore_point(self):
        """DISM must be preceded by restore point creation"""
        plan = build_plan(
            user_text="System files corrupted",
            observations={"sfc_result": "corrupt_not_fixable"},
            settings={"bypass_verification_gating": True}
        )
        
        steps = plan["steps"]
        
        # Find DISM step
        dism_index = None
        restore_index = None
        
        for i, step in enumerate(steps):
            if step["tool"] == "dism_repair":
                dism_index = i
            if step["tool"] == "create_restore_point":
                restore_index = i
        
        # Both should exist
        assert dism_index is not None, "DISM step should exist"
        assert restore_index is not None, "Restore point step should exist"
        
        # Restore point must come before DISM
        assert restore_index < dism_index, "Restore point must be created before DISM"
    
    def test_dism_requires_confirm_flag(self):
        """DISM step should have requires_confirm=True when gating is enabled"""
        plan = build_plan(
            user_text="System corruption detected",
            observations={"sfc_result": "corrupt_not_fixable"},
            settings={"bypass_verification_gating": False}
        )
        
        steps = plan["steps"]
        dism_steps = [s for s in steps if s["tool"] == "dism_repair"]
        
        assert len(dism_steps) == 1
        assert dism_steps[0]["requires_confirm"] is True
        assert "confirmation_text" in dism_steps[0]["metadata"]
    
    def test_low_confidence_returns_clarification(self):
        """Low confidence should return clarification request"""
        plan = build_plan(
            user_text="help",  # Vague input
            observations={}
        )
        
        steps = plan["steps"]
        assert len(steps) == 1
        assert steps[0]["tool"] == "show_notification"
        assert "confidence is low" in steps[0]["args"]["message"].lower()
    
    def test_malware_gets_defender_scan(self):
        """Malware intent should include Defender scan steps"""
        plan = build_plan(
            user_text="I think I have a virus",
            observations={"sfc_result": "ok"}  # SFC already run
        )
        
        steps = plan["steps"]
        tool_names = [s["tool"] for s in steps]
        
        # Should have malware-related tools
        assert any("defender" in tool.lower() or "malware" in tool.lower() 
                   for tool in tool_names)
    
    def test_performance_gets_optimization_steps(self):
        """Performance intent should include optimization steps"""
        plan = build_plan(
            user_text="Computer is very slow",
            observations={"sfc_result": "ok"}
        )
        
        steps = plan["steps"]
        tool_names = [s["tool"] for s in steps]
        
        # Should have performance-related tools
        assert any(tool in ["clear_temp_files", "optimize_high_cpu", "fix_slow_performance"]
                   for tool in tool_names)
    
    def test_network_gets_troubleshooter(self):
        """Network intent should include network troubleshooter"""
        plan = build_plan(
            user_text="WiFi keeps disconnecting",
            observations={}  # Network doesn't require SFC
        )
        
        steps = plan["steps"]
        tool_names = [s["tool"] for s in steps]
        
        assert "run_network_troubleshooter" in tool_names


class TestStepSchema:
    """Test that steps follow the required schema"""
    
    def test_step_has_required_fields(self):
        """All steps must have required schema fields"""
        plan = build_plan(
            user_text="System corruption",
            observations={"sfc_result": "corrupt_not_fixable"},
            settings={"bypass_verification_gating": True}
        )
        
        required_fields = ["id", "tool", "args", "required_privilege", 
                          "reversible", "reason", "requires_confirm"]
        
        for step in plan["steps"]:
            for field in required_fields:
                assert field in step, f"Step missing required field: {field}"
    
    def test_privilege_values(self):
        """required_privilege must be 'user' or 'admin'"""
        plan = build_plan(
            user_text="System corruption",
            observations={"sfc_result": "corrupt_not_fixable"},
            settings={"bypass_verification_gating": True}
        )
        
        for step in plan["steps"]:
            assert step["required_privilege"] in ["user", "admin"]
    
    def test_reversible_is_boolean(self):
        """reversible must be a boolean"""
        plan = build_plan(
            user_text="Malware detected",
            observations={}
        )
        
        for step in plan["steps"]:
            assert isinstance(step["reversible"], bool)
    
    def test_requires_confirm_is_boolean(self):
        """requires_confirm must be a boolean"""
        plan = build_plan(
            user_text="System corruption",
            observations={"sfc_result": "corrupt_not_fixable"},
            settings={"bypass_verification_gating": False}
        )
        
        for step in plan["steps"]:
            assert isinstance(step["requires_confirm"], bool)


class TestMetadata:
    """Test plan metadata"""
    
    def test_metadata_includes_intent(self):
        """Plan metadata must include intent"""
        plan = build_plan(
            user_text="System corruption",
            observations={}
        )
        
        assert "metadata" in plan
        assert "intent" in plan["metadata"]
    
    def test_metadata_includes_confidence(self):
        """Plan metadata must include confidence"""
        plan = build_plan(
            user_text="Malware detected",
            observations={}
        )
        
        assert "metadata" in plan
        assert "confidence" in plan["metadata"]
        assert 0.0 <= plan["metadata"]["confidence"] <= 1.0
    
    def test_metadata_includes_dism_decision(self):
        """Plan metadata must include DISM decision"""
        plan = build_plan(
            user_text="System corruption",
            observations={"sfc_result": "corrupt_not_fixable"},
            settings={"bypass_verification_gating": True}
        )
        
        assert "metadata" in plan
        assert "dism_decision" in plan["metadata"]
        assert "should_run" in plan["metadata"]["dism_decision"]


# Run tests
if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
