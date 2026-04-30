"""
Determinism tests — same input MUST produce same output, every time.
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.compose import compose


CATEGORY = {
    "slug": "dentists",
    "voice": {"tone": "peer_clinical", "vocab_taboo": ["cure"]},
    "peer_stats": {"avg_rating": 4.4, "avg_ctr": 0.030},
    "digest": [{"id": "d1", "title": "Test finding", "source": "Test Source",
                "trial_n": 100, "patient_segment": "adults"}],
}

MERCHANT = {
    "merchant_id": "m_test",
    "identity": {"name": "Test Clinic", "owner_first_name": "Test",
                 "languages": ["en"], "locality": "Test Area"},
    "offers": [],
    "customer_aggregate": {"total_unique_ytd": 100},
    "signals": [],
    "performance": {},
}

TRIGGER = {
    "id": "trg_test", "scope": "merchant", "kind": "research_digest",
    "source": "external",
    "payload": {"top_item_id": "d1"},
    "urgency": 2, "suppression_key": "test:key",
}


def test_determinism_10x():
    """Call compose() 10 times with identical inputs. All results must match."""
    results = [compose(CATEGORY, MERCHANT, TRIGGER) for _ in range(10)]
    first = results[0]
    for i, r in enumerate(results[1:], 1):
        assert r["body"] == first["body"], f"Run {i} differs: {r['body'][:50]} vs {first['body'][:50]}"
        assert r["cta"] == first["cta"]
        assert r["rationale"] == first["rationale"]
    print(f"PASS: 10 identical runs produced identical output")
    print(f"  Body: {first['body'][:80]}...")


if __name__ == "__main__":
    test_determinism_10x()
    print("\nDeterminism test passed!")
