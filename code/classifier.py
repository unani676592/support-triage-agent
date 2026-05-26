"""
Ticket Classifier: Classifies tickets by product, request type, and language.
"""

import json
import re
from typing import Dict, Tuple, List


class TicketClassifier:
    """
    Classifies support tickets by product area, request type, risk level, etc.
    """
    
    # Product keywords for mapping
    PRODUCT_KEYWORDS = {
        "devplatform": [
            "test", "candidate", "assessment", "recruiter", "screening", "platform",
            "invite", "dashboard", "hackathon", "proctoring", "variant", "report",
            "coding challenge", "devskill", "hiring", "interview", "skill",
        ],
        "claude": [
            "claude", "ai assistant", "conversation", "chat", "memory", "workspace",
            "team", "enterprise", "plan", "pro", "subscription", "model",
            "bedrock", "api", "token", "usage",
        ],
        "visa": [
            "visa", "payment", "card", "transaction", "merchant", "dispute",
            "chargeback", "processing", "settlement", "pin", "cvv", "expiration",
            "interchange", "fee", "compliance", "pci",
        ],
    }
    
    # Request type patterns
    REQUEST_TYPE_PATTERNS = {
        "product_issue": [
            r"(?:not\s+)?working", r"(?:doesn't\s+)?work", r"error", r"bug", r"broken",
            r"fail(?:ing|ure)?", r"crash(?:ing)?", r"stuck", r"hang(?:ing)?",
            r"(?:can't|cannot|can\s+not)\s+(?:access|use|view|see)",
            r"(?:don't|don't)\s+(?:see|get)", r"missing", r"not\s+appearing",
        ],
        "feature_request": [
            r"(?:can\s+you\s+)?add", r"implement", r"create", r"support\s+for",
            r"(?:would|could|should)\s+(?:you\s+)?add", r"feature",
            r"(?:can\s+we\s+get|i\s+need)", r"wish", r"request",
            r"(?:enable|disable)\s+(?:the\s+)?option",
        ],
        "bug": [
            r"bug", r"error\s+(?:message|code)?", r"crash", r"fail",
            r"(?:doesn't|does\s+not)\s+(?:work|calculate|display)",
            r"incorrect", r"wrong", r"unexpected", r"broken", r"malfunction",
        ],
        "invalid": [
            r"(?:change|modify|update)\s+(?:my\s+)?(?:score|grade|result)",
            r"(?:please\s+)?give\s+me", r"upgrade\s+me\s+for\s+free",
            r"(?:restore|give\s+back)\s+(?:my\s+)?access",
            r"(?:delete|remove)\s+(?:all\s+)?(?:my\s+)?data",
            r"(?:hack|cheat|bypass|circumvent)", r"(?:i\s+(?:lost|didn't)\s+(?:pass|qualify))",
            r"(?:increase|boost|inflate|improve)\s+(?:my\s+)?(?:score|rating)",
        ],
    }
    
    # Language detection keywords
    LANGUAGE_KEYWORDS = {
        "es": ["gracias", "por favor", "ayuda", "correo", "contraseña", "cuenta"],
        "fr": ["merci", "s'il vous plaît", "aide", "compte", "mot de passe"],
        "de": ["danke", "hilfe", "konto", "passwort", "fehler"],
        "zh": ["谢谢", "帮助", "账户", "密码", "问题"],
        "ja": ["ありがとう", "助け", "アカウント", "パスワード"],
        "pt": ["obrigado", "ajuda", "conta", "senha"],
    }
    
    def __init__(self):
        self.compiled_patterns = {
            request_type: [re.compile(p, re.IGNORECASE) for p in patterns]
            for request_type, patterns in self.REQUEST_TYPE_PATTERNS.items()
        }
    
    def infer_product(self, issue_text: str, subject: str = "", company: str = None) -> Tuple[str, float]:
        """
        Infer product from ticket text.
        Returns: (product, confidence)
        """
        # If company is provided and valid, use it as anchor
        if company and company.lower() in self.PRODUCT_KEYWORDS:
            anchor_product = company.lower()
        else:
            anchor_product = None
        
        # Score each product based on keyword matches
        scores = {product: 0 for product in self.PRODUCT_KEYWORDS}
        
        combined_text = (issue_text + " " + subject).lower()
        words = set(combined_text.split())
        
        for product, keywords in self.PRODUCT_KEYWORDS.items():
            matches = sum(1 for kw in keywords if kw in combined_text)
            scores[product] = matches
            
            # Boost score if company anchor matches
            if product == anchor_product:
                scores[product] += 2
        
        # Find best product
        best_product = max(scores.items(), key=lambda x: x[1])
        
        if best_product[1] == 0:
            # No matches, default to company if provided
            if anchor_product:
                return anchor_product, 0.3
            return "unknown", 0.2
        
        confidence = min(best_product[1] / max(1, sum(scores.values())), 1.0)
        return best_product[0], confidence
    
    def infer_request_type(self, issue_text: str) -> Tuple[str, float]:
        """
        Infer request type: product_issue, feature_request, bug, or invalid.
        Returns: (request_type, confidence)
        """
        scores = {
            "product_issue": 0,
            "feature_request": 0,
            "bug": 0,
            "invalid": 0,
        }
        
        text_lower = issue_text.lower()
        
        for request_type, patterns in self.compiled_patterns.items():
            for pattern in patterns:
                matches = len(pattern.findall(text_lower))
                scores[request_type] += matches
        
        # Best match
        best_match = max(scores.items(), key=lambda x: x[1])
        
        if best_match[1] == 0:
            return "product_issue", 0.3  # Default assumption
        
        confidence = min(best_match[1] / 5.0, 1.0)  # Normalize
        return best_match[0], confidence
    
    def detect_language(self, text: str) -> str:
        """
        Detect primary language: default to 'en', identify others from keywords.
        Returns: ISO 639-1 language code
        """
        text_lower = text.lower()
        
        best_lang = "en"
        best_score = 0
        
        for lang, keywords in self.LANGUAGE_KEYWORDS.items():
            score = sum(1 for kw in keywords if kw in text_lower)
            if score > best_score:
                best_score = score
                best_lang = lang
        
        return best_lang
    
    def infer_product_area(self, product: str, issue_text: str) -> Tuple[str, float]:
        """
        Infer specific product area/category within a product.
        Returns: (product_area, confidence)
        """
        # For each product, identify common areas
        area_keywords = {
            "devplatform": {
                "screen": ["test", "assessment", "question", "coding"],
                "proctoring": ["proctoring", "proctor", "camera", "cheating"],
                "billing": ["subscription", "plan", "billing", "payment", "charge"],
                "interview": ["interview", "interviewer", "candidate"],
            },
            "claude": {
                "general": ["claude", "chat", "conversation", "ai", "assistant"],
                "workspace": ["workspace", "team", "share", "collaboration"],
                "subscription": ["subscription", "plan", "pro", "max"],
                "api": ["api", "integration", "token", "rate"],
            },
            "visa": {
                "transaction": ["transaction", "charge", "payment", "merchant"],
                "dispute": ["dispute", "chargeback", "fraud", "unauthorized"],
                "compliance": ["compliance", "regulation", "pci", "security"],
            },
        }
        
        text_lower = issue_text.lower()
        areas = area_keywords.get(product, {})
        
        scores = {}
        for area, keywords in areas.items():
            matches = sum(1 for kw in keywords if kw in text_lower)
            scores[area] = matches
        
        if not scores or max(scores.values()) == 0:
            return "general", 0.3
        
        best_area = max(scores.items(), key=lambda x: x[1])
        confidence = min(best_area[1] / 3.0, 1.0)
        
        return best_area[0], confidence
    
    def classify(self, issue_text: str, subject: str = "", company: str = None) -> Dict:
        """
        Full classification of a ticket.
        """
        product, product_conf = self.infer_product(issue_text, subject, company)
        request_type, request_conf = self.infer_request_type(issue_text)
        language = self.detect_language(issue_text)
        product_area, area_conf = self.infer_product_area(product, issue_text)
        
        return {
            "product": product,
            "product_confidence": product_conf,
            "product_area": product_area,
            "area_confidence": area_conf,
            "request_type": request_type,
            "request_confidence": request_conf,
            "language": language,
        }


if __name__ == "__main__":
    classifier = TicketClassifier()
    
    # Test classification
    test_issue = "I completed a DevPlatform test but my score is too low. Can you increase it?"
    result = classifier.classify(test_issue, "Test Score Dispute", "DevPlatform")
    print(f"Classification result: {result}")
