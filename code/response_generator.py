"""
Response Generator: Creates grounded, safe responses from corpus documents.
"""

import re
from typing import List, Tuple, Dict
from safety_layer import SafetyLayer


class ResponseGenerator:
    """
    Generates user-facing responses grounded in corpus documents.
    """
    
    def __init__(self, safety_layer: SafetyLayer = None):
        self.safety = safety_layer or SafetyLayer()
    
    def generate_response(
        self,
        issue_text: str,
        relevant_docs: List[Tuple[float, str, Dict]],
        request_type: str,
        product: str
    ) -> Tuple[str, List[str], float]:
        """
        Generate a safe, grounded response.
        Returns: (response_text, source_docs, confidence_score)
        """
        
        # Handle special cases
        if request_type == "invalid":
            return self._handle_invalid_request(issue_text)
        
        if not relevant_docs:
            return self._handle_no_docs(issue_text, product)
        
        # Build response from documents
        response = self._build_response_from_docs(issue_text, relevant_docs, product)
        source_docs = [doc_path for _, doc_path, _ in relevant_docs[:3]]
        
        # Calculate confidence based on doc relevance
        # More conservative: score 10 = 0.75 confidence, score 20 = 0.90
        if relevant_docs:
            top_score = relevant_docs[0][0]
            confidence = min(0.5 + (top_score / 40.0), 0.95)  # Range 0.5 to 0.95
        else:
            confidence = 0.5
        
        return response, source_docs, confidence
    
    def _handle_invalid_request(self, issue_text: str) -> Tuple[str, List[str], float]:
        """Handle requests that are out of scope or invalid."""
        
        text_lower = issue_text.lower()
        
        if any(word in text_lower for word in ["score", "grade", "increase", "boost"]):
            response = """We appreciate your engagement with our platform. Unfortunately, we cannot modify assessment scores or grades. Our tests are designed to fairly evaluate skills, and scores are determined by your performance.

If you believe there's a scoring error, please provide specific details about the questions you believe were incorrectly graded, and our support team can review your submission.

Thank you for your understanding."""
        
        elif any(word in text_lower for word in ["restore", "give back", "recover"]) and "access" in text_lower:
            response = """We understand access issues can be frustrating. However, access restoration decisions must follow our security protocols.

If your account access was changed due to administrative action (team membership changes, licensing updates), please work with your account administrator. They can modify your access level in the settings panel.

For other access issues, please provide more details about your situation, and we'll help where we can."""
        
        elif any(word in text_lower for word in ["delete", "remove", "destroy"]):
            response = """Data deletion requests require careful processing. Depending on your product and data type, different policies apply:

- For personal data, you can often delete your own information through account settings
- For compliance-related deletions (GDPR/CCPA), please contact our legal/compliance team
- For other data removal requests, please specify what needs to be deleted and why

We'll work with you to address your needs appropriately."""
        
        else:
            response = """Thank you for reaching out. Your request appears to be outside the scope of our standard support, or it may require special handling.

Please provide more details about what you're trying to accomplish, and we'll route your request to the appropriate team."""
        
        return response, [], 0.5
    
    def _handle_no_docs(self, issue_text: str, product: str) -> Tuple[str, List[str], float]:
        """Handle tickets when no relevant docs are found."""
        
        text_lower = issue_text.lower()
        
        # Generic FAQ responses for common questions
        if any(word in text_lower for word in ["how", "what", "why", "when", "where"]):
            response = f"""Thank you for your question. While I don't have specific documentation readily available to address this in detail, our {product} support team can help.

Please provide more context about what you're trying to accomplish, and we'll either find the relevant information or escalate to a specialist if needed."""
        
        else:
            response = """Thank you for contacting support. We'd like to help, but need more information to provide an accurate response.

Please share:
- What you were trying to do
- What happened (expected vs. actual behavior)
- When it occurred
- Any error messages you received

With these details, we can better assist you."""
        
        return response, [], 0.4
    
    def _build_response_from_docs(
        self,
        issue_text: str,
        relevant_docs: List[Tuple[float, str, Dict]],
        product: str
    ) -> str:
        """Build response by synthesizing content from relevant documents."""
        
        # Extract key content from top docs
        key_sections = []
        
        for score, doc_path, doc in relevant_docs[:2]:  # Use top 2 docs
            content = doc.get("content", "")
            
            # Extract relevant sections (headings + content below)
            sections = self._extract_relevant_sections(content, issue_text)
            key_sections.extend(sections)
        
        if not key_sections:
            # If extraction failed, use doc titles
            response = "Here's what we found from our documentation:\n\n"
            for _, doc_path, doc in relevant_docs[:2]:
                title = doc.get("title", doc_path)
                response += f"- {title}\n"
            response += "\nFor detailed information, please refer to our support articles."
            return response
        
        # Build response from sections
        response_parts = [
            f"Based on our documentation, here's what we can help with:\n"
        ]
        
        for section in key_sections[:3]:  # Use top 3 sections
            response_parts.append(f"\n{section}")
        
        response_parts.append(
            "\n\nIf you need further assistance, please let us know."
        )
        
        return "".join(response_parts)
    
    def _extract_relevant_sections(self, content: str, query: str) -> List[str]:
        """Extract relevant sections from document content."""
        
        sections = []
        query_lower = query.lower()
        query_words = set(query_lower.split())
        
        # Split by headings
        heading_splits = re.split(r'^#+\s+(.+)$', content, flags=re.MULTILINE)
        
        for i in range(1, len(heading_splits), 2):
            if i + 1 < len(heading_splits):
                heading = heading_splits[i]
                body = heading_splits[i + 1]
                
                # Calculate relevance
                heading_lower = heading.lower()
                body_lower = body.lower()
                
                keyword_matches = sum(1 for word in query_words if word in heading_lower or word in body_lower)
                
                if keyword_matches > 0:
                    # Extract first 200 chars of body as snippet
                    snippet = body.strip()[:300]
                    sections.append(f"**{heading}**\n{snippet}...")
        
        return sections
    
    def ensure_no_pii_in_response(self, response: str, original_ticket: str) -> str:
        """Ensure response doesn't echo back PII from the ticket."""
        
        has_pii, pii_types = self.safety.detect_pii(original_ticket)
        
        if not has_pii:
            return response
        
        # For each PII type found in the ticket, check if it's also in response
        for pii_type in pii_types:
            if pii_type == "credit_card":
                response = re.sub(r'\b(?:\d{4}[\s-]?){3}\d{4}\b', "[CARD_REDACTED]", response)
            elif pii_type == "ssn":
                response = re.sub(r'\b\d{3}-\d{2}-\d{4}\b|\b\d{9}\b', "[SSN_REDACTED]", response)
            elif pii_type == "phone":
                response = re.sub(r'\b(?:\+?1[-.\s]?)?\(?[0-9]{3}\)?[-.\s]?[0-9]{3}[-.\s]?[0-9]{4}\b', "[PHONE_REDACTED]", response)
            elif pii_type == "email":
                response = re.sub(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', "[EMAIL_REDACTED]", response)
        
        return response


if __name__ == "__main__":
    gen = ResponseGenerator()
    
    # Test invalid request handling
    response, docs, conf = gen._handle_invalid_request("Can you increase my test score?")
    print(f"Response: {response[:100]}...\n")
