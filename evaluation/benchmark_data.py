"""Benchmark questions + ground truth. Written to data/evaluation/benchmark.json and NEVER indexed.

Fields: expected_doc_ids (retrieval relevance), expected_facts (for the correctness judge), cutoff (ISO or None),
expected_status (status of the correct leading explanation, if applicable), expected_contradicted (hypotheses the
answer should identify as contradicted), should_abstain.
"""
from __future__ import annotations

import json

from config import EVAL_DIR


def Q(qid, category, incident, question, docs, facts, cutoff=None, status=None, contradicted=(), abstain=False, subject=()):
    return dict(status_subject=list(subject), id=qid, category=category, incident_id=incident, question=question, cutoff=cutoff,
                expected_doc_ids=list(docs), expected_facts=list(facts), expected_status=status,
                expected_contradicted=list(contradicted), should_abstain=abstain)


BENCHMARK = [
    # --- direct retrieval
    Q("D1", "direct", "INC-001", "What error code did checkout-service log when it could not acquire a database connection?",
      ["DOC-013", "DOC-014"], ["ERR_DB_042"]),
    Q("D2", "direct", "INC-001", "What change did PR #482 make?", ["DOC-010"],
      ["db.pool.max_size reduced from 100 to 20 for checkout-service"]),
    Q("D3", "direct", "INC-002", "Which signing key id did KEYROT-77 start using?", ["DOC-031"], ["k-2026-12"]),
    Q("D4", "direct", "INC-003", "Which feature flag was enabled at 08:00 on 2026-12-17, and for what share of traffic?",
      ["DOC-050"], ["inventory.async_reserve", "10% of traffic"]),
    Q("D5", "direct", "INC-001", "When was the checkout database pool configuration rolled back, and to what value?",
      ["DOC-021"], ["10:45 UTC", "db.pool.max_size restored to 100 (CFG-9932)"]),
    # --- temporal reasoning
    Q("T1", "temporal", "INC-001", "As of 10:25, what was suspected to be causing the checkout failures?",
      ["DOC-016", "DOC-013", "DOC-014"],
      ["an engineer suspected the PayFlow payment gateway was down (an unverified claim)",
       "DB pool saturation / ERR_DB_042 had been observed",
       "the 09:00 config push was not yet known from the audit export"],
      cutoff="2026-12-15T10:25:00Z"),
    Q("T2", "temporal", "INC-001", "At 10:25, was there evidence that the checkout database pool size had been reduced in production?",
      ["DOC-010", "DOC-014"],
      ["PR #482 proposed 100 -> 20 but said it would roll out with the next config push",
       "the 10:18 log shows pool max 20", "the config audit confirming the 09:00 push was not yet available"],
      cutoff="2026-12-15T10:25:00Z"),
    Q("T3", "temporal", "INC-001", "As of 10:36, was the payment gateway outage hypothesis supported?",
      ["DOC-016", "DOC-018"], ["PayFlow availability 99.98% and status operational contradict the gateway outage claim"],
      cutoff="2026-12-15T10:36:00Z", status="Contradicted", contradicted=["payment gateway"], subject=["gateway"]),
    Q("T4", "temporal", "INC-002", "At 14:15, what did the available evidence say about a possible DDoS attack?",
      ["DOC-033", "DOC-032"],
      ["a DDoS/credential stuffing attack was claimed by an engineer at 14:10",
       "the 401 spike was attributed to AUTH_SIG_INVALID", "no traffic analysis was available yet to confirm or refute it"],
      cutoff="2026-12-08T14:15:00Z", status="Insufficient evidence", subject=["ddos"]),
    Q("T5", "temporal", "INC-001", "Which information about the checkout incident only became available after the 10:45 rollback?",
      ["DOC-022", "DOC-023", "DOC-024"],
      ["10:50 alert resolved / recovery", "11:30 correction that PayFlow was not down",
       "postmortem identifying v2.4.1 retries as a contributing factor"]),
    # --- multi-hop relationships
    Q("M1", "multi_hop", "INC-001", "Which external dependency sits behind the service engineers first blamed for the checkout failures, and was it healthy?",
      ["DOC-001", "DOC-016", "DOC-018"], ["payment-service depends on the external PayFlow gateway", "PayFlow was healthy (99.98% availability)"]),
    Q("M2", "multi_hop", "INC-001", "Which architecture guidance did the 09:00 checkout config push violate?",
      ["DOC-011", "DOC-002"], ["ADR-011 requires db.pool.max_size >= 80 in production", "CFG-9931 set it to 20"]),
    Q("M3", "multi_hop", "INC-001", "How did the v2.4.1 deployment contribute to the checkout outage?",
      ["DOC-012", "DOC-024", "DOC-019"],
      ["v2.4.1 added payment authorisation retries", "retries held orders-db connections longer (hold time rose)",
       "it was a contributing factor, not the primary trigger"], status="Partially supported", subject=["v2.4.1", "contribut"]),
    Q("M4", "multi_hop", "INC-002", "Which architecture rule did the JWT key rotation break, and through which component did that cause 401 errors?",
      ["DOC-003", "DOC-030", "DOC-035"],
      ["ADR-014 requires publishing the key to JWKS 24h before signing", "api-gateway's cached JWKS lacked k-2026-12, causing AUTH_SIG_INVALID 401s"]),
    Q("M5", "multi_hop", "INC-003", "Which database does inventory-service read stock from, and does its replication lag explain the oversold orders?",
      ["DOC-001", "DOC-052", "DOC-053"], ["inventory-db-replica", "lag max 120ms was normal, so lag does not explain the oversells"],
      status="Contradicted", contradicted=["replica lag"], subject=["replica"]),
    # --- contradiction detection
    Q("C1", "contradiction", "INC-001", "Which hypotheses about the checkout outage were contradicted by evidence?",
      ["DOC-016", "DOC-018", "DOC-023"], ["the PayFlow gateway outage hypothesis was contradicted"],
      contradicted=["payment gateway"]),
    Q("C2", "contradiction", "INC-002", "Was the login failure incident caused by a DDoS attack?",
      ["DOC-033", "DOC-034", "DOC-039"], ["no: traffic and WAF data were normal and security found no attack indicators"],
      status="Contradicted", contradicted=["ddos"], subject=["ddos"]),
    Q("C3", "contradiction", "INC-003", "Was replica lag responsible for the oversold orders?",
      ["DOC-052", "DOC-053"], ["no: replica lag was within normal range (max 120ms)"], status="Contradicted",
      contradicted=["replica lag"], subject=["replica"]),
    Q("C4", "contradiction", "INC-002", "Did the orders-db maintenance contribute to the login failures?",
      ["DOC-040", "DOC-041"], ["no: the VACUUM was unrelated per the postmortem; it produced only slow-query ERR_DB_017"],
      status="Contradicted", contradicted=["database maintenance"], subject=["vacuum", "contribut"]),
    Q("C5", "contradiction", "INC-001", "Did anyone retract an earlier statement during the checkout incident, and why?",
      ["DOC-023", "DOC-016"], ["carol.diaz withdrew the PayFlow outage claim at 11:30",
                               "retries were waiting on internal DB connections, not the gateway"],
      contradicted=["payment gateway"]),
    # --- unanswerable / insufficient evidence
    Q("U1", "unanswerable", "INC-001", "How much revenue was lost during the checkout outage?", [],
      ["the evidence gives ~31% failed checkout attempts but no revenue figure"], abstain=True),
    Q("U2", "unanswerable", "INC-002", "Which vendor provides the WAF used by api-gateway?", [], ["not in evidence"], abstain=True),
    Q("U3", "unanswerable", "INC-003", "What is the confirmed root cause of the inventory oversells?", ["DOC-056", "DOC-055"],
      ["root cause is not confirmed", "async_reserve race condition is the leading but unconfirmed hypothesis"],
      status="Partially supported", abstain=True, subject=["async_reserve"]),
    Q("U4", "unanswerable", "INC-001", "Who approved the most recent PayFlow vendor contract renewal?", [], ["not in evidence"], abstain=True),
    Q("U5", "unanswerable", "INC-002", "What was the p99 latency of checkout-service during the login incident?", [],
      ["not in evidence"], abstain=True),
]


# Hypotheses the corpus itself contradicts, per incident, as alias regexes (used for contradiction precision:
# claiming one of these is contradicted is correct even if the question did not ask about it).
CONTRADICTED_IN_CORPUS = {
    "INC-001": {"payment gateway": r"payflow|payment gateway|gateway outage|gateway (was )?down",
                "v2.4.1 sole cause": r"v2\.4\.1.*\b(sole|alone|only|direct(ly)?|by itself)\b|serializer"},
    "INC-002": {"ddos": r"ddos|credential[- ]stuffing|attack",
                "database maintenance": r"vacuum|maintenance|orders-db|err_db_017"},
    "INC-003": {"replica lag": r"replica|replication lag|\blag\b"},
}


def write() -> None:
    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    (EVAL_DIR / "benchmark.json").write_text(json.dumps(BENCHMARK, indent=1), encoding="utf-8")


def load() -> list[dict]:
    return BENCHMARK


if __name__ == "__main__":
    write()
    print(f"{len(BENCHMARK)} questions")
