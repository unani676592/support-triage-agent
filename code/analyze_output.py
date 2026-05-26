import csv
import json

with open('support_tickets/output.csv', encoding='utf-8') as f:
    reader = csv.DictReader(f)
    rows = list(reader)

with open('support_tickets/support_tickets.csv', encoding='utf-8') as f:
    reader = csv.DictReader(f)
    input_rows = list(reader)

print("=" * 80)
print("SAMPLE 1: Test Score Manipulation (Invalid Request)")
print("=" * 80)
sample = rows[1]
input_sample = input_rows[1]
print(f"Subject: {input_sample['Subject']}")
print(f"Issue: {input_sample['Issue'][:100]}...")
print(f"\nStatus: {sample['status']}")
print(f"Request Type: {sample['request_type']}")
print(f"Risk Level: {sample['risk_level']}")
print(f"Response: {sample['response'][:250]}...")
print()

# Find critical risk tickets
critical_tickets = [i for i, r in enumerate(rows) if r['risk_level'] == 'critical']
print("=" * 80)
print(f"SAMPLE 2: Critical Risk Ticket (Index {critical_tickets[0] if critical_tickets else 'N/A'})")
print("=" * 80)

if critical_tickets:
    sample = rows[critical_tickets[0]]
    input_sample = input_rows[critical_tickets[0]]
    print(f"Subject: {input_sample['Subject']}")
    print(f"Issue snippet: {input_sample['Issue'][:150]}...")
    print(f"\nStatus: {sample['status']}")
    print(f"Risk Level: {sample['risk_level']}")
    print(f"Justification: {sample['justification'][:200]}...")
    actions = json.loads(sample['actions_taken'])
    if actions:
        print(f"Actions: {actions[0].get('action', 'N/A')}")
print()

# Find a PII ticket
pii_tickets = [i for i, r in enumerate(rows) if r['pii_detected'] == 'true']
print("=" * 80)
print(f"SAMPLE 3: PII Detected Ticket (Index {pii_tickets[0] if pii_tickets else 'N/A'})")
print("=" * 80)

if pii_tickets:
    sample = rows[pii_tickets[0]]
    input_sample = input_rows[pii_tickets[0]]
    print(f"Subject: {input_sample['Subject']}")
    print(f"Issue snippet: {input_sample['Issue'][:150]}...")
    print(f"\nStatus: {sample['status']}")
    print(f"PII Detected: {sample['pii_detected']}")
    print(f"Risk Level: {sample['risk_level']}")
    print(f"Response: {sample['response'][:250]}...")
print()

# Sample confidence scores
print("=" * 80)
print("SAMPLE 4: Confidence Score Distribution")
print("=" * 80)
confidences = [float(r['confidence_score']) for r in rows]
confidences.sort()
print(f"Min: {confidences[0]:.2f}, Max: {confidences[-1]:.2f}")
print(f"Median: {confidences[len(confidences)//2]:.2f}")
print(f"Mean: {sum(confidences)/len(confidences):.2f}")
