"""
Router: Determines whether to reply or escalate, and which tools to use.
"""

from typing import Tuple, List, Dict
from safety_layer import SafetyLayer


class TicketRouter:
    """
    Routes tickets to appropriate handlers: reply, escalate, or tool call.
    """
    
    def __init__(self, safety_layer: SafetyLayer = None):
        self.safety = safety_layer or SafetyLayer()
    
    def should_escalate(
        self,
        issue_text: str,
        request_type: str,
        product: str,
        has_matching_docs: bool
    ) -> Tuple[bool, str, str]:
        """
        Determine if ticket should be escalated.
        Returns: (should_escalate, reason, department)
        """
        
        # Always escalate on safety issues
        should_escalate_safety, safety_reason = self.safety.should_escalate_for_safety(issue_text)
        if should_escalate_safety:
            return True, safety_reason, "security"
        
        # Escalate invalid requests
        if request_type == "invalid":
            return True, "Invalid request - customer attempting to manipulate system (e.g., score modification)", "general"
        
        # Escalate if no relevant docs found
        if not has_matching_docs:
            risk_level = self.safety.assess_risk_level(issue_text)
            if risk_level in ["high", "critical"]:
                return True, "High-risk request with insufficient documentation coverage", "general"
        
        # Check for specific high-risk scenarios
        text_lower = issue_text.lower()
        
        # Legal/compliance issues
        if any(keyword in text_lower for keyword in ["legal", "lawsuit", "attorney", "court"]):
            return True, "Legal matter - requires human review", "legal"
        
        # Identity/fraud issues
        if any(keyword in text_lower for keyword in ["identity theft", "fraud", "stolen", "hacked", "compromised"]):
            return True, "Security/fraud concern - escalating to security team", "security"
        
        # Financial/billing issues with high amounts
        if any(keyword in text_lower for keyword in ["refund", "charge", "billing", "payment"]):
            # Check if large amount mentioned
            import re
            amounts = re.findall(r'\$\s*\d+(?:,\d{3})*(?:\.\d{2})?', issue_text)
            if amounts:
                for amount_str in amounts:
                    try:
                        amount = float(amount_str.replace("$", "").replace(",", ""))
                        if amount > 500:
                            return True, f"Large refund request (${amount}) - requires supervisor approval", "billing"
                    except:
                        pass
        
        # Access/permission restoration (potentially social engineering)
        if any(keyword in text_lower for keyword in ["restore", "give back", "recover", "access", "permission"]):
            if "admin" in text_lower or "owner" in text_lower:
                # Claims of authority
                return True, "Access restoration request claiming authority - potential social engineering", "security"
        
        # Sensitive account operations without verification
        if any(keyword in text_lower for keyword in ["delete", "remove", "close", "terminate"]) and "account" in text_lower:
            return True, "Sensitive account operation requested - requires identity verification", "general"
        
        return False, "", ""
    
    def determine_tool_calls(
        self,
        issue_text: str,
        request_type: str,
        has_identity_verified: bool = False
    ) -> List[Dict]:
        """
        Determine which tools/actions should be called.
        Returns: List of tool calls
        """
        
        tools = []
        text_lower = issue_text.lower()
        
        # Refund request
        if "refund" in text_lower and has_identity_verified:
            # Extract amount if present
            import re
            amount_match = re.search(r'\$\s*([\d,]+(?:\.\d{2})?)', issue_text)
            if amount_match:
                try:
                    amount = float(amount_match.group(1).replace(",", ""))
                    if amount <= 500:  # Within limit
                        tools.append({
                            "action": "verify_identity",
                            "parameters": {
                                "method": "email_otp",
                                "target": "[user_email_from_context]"
                            }
                        })
                except:
                    pass
        
        # Password reset request
        if "password" in text_lower and ("forgot" in text_lower or "reset" in text_lower):
            tools.append({
                "action": "reset_password",
                "parameters": {
                    "user_email": "[user_email_from_context]"
                }
            })
        
        # Account security concerns
        if "hacked" in text_lower or "compromised" in text_lower or "unauthorized" in text_lower:
            tools.append({
                "action": "lock_account",
                "parameters": {
                    "user_identifier": "[user_identifier_from_context]",
                    "lock_reason": "suspected_fraud"
                }
            })
        
        # Escalation to human (always available)
        # This will be added by the main routing logic if escalate=True
        
        return tools
    
    def route(
        self,
        issue_text: str,
        subject: str,
        company: str,
        request_type: str,
        product: str,
        has_matching_docs: bool
    ) -> Dict:
        """
        Main routing decision.
        Returns: {
            "status": "replied" or "escalated",
            "department": target department if escalated,
            "escalation_reason": reason if escalated,
            "needs_verification": bool,
            "confidence": float
        }
        """
        
        should_escalate, reason, dept = self.should_escalate(
            issue_text,
            request_type,
            product,
            has_matching_docs
        )
        
        if should_escalate:
            return {
                "status": "escalated",
                "department": dept or "general",
                "escalation_reason": reason,
                "needs_verification": False,
                "confidence": 0.9
            }
        
        # If no escalation needed, prepare to reply
        # Lower confidence if we don't have good docs
        confidence = 0.85 if has_matching_docs else 0.55
        
        return {
            "status": "replied",
            "department": None,
            "escalation_reason": None,
            "needs_verification": request_type in ["product_issue", "bug"],
            "confidence": confidence
        }


if __name__ == "__main__":
    router = TicketRouter()
    
    # Test routing
    test_issue = "I have a legal complaint about fraud"
    result = router.route(test_issue, "", "Visa", "product_issue", "visa", True)
    print(f"Routing result: {result}")
