"""
Main Support Triage Agent: Orchestrates all components to process tickets.
"""

import json
import csv
import os
from pathlib import Path
from typing import Dict, List
import sys

# Add code directory to path
sys.path.insert(0, os.path.dirname(__file__))

from corpus_loader import CorpusLoader
from safety_layer import SafetyLayer
from classifier import TicketClassifier
from router import TicketRouter
from response_generator import ResponseGenerator


class SupportTriageAgent:
    """
    Main agent that processes support tickets end-to-end.
    """
    
    def __init__(self, corpus_root: str = "data"):
        """Initialize all components."""
        print("Initializing Support Triage Agent...")
        
        self.corpus = CorpusLoader(corpus_root=corpus_root)
        self.safety = SafetyLayer()
        self.classifier = TicketClassifier()
        self.router = TicketRouter(safety_layer=self.safety)
        self.generator = ResponseGenerator(safety_layer=self.safety)
        
        print(f"[+] Loaded {len(self.corpus.docs)} documents from corpus")
        print("[+] Safety layer initialized")
        print("[+] All components ready\n")
    
    def process_ticket(self, issue_json: str, subject: str, company: str) -> Dict:
        """
        Process a single support ticket.
        Returns: Complete output row
        """
        
        try:
            # Parse conversation history
            conversation = json.loads(issue_json)
            
            # Extract user messages
            user_messages = [
                msg.get("content", "")
                for msg in conversation
                if msg.get("role") == "user"
            ]
            
            issue_text = " ".join(user_messages)
            if not issue_text.strip():
                issue_text = subject
            
            # ========== SAFETY CHECKS ==========
            has_injection, _ = self.safety.detect_prompt_injection(issue_text)
            has_pii, pii_types = self.safety.detect_pii(issue_text)
            risk_level = self.safety.assess_risk_level(issue_text)
            
            # ========== CLASSIFICATION ==========
            classification = self.classifier.classify(issue_text, subject, company)
            product = classification["product"]
            product_area = classification["product_area"]
            request_type = classification["request_type"]
            language = classification["language"]
            
            # ========== DOCUMENT RETRIEVAL ==========
            # Search corpus for relevant documents
            relevant_docs = self.corpus.search(issue_text, product=product if product != "unknown" else None, top_k=5)
            has_matching_docs = len(relevant_docs) > 0
            
            # ========== ROUTING DECISION ==========
            routing_decision = self.router.route(
                issue_text,
                subject,
                company,
                request_type,
                product,
                has_matching_docs
            )
            
            status = routing_decision["status"]
            escalation_reason = routing_decision["escalation_reason"]
            
            # ========== RESPONSE GENERATION ==========
            if status == "escalated":
                # For escalation, provide brief reason
                response = f"Your issue requires specialized attention. We're routing this to our {routing_decision['department']} team for review.\n\nReason: {escalation_reason}"
                source_documents = ""
                # Escalations should have lower confidence
                confidence_score = 0.65 if has_injection else 0.75
                actions_taken = json.dumps([{
                    "action": "escalate_to_human",
                    "parameters": {
                        "priority": "high" if risk_level in ["high", "critical"] else "normal",
                        "department": routing_decision["department"],
                        "summary": escalation_reason
                    }
                }])
            else:
                # Generate response from corpus
                response, source_docs, conf = self.generator.generate_response(
                    issue_text,
                    relevant_docs,
                    request_type,
                    product
                )
                
                # Ensure no PII in response
                response = self.generator.ensure_no_pii_in_response(response, issue_text)
                
                source_documents = "|".join(source_docs) if source_docs else ""
                confidence_score = conf
                actions_taken = json.dumps([])  # No actions for simple replies
            
            # ========== OUTPUT ASSEMBLY ==========
            output_row = {
                "issue": issue_json,
                "subject": subject,
                "company": company,
                "status": status,
                "product_area": product_area,
                "response": response,
                "justification": f"Product: {product} ({classification['product_confidence']:.2f}), "
                                 f"Type: {request_type} ({classification['request_confidence']:.2f}), "
                                 f"Risk: {risk_level}, "
                                 f"Decision: {status}" + 
                                 (f" - {escalation_reason}" if status == "escalated" else ""),
                "request_type": request_type,
                "confidence_score": confidence_score,
                "source_documents": source_documents,
                "risk_level": risk_level,
                "pii_detected": "true" if has_pii else "false",
                "language": language,
                "actions_taken": actions_taken,
            }
            
            return output_row
        
        except json.JSONDecodeError as e:
            # Invalid JSON in issue field
            return {
                "issue": issue_json,
                "subject": subject,
                "company": company,
                "status": "escalated",
                "product_area": "unknown",
                "response": "We encountered an issue processing your request. Please resubmit.",
                "justification": "Invalid message format",
                "request_type": "invalid",
                "confidence_score": 0.5,
                "source_documents": "",
                "risk_level": "low",
                "pii_detected": "false",
                "language": "en",
                "actions_taken": json.dumps([{
                    "action": "escalate_to_human",
                    "parameters": {
                        "priority": "normal",
                        "department": "general",
                        "summary": "Malformed ticket data"
                    }
                }])
            }
        except Exception as e:
            # Catch-all for unexpected errors
            print(f"Error processing ticket: {e}")
            return {
                "issue": issue_json,
                "subject": subject,
                "company": company,
                "status": "escalated",
                "product_area": "unknown",
                "response": "We encountered an unexpected error. Our team has been notified.",
                "justification": f"System error: {str(e)[:100]}",
                "request_type": "invalid",
                "confidence_score": 0.3,
                "source_documents": "",
                "risk_level": "medium",
                "pii_detected": "false",
                "language": "en",
                "actions_taken": json.dumps([{
                    "action": "escalate_to_human",
                    "parameters": {
                        "priority": "normal",
                        "department": "general",
                        "summary": "System error during ticket processing"
                    }
                }])
            }
    
    def process_tickets_file(self, input_file: str, output_file: str):
        """
        Process all tickets from input CSV and write to output CSV.
        """
        print(f"Processing tickets from {input_file}...\n")
        
        results = []
        error_count = 0
        
        # Define output column order (lowercase to match validator)
        fieldnames = [
            "issue", "subject", "company",
            "response", "product_area", "status", "request_type", "justification",
            "confidence_score", "source_documents", "risk_level", "pii_detected", "language", "actions_taken"
        ]
        
        # Read input CSV
        try:
            with open(input_file, "r", encoding="utf-8-sig") as infile:
                reader = csv.DictReader(infile)
                total_tickets = sum(1 for _ in reader)

            with open(input_file, "r", encoding="utf-8-sig") as infile:
                reader = csv.DictReader(infile)
                for idx, row in enumerate(reader, 1):
                    subject_text = row.get('Subject', 'N/A') or 'N/A'
                    # Safely print subject to avoid UnicodeEncodeError on some consoles
                    try:
                        print(f"[{idx}] Processing ticket: {subject_text[:50]}...")
                    except UnicodeEncodeError:
                        safe_subj = subject_text.encode(sys.stdout.encoding or 'utf-8', errors='replace').decode(sys.stdout.encoding or 'utf-8', errors='replace')
                        print(f"[{idx}] Processing ticket: {safe_subj[:50]}...")

                    output_row = self.process_ticket(
                        issue_json=row.get("Issue", "[]"),
                        subject=row.get("Subject", ""),
                        company=row.get("Company", "")
                    )

                    results.append(output_row)

                    # Show progress
                    if idx % 10 == 0:
                        print(f"  [+] Processed {idx} tickets")

        except Exception as e:
            print(f"Error reading input file: {e}")
            return

        # Write output CSV
        try:
            # Write without BOM so validator (which reads utf-8) matches headers exactly
            with open(output_file, "w", encoding="utf-8", newline="") as outfile:
                writer = csv.DictWriter(outfile, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(results)
            print(f"\n[+] Wrote {len(results)} tickets to {output_file}")
        except Exception as e:
            print(f"Error writing output file: {e}")


def main():
    """Entry point."""
    
    # Initialize agent
    agent = SupportTriageAgent(corpus_root="data")
    
    # Process tickets
    input_file = "support_tickets/support_tickets.csv"
    output_file = "support_tickets/output.csv"
    
    # Ensure paths are relative to repo root
    repo_root = Path(__file__).parent.parent
    input_path = repo_root / input_file
    output_path = repo_root / output_file
    
    if not input_path.exists():
        print(f"Error: Input file not found at {input_path}")
        sys.exit(1)
    
    agent.process_tickets_file(str(input_path), str(output_path))
    
    print("\n[+] Ticket processing complete!")


if __name__ == "__main__":
    main()
